import client from './client.js'

// /auth/token is an OAuth2 password form, not JSON.
export const login = (email, password) =>
  client
    .post('/auth/token', new URLSearchParams({ username: email, password }), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    .then(r => r.data)

export const getMe = () => client.get('/auth/me').then(r => r.data)

export const register = (email, password) =>
  client.post('/auth/register', { email, password }).then(r => r.data)

// Admin: account requests awaiting approval.
export const listPendingUsers = () =>
  client.get('/auth/users', { params: { pending: true } }).then(r => r.data)
export const verifyUser = (id) => client.post(`/auth/users/${id}/verify`).then(r => r.data)
export const rejectUser = (id) => client.delete(`/auth/users/${id}`)
