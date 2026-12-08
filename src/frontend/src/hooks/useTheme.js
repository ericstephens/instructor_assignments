import { useEffect, useState } from 'react'

const STORAGE_KEY = 'theme'

// Storage can throw (blocked cookies, locked-down Safari); never let that break rendering.
function save(theme) {
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // Choice lasts for this page load only.
  }
}

// The starting theme is decided once, before first paint, by the inline script in
// index.html (saved choice, else OS preference). This hook only reads that result.
function initialTheme() {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'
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
