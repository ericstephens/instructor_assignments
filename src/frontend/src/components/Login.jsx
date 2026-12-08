import { useState } from 'react'
import { login } from '../api/auth.js'
import { setToken } from '../auth/session.js'
import Register from './Register.jsx'

export default function Login({ onLogin }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [registering, setRegistering] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const { access_token } = await login(email, password)
      setToken(access_token)
      await onLogin()
    } catch (err) {
      const status = err.response?.status
      setError(
        status === 401 ? 'Incorrect email or password.'
          : status === 403 ? (err.response.data?.detail || 'Account not available.')
            : 'Sign-in failed. Try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  if (registering) return <Register onBack={() => setRegistering(false)} />

  return (
    <form className="card" onSubmit={submit} style={{ maxWidth: 360 }} aria-label="Sign in">
      <h2>Sign in</h2>
      <div className="form-group">
        <label htmlFor="login-email">Email</label>
        <input id="login-email" type="email" autoComplete="username" required
               value={email} onChange={e => setEmail(e.target.value)} />
      </div>
      <div className="form-group">
        <label htmlFor="login-password">Password</label>
        <input id="login-password" type="password" autoComplete="current-password" required
               value={password} onChange={e => setPassword(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={submitting}>
        {submitting ? 'Signing in…' : 'Sign in'}
      </button>{' '}
      <button type="button" className="btn" onClick={() => setRegistering(true)}>Create account</button>
      {error && <p className="error-msg" role="alert">{error}</p>}
    </form>
  )
}
