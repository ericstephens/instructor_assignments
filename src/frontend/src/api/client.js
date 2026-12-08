import axios from 'axios'
import { clearToken, getToken } from '../auth/session.js'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
})

client.interceptors.request.use(config => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

client.interceptors.response.use(
  response => response,
  error => {
    // Expired or invalid token: drop it so the app returns to the login screen.
    if (error.response?.status === 401 && getToken()) clearToken()
    return Promise.reject(error)
  },
)

export default client
