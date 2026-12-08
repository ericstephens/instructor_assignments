import { useCallback, useEffect, useState } from 'react'
import InstructorDashboard from './pages/InstructorDashboard.jsx'
import AdminDashboard from './pages/AdminDashboard.jsx'
import ThemeToggle from './components/ThemeToggle.jsx'
import Login from './components/Login.jsx'
import { getMe } from './api/auth.js'
import { clearToken, getToken, onLogout } from './auth/session.js'

const TABS = [
  { id: 'instructor', label: 'Instructor View' },
  { id: 'admin', label: 'Admin View' },
]

export default function App() {
  const [tab, setTab] = useState('instructor')
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))

  const loadUser = useCallback(async () => {
    try {
      setUser(await getMe())
    } catch {
      clearToken()
    } finally {
      setChecking(false)
    }
  }, [])

  useEffect(() => {
    if (getToken()) loadUser()
    return onLogout(() => {
      setUser(null)
      setTab('instructor')
    })
  }, [loadUser])

  const isAdmin = user?.role === 'admin'

  return (
    <div className="container">
      <header className="app-header">
        <h1>Instructor Reservation System</h1>
        <div className="header-actions">
          {user && (
            <>
              <span className="muted-text">{user.email}</span>
              <button type="button" className="btn" onClick={clearToken}>Sign out</button>
            </>
          )}
          <ThemeToggle />
        </div>
      </header>
      {checking ? null : !user ? (
        <Login onLogin={loadUser} />
      ) : (
        <>
          {isAdmin && (
            <div className="tabs">
              {TABS.map(t => (
                <button
                  key={t.id}
                  className={`tab-btn ${tab === t.id ? 'active' : ''}`}
                  onClick={() => setTab(t.id)}
                >
                  {t.label}
                </button>
              ))}
            </div>
          )}
          {isAdmin && tab === 'admin'
            ? <AdminDashboard />
            : <InstructorDashboard instructorId={user.instructor_id} />}
        </>
      )}
    </div>
  )
}
