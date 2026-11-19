import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../api/client.js'
import { AuthContext } from './auth-context.js'
import {
  clearSession,
  getAccessToken,
  getRefreshToken,
  SESSION_ENDED_EVENT,
  storeTokens,
} from './session.js'

export function AuthProvider({ children }) {
  const navigate = useNavigate()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(
    () => Boolean(getAccessToken() || getRefreshToken()),
  )
  const [sessionError, setSessionError] = useState('')

  useEffect(() => {
    let active = true

    const handleSessionEnded = () => {
      setUser(null)
      setSessionError('')
      setLoading(false)
      navigate('/login', { replace: true })
    }

    window.addEventListener(SESSION_ENDED_EVENT, handleSessionEnded)

    if (!getAccessToken() && !getRefreshToken()) {
      return () => {
        active = false
        window.removeEventListener(SESSION_ENDED_EVENT, handleSessionEnded)
      }
    }

    api
      .get('/api/accounts/me/')
      .then(({ data }) => {
        if (active) {
          setUser(data)
          setSessionError('')
        }
      })
      .catch((error) => {
        if (!active) {
          return
        }

        setUser(null)
        if (getAccessToken() || getRefreshToken()) {
          setSessionError(
            error.response
              ? 'No se pudo validar la sesión. Inicia sesión nuevamente.'
              : 'No se pudo conectar con el servidor. Intenta de nuevo.',
          )
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
      window.removeEventListener(SESSION_ENDED_EVENT, handleSessionEnded)
    }
  }, [navigate])

  const login = useCallback(async (username, password) => {
    const { data: tokens } = await api.post('/api/auth/token/', {
      username,
      password,
    })
    storeTokens(tokens)

    try {
      const { data: profile } = await api.get('/api/accounts/me/')
      setUser(profile)
      setSessionError('')
      return profile
    } catch (error) {
      clearSession()
      throw error
    }
  }, [])

  const logout = useCallback(() => {
    clearSession()
  }, [])

  const value = useMemo(
    () => ({ user, loading, sessionError, login, logout }),
    [user, loading, sessionError, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
