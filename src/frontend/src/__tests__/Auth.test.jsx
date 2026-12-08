import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { server } from './mocks/server.js'
import App from '../App.jsx'
import client from '../api/client.js'
import { getToken, setToken } from '../auth/session.js'

vi.mock('@fullcalendar/react', () => ({
  default: () => <div data-testid="fullcalendar-mock" />,
}))
vi.mock('@fullcalendar/daygrid', () => ({ default: {} }))
vi.mock('@fullcalendar/timegrid', () => ({ default: {} }))
vi.mock('@fullcalendar/interaction', () => ({ default: {} }))

const BASE = 'http://localhost:8000'
const ADMIN = { id: 1, email: 'admin@example.com', role: 'admin', is_active: true, instructor_id: null }
const INSTRUCTOR = { id: 2, email: 'alice@example.com', role: 'instructor', is_active: true, instructor_id: 1 }

function mockAuth(user) {
  let tokenBody = null
  server.use(
    http.post(`${BASE}/auth/token`, async ({ request }) => {
      tokenBody = { type: request.headers.get('content-type'), body: await request.text() }
      return HttpResponse.json({ access_token: 'tok-123', token_type: 'bearer' })
    }),
    http.get(`${BASE}/auth/me`, ({ request }) =>
      request.headers.get('authorization') === 'Bearer tok-123'
        ? HttpResponse.json(user)
        : new HttpResponse(null, { status: 401 })),
  )
  return () => tokenBody
}

async function signIn(email = 'admin@example.com', password = 'password123') {
  const u = userEvent.setup()
  await u.type(screen.getByLabelText(/email/i), email)
  await u.type(screen.getByLabelText(/password/i), password)
  await u.click(screen.getByRole('button', { name: /sign in/i }))
  return u
}

beforeAll(() => server.listen())
afterEach(() => {
  server.resetHandlers()
  sessionStorage.clear()
})
afterAll(() => server.close())

describe('authentication', () => {
  it('shows the sign-in form and no dashboard without a token', () => {
    render(<App />)
    expect(screen.getByRole('form', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.queryByText(/instructor dashboard/i)).not.toBeInTheDocument()
  })

  it('posts an OAuth2 form, stores the token, and shows admin tabs for admins', async () => {
    const sent = mockAuth(ADMIN)
    render(<App />)
    await signIn()
    expect(await screen.findByRole('button', { name: /admin view/i })).toBeInTheDocument()
    expect(sent().type).toMatch(/application\/x-www-form-urlencoded/)
    expect(new URLSearchParams(sent().body).get('username')).toBe('admin@example.com')
    expect(getToken()).toBe('tok-123')
  })

  it('hides the admin view from instructors', async () => {
    mockAuth(INSTRUCTOR)
    render(<App />)
    await signIn('alice@example.com')
    expect(await screen.findByText(/instructor dashboard/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /admin view/i })).not.toBeInTheDocument()
  })

  it('shows an error on bad credentials', async () => {
    server.use(http.post(`${BASE}/auth/token`, () => new HttpResponse(null, { status: 401 })))
    render(<App />)
    await signIn('admin@example.com', 'wrong')
    expect(await screen.findByRole('alert')).toHaveTextContent(/incorrect email or password/i)
    expect(getToken()).toBeNull()
  })

  it('sends the bearer token on API calls', async () => {
    let auth = null
    server.use(http.get(`${BASE}/events`, ({ request }) => {
      auth = request.headers.get('authorization')
      return HttpResponse.json([])
    }))
    setToken('tok-abc')
    await client.get('/events')
    expect(auth).toBe('Bearer tok-abc')
  })

  it('returns to sign-in when the API answers 401', async () => {
    mockAuth(ADMIN)
    setToken('expired-token')
    render(<App />)
    expect(await screen.findByRole('form', { name: /sign in/i })).toBeInTheDocument()
    expect(getToken()).toBeNull()
  })

  it('signs out', async () => {
    mockAuth(ADMIN)
    render(<App />)
    const u = await signIn()
    await u.click(await screen.findByRole('button', { name: /sign out/i }))
    await waitFor(() => expect(screen.getByRole('form', { name: /sign in/i })).toBeInTheDocument())
    expect(getToken()).toBeNull()
  })
})
