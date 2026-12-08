import { render, screen, within } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { server } from './mocks/server.js'
import App from '../App.jsx'

vi.mock('@fullcalendar/react', () => ({
  default: () => <div data-testid="fullcalendar-mock" />,
}))
vi.mock('@fullcalendar/daygrid', () => ({ default: {} }))
vi.mock('@fullcalendar/timegrid', () => ({ default: {} }))
vi.mock('@fullcalendar/interaction', () => ({ default: {} }))

beforeAll(() => server.listen())
afterEach(() => {
  server.resetHandlers()
  document.documentElement.removeAttribute('data-theme')
})
afterAll(() => server.close())

describe('App header', () => {
  it('shows the dark mode switch in the header next to the title', () => {
    render(<App />)
    const header = screen.getByRole('banner')
    expect(within(header).getByRole('heading', { name: /instructor reservation system/i })).toBeInTheDocument()
    expect(within(header).getByRole('switch', { name: /dark mode/i })).toBeInTheDocument()
  })
})
