import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest'
import { server } from './mocks/server.js'
import Login from '../components/Login.jsx'
import PendingAccounts from '../components/PendingAccounts.jsx'

const BASE = 'http://localhost:8000'
const ACK = 'If this email belongs to an instructor, an account request has been sent to an administrator for approval.'

beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

describe('account requests', () => {
  it('submits a registration and shows the neutral acknowledgement', async () => {
    let body = null
    server.use(http.post(`${BASE}/auth/register`, async ({ request }) => {
      body = await request.json()
      return HttpResponse.json({ detail: ACK }, { status: 202 })
    }))
    const u = userEvent.setup()
    render(<Login onLogin={() => {}} />)
    await u.click(screen.getByRole('button', { name: /create account/i }))
    await u.type(screen.getByLabelText(/email/i), 'alice@example.com')
    await u.type(screen.getByLabelText(/password/i), 'password123')
    await u.click(screen.getByRole('button', { name: /request account/i }))
    expect(await screen.findByRole('status')).toHaveTextContent(ACK)
    expect(body).toEqual({ email: 'alice@example.com', password: 'password123' })
  })

  it('tells a pending user their account awaits approval', async () => {
    server.use(http.post(`${BASE}/auth/token`, () =>
      HttpResponse.json({ detail: 'Account is pending administrator approval' }, { status: 403 })))
    const u = userEvent.setup()
    render(<Login onLogin={() => {}} />)
    await u.type(screen.getByLabelText(/email/i), 'alice@example.com')
    await u.type(screen.getByLabelText(/password/i), 'password123')
    await u.click(screen.getByRole('button', { name: /^sign in$/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/pending administrator approval/i)
  })

  it('lets an admin approve and reject pending accounts', async () => {
    const calls = []
    server.use(
      http.get(`${BASE}/auth/users`, ({ request }) => {
        calls.push(`list pending=${new URL(request.url).searchParams.get('pending')}`)
        return HttpResponse.json([
          { id: 5, email: 'a@example.com', role: 'instructor', is_active: true, is_verified: false, instructor_id: null, created_at: null },
          { id: 6, email: 'b@example.com', role: 'instructor', is_active: true, is_verified: false, instructor_id: null, created_at: null },
        ])
      }),
      http.post(`${BASE}/auth/users/5/verify`, () => { calls.push('verify 5'); return HttpResponse.json({}) }),
      http.delete(`${BASE}/auth/users/6`, () => { calls.push('reject 6'); return new HttpResponse(null, { status: 204 }) }),
    )
    const u = userEvent.setup()
    render(<PendingAccounts />)
    await u.click(await screen.findByRole('button', { name: 'Approve a@example.com' }))
    await u.click(screen.getByRole('button', { name: 'Reject b@example.com' }))
    await waitFor(() => expect(screen.getByText(/no accounts waiting/i)).toBeInTheDocument())
    expect(calls).toEqual(['list pending=true', 'verify 5', 'reject 6'])
  })
})
