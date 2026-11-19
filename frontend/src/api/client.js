import axios from 'axios'
import {
  clearSession,
  getAccessToken,
  getRefreshToken,
  setAccessToken,
} from '../auth/session.js'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000',
})

let refreshPromise = null

api.interceptors.request.use((config) => {
  const accessToken = getAccessToken()
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    const isAuthRequest = originalRequest?.url?.includes('/api/auth/token/')

    if (error.response?.status !== 401 || !originalRequest || isAuthRequest) {
      return Promise.reject(error)
    }

    if (originalRequest._retry) {
      clearSession()
      return Promise.reject(error)
    }

    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      clearSession()
      return Promise.reject(error)
    }

    originalRequest._retry = true

    try {
      if (!refreshPromise) {
        refreshPromise = api
          .post('/api/auth/token/refresh/', { refresh: refreshToken })
          .then(({ data }) => {
            if (!data.access) {
              throw new Error('La respuesta de renovación no incluye access.')
            }
            setAccessToken(data.access)
            return data.access
          })
          .finally(() => {
            refreshPromise = null
          })
      }

      const accessToken = await refreshPromise
      originalRequest.headers.Authorization = `Bearer ${accessToken}`
      return api(originalRequest)
    } catch (refreshError) {
      clearSession()
      return Promise.reject(refreshError)
    }
  },
)

export default api
