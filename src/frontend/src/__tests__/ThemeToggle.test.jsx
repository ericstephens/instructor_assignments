import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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

function throwingStorage() {
  const boom = () => { throw new DOMException('blocked', 'SecurityError') }
  return { getItem: boom, setItem: boom, removeItem: boom, clear: boom }
}

// Explicit, so results never depend on whether jsdom or setupTests provides matchMedia.
function stubOsPrefersDark(prefersDark) {
  vi.stubGlobal('matchMedia', query => ({
    matches: prefersDark && query === '(prefers-color-scheme: dark)',
    media: query,
    addEventListener() {},
    removeEventListener() {},
  }))
}

beforeEach(() => {
  vi.stubGlobal('localStorage', memoryStorage())
  stubOsPrefersDark(false)
  document.documentElement.removeAttribute('data-theme')
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.documentElement.removeAttribute('data-theme')
})

describe('index.html starting-theme script', () => {
  it('uses light when nothing is saved and the OS prefers light', () => {
    runInitScript()
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  })

  it('follows an OS dark preference when nothing is saved', () => {
    stubOsPrefersDark(true)
    runInitScript()
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('lets a saved choice override the OS preference', () => {
    stubOsPrefersDark(true)
    localStorage.setItem('theme', 'light')
    runInitScript()
    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  })

  it('ignores an invalid saved value', () => {
    stubOsPrefersDark(true)
    localStorage.setItem('theme', 'purple')
    runInitScript()
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })

  it('falls back to the OS preference when storage throws', () => {
    vi.stubGlobal('localStorage', throwingStorage())
    stubOsPrefersDark(true)
    expect(runInitScript).not.toThrow()
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })
})

describe('ThemeToggle', () => {
  it('toggles light to dark and persists the choice', async () => {
    runInitScript()
    render(<ThemeToggle />)
    const toggle = screen.getByRole('switch', { name: /dark mode/i })
    expect(toggle).toHaveAttribute('aria-checked', 'false')

    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    expect(localStorage.getItem('theme')).toBe('dark')
  })

  it('toggles back to light and persists that too', async () => {
    stubOsPrefersDark(true)
    runInitScript()
    render(<ThemeToggle />)
    await userEvent.click(screen.getByRole('switch'))

    expect(document.documentElement).toHaveAttribute('data-theme', 'light')
    expect(localStorage.getItem('theme')).toBe('light')
  })

  it('starts from the theme the init script chose', () => {
    stubOsPrefersDark(true)
    runInitScript()
    render(<ThemeToggle />)
    expect(screen.getByRole('switch')).toHaveAttribute('aria-checked', 'true')
  })

  it('does not persist the default until the user toggles', () => {
    stubOsPrefersDark(true)
    runInitScript()
    render(<ThemeToggle />)
    expect(localStorage.getItem('theme')).toBeNull()
  })

  it('still renders and toggles when storage throws', async () => {
    vi.stubGlobal('localStorage', throwingStorage())
    render(<ThemeToggle />)
    const toggle = screen.getByRole('switch')
    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })
})
