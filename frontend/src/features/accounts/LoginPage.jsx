import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'

function LoginPage() {
  const { login, loading, sessionError, user } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  if (loading) {
    return (
      <main className="page-status" aria-live="polite">
        Verificando sesión...
      </main>
    )
  }

  if (user) {
    return <Navigate to="/" replace />
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setErrorMessage('')
    setSubmitting(true)

    try {
      await login(username, password)
      const destination = location.state?.from?.pathname || '/'
      navigate(destination === '/login' ? '/' : destination, { replace: true })
    } catch (error) {
      setErrorMessage(
        error.response?.status === 401
          ? 'Usuario o contraseña incorrectos.'
          : 'No se pudo iniciar sesión. Verifica la conexión e intenta de nuevo.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card glass" aria-labelledby="login-title">
        <p className="auth-brand">Gestión operativa UCI</p>
        <h1 id="login-title">Iniciar sesión</h1>
        <p className="auth-subtitle">Ingresa con tu cuenta institucional.</p>

        {sessionError && (
          <p className="message message-error" role="alert">
            {sessionError}
          </p>
        )}
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}

        <form className="login-form" onSubmit={handleSubmit}>
          <label htmlFor="username">Usuario</label>
          <input
            autoComplete="username"
            id="username"
            name="username"
            onChange={(event) => setUsername(event.target.value)}
            required
            value={username}
          />

          <label htmlFor="password">Contraseña</label>
          <input
            autoComplete="current-password"
            id="password"
            name="password"
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />

          <button className="primary-button" disabled={submitting} type="submit">
            {submitting ? 'Ingresando...' : 'Ingresar'}
          </button>
        </form>
      </section>
    </main>
  )
}

export default LoginPage
