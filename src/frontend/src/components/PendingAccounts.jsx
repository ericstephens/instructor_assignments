import { useEffect, useState } from 'react'
import { listPendingUsers, rejectUser, verifyUser } from '../api/auth.js'

export default function PendingAccounts() {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    listPendingUsers()
      .then(setUsers)
      .catch(() => setError('Could not load account requests.'))
      .finally(() => setLoading(false))
  }, [])

  const act = async (user, fn, verb) => {
    setError('')
    try {
      await fn(user.id)
      setUsers(list => list.filter(u => u.id !== user.id))
    } catch {
      setError(`Could not ${verb} ${user.email}.`)
    }
  }

  if (loading) return <p>Loading account requests…</p>

  return (
    <div className="card">
      <h3>Pending accounts</h3>
      {error && <p className="error-msg" role="alert">{error}</p>}
      {!users.length ? (
        <p className="muted-text">No accounts waiting for approval.</p>
      ) : (
        <table>
          <thead>
            <tr><th>Email</th><th>Requested</th><th /></tr>
          </thead>
          <tbody>
            {users.map(u => (
              <tr key={u.id}>
                <td>{u.email}</td>
                <td>{u.created_at ? new Date(u.created_at).toLocaleString() : '—'}</td>
                <td className="staffing-row">
                  <button className="btn btn-primary" onClick={() => act(u, verifyUser, 'approve')}
                          aria-label={`Approve ${u.email}`}>Approve</button>
                  <button className="btn btn-danger" onClick={() => act(u, rejectUser, 'reject')}
                          aria-label={`Reject ${u.email}`}>Reject</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
