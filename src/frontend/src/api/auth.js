import client from './client.js'

// /auth/token is an OAuth2 password form, not JSON.
export const login = (email, password) =>
  client
    .post('/auth/token', new URLSearchParams({ username: email, password }), {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    .then(r => r.data)

export const getMe = () => client.get('/auth/me').then(r => r.data)
