import { useState } from 'react'
import { register } from '../api/auth.js'

export default function Register({ onBack }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const { detail } = await register(email, password)
      setMessage(detail)
    } catch (err) {
      setError(err.response?.status === 422
        ? 'Use a valid email and a password of at least 8 characters.'
        : 'Request failed. Try again.')
    } finally {
      setSubmitting(false)
    }
  }

  if (message) {
    return (
      <div className="card" style={{ maxWidth: 360 }}>
        <h2>Request sent</h2>
        <p role="status">{message}</p>
        <button type="button" className="btn" onClick={onBack}>Back to sign in</button>
      </div>
    )
  }

  return (
    <form className="card" onSubmit={submit} style={{ maxWidth: 360 }} aria-label="Create account">
      <h2>Create account</h2>
      <p className="muted-text">Use the email your administrator has on file. An administrator approves each account.</p>
      <div className="form-group">
        <label htmlFor="register-email">Email</label>
        <input id="register-email" type="email" autoComplete="username" required
               value={email} onChange={e => setEmail(e.target.value)} />
      </div>
      <div className="form-group">
        <label htmlFor="register-password">Password</label>
        <input id="register-password" type="password" autoComplete="new-password" required minLength={8}
               value={password} onChange={e => setPassword(e.target.value)} />
      </div>
      <button type="submit" className="btn btn-primary" disabled={submitting}>
        {submitting ? 'Sending…' : 'Request account'}
      </button>{' '}
      <button type="button" className="btn" onClick={onBack}>Back to sign in</button>
      {error && <p className="error-msg" role="alert">{error}</p>}
    </form>
  )
}
