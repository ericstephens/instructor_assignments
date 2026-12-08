import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ThemeToggle from '../components/ThemeToggle.jsx'
import html from '../../index.html?raw'

// Runs the real pre-paint script from index.html, which owns the starting-theme logic.
const initScript = html.match(/<script>([\s\S]*?)<\/script>/)[1]
const runInitScript = () => new Function(initScript)()

// Recent Node versions expose an undefined global localStorage that shadows jsdom's.
function memoryStorage() {
  const store = new Map()
  return {
    getItem: k => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: k => store.delete(k),
    clear: () => store.clear(),
  }
}

describe('ThemeToggle', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', memoryStorage())
    document.documentElement.removeAttribute('data-theme')
  })

  it('defaults to light and toggles to dark, persisting the choice', async () => {
    render(<ThemeToggle />)
    const toggle = screen.getByRole('switch', { name: /dark mode/i })

    expect(toggle).toHaveAttribute('aria-checked', 'false')
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')

    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    expect(localStorage.getItem('theme')).toBe('dark')
  })

  it('does not persist the default until the user toggles', () => {
    render(<ThemeToggle />)
    expect(localStorage.getItem('theme')).toBeNull()
  })

  it('still renders and toggles when storage throws', async () => {
    const boom = () => { throw new DOMException('blocked', 'SecurityError') }
    vi.stubGlobal('localStorage', { getItem: boom, setItem: boom, removeItem: boom, clear: boom })

    render(<ThemeToggle />)
    const toggle = screen.getByRole('switch')
    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('restores a saved theme', () => {
    localStorage.setItem('theme', 'dark')
    runInitScript()
    render(<ThemeToggle />)
    expect(screen.getByRole('switch')).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })
})
