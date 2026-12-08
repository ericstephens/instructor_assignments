import { useEffect, useState } from 'react'

const STORAGE_KEY = 'theme'

// Storage can throw (blocked cookies, locked-down Safari); never let that break rendering.
function readSaved() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    return saved === 'light' || saved === 'dark' ? saved : null
  } catch {
    return null
  }
}

function save(theme) {
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // Choice lasts for this page load only.
  }
}

function initialTheme() {
  return readSaved()
    ?? (window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
}

export default function useTheme() {
  const [theme, setTheme] = useState(initialTheme)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  // Persist only explicit user choices, so an OS-derived default is not pinned.
  const toggle = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    save(next)
    setTheme(next)
  }

  return { theme, toggle }
}
