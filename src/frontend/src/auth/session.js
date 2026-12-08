// Access token lives in sessionStorage: it survives a reload but not a closed tab.
const KEY = 'irs.token'
const listeners = new Set()

export const getToken = () => sessionStorage.getItem(KEY)
export const setToken = (token) => sessionStorage.setItem(KEY, token)

export function clearToken() {
  sessionStorage.removeItem(KEY)
  listeners.forEach(fn => fn())
}

// Subscribe to logouts (explicit or forced by a 401). Returns an unsubscribe fn.
export function onLogout(fn) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
