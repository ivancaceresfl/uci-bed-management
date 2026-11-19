import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import api from '../../api/client.js'
import { useAuth } from '../../auth/useAuth.js'
import { getApiMessage, getUserValidationErrors } from './userErrors.js'

const emptyForm = {
  username: '',
  first_name: '',
  last_name: '',
  email: '',
  password: '',
  role: '',
}

function UserFormPage() {
  const { id } = useParams()
  const isEditing = Boolean(id)
  const navigate = useNavigate()
  const { user: currentUser } = useAuth()
  const [form, setForm] = useState(emptyForm)
  const [roles, setRoles] = useState([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [loadError, setLoadError] = useState('')
  const [isActive, setIsActive] = useState(true)
  const [statusSubmitting, setStatusSubmitting] = useState(false)
  const isCurrentUser = isEditing && form.username === currentUser.username

  useEffect(() => {
    let active = true

    async function loadForm() {
      setLoading(true)
      setLoadError('')

      try {
        const [rolesResponse, userResponse] = await Promise.all([
          api.get('/api/accounts/roles/'),
          isEditing ? api.get(`/api/accounts/users/${id}/`) : Promise.resolve(null),
        ])
        if (!active) {
          return
        }
        if (!Array.isArray(rolesResponse.data)) {
          throw new Error('La respuesta de roles tiene un formato no válido.')
        }
        setRoles(rolesResponse.data)
        if (userResponse) {
          setForm({
            username: userResponse.data.username || '',
            first_name: userResponse.data.first_name || '',
            last_name: userResponse.data.last_name || '',
            email: userResponse.data.email || '',
            password: '',
            role: userResponse.data.role || '',
          })
          setIsActive(userResponse.data.is_active)
        }
      } catch (error) {
        if (active) {
          setLoadError(getApiMessage(error, 'No se pudo cargar el formulario.'))
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadForm()
    return () => {
      active = false
    }
  }, [id, isEditing])

  function handleChange(event) {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
    setFieldErrors((previous) => ({ ...previous, [name]: undefined }))
    setFormError('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitting(true)
    setFormError('')
    setFieldErrors({})

    const userData = {
      username: form.username,
      first_name: form.first_name,
      last_name: form.last_name,
      email: form.email,
      role: form.role,
    }
    try {
      if (isEditing) {
        await api.put(`/api/accounts/users/${id}/`, userData)
      } else {
        await api.post('/api/accounts/users/', form)
      }
      navigate('/users', { replace: true })
    } catch (error) {
      const validation = getUserValidationErrors(error)
      setFieldErrors(validation.fieldErrors)
      setFormError(validation.formError)
    } finally {
      setSubmitting(false)
    }
  }

  async function handleToggleActive() {
    const action = isActive ? 'deactivate' : 'activate'
    const actionLabel = isActive ? 'desactivar' : 'activar'
    if (
      isActive &&
      isCurrentUser
    ) {
      return
    }
    if (!window.confirm(`¿Deseas ${actionLabel} la cuenta de ${form.username}?`)) {
      return
    }

    setStatusSubmitting(true)
    setFormError('')
    try {
      const { data } = await api.post(`/api/accounts/users/${id}/${action}/`)
      if (typeof data.is_active !== 'boolean') {
        throw new Error('La respuesta no incluye el estado actualizado del usuario.')
      }
      setIsActive(data.is_active)
    } catch (error) {
      setFormError(
        getApiMessage(error, `No se pudo ${actionLabel} el usuario.`),
      )
    } finally {
      setStatusSubmitting(false)
    }
  }

  function renderFieldError(field) {
    if (!fieldErrors[field]?.length) {
      return null
    }
    return (
      <span className="field-error" id={`${field}-error`} role="alert">
        {fieldErrors[field].join(' ')}
      </span>
    )
  }

  if (loading) {
    return <main className="page-status" aria-live="polite">Cargando formulario...</main>
  }

  if (loadError) {
    return (
      <main className="home-page">
        <p className="message message-error" role="alert">{loadError}</p>
        <Link className="table-link" to="/users">Volver a usuarios</Link>
      </main>
    )
  }

  return (
    <main className="home-page">
      <header className="home-header">
        <div>
          <p className="eyebrow">Gestión operativa UCI</p>
          <h1>{isEditing ? 'Editar usuario' : 'Crear usuario'}</h1>
        </div>
        <Link className="secondary-button button-link" to="/users">
          Volver a usuarios
        </Link>
      </header>

      <section className="user-card user-form-card">
        {formError && (
          <p className="message message-error" role="alert">{formError}</p>
        )}
        <form className="user-form" onSubmit={handleSubmit}>
          {isEditing && (
            <section className="account-status" aria-label="Estado de la cuenta">
              <p>
                Estado: <strong>{isActive ? 'Activo' : 'Inactivo'}</strong>
              </p>
              <button
                className="text-button"
                disabled={statusSubmitting || (isActive && isCurrentUser)}
                onClick={handleToggleActive}
                type="button"
              >
                {statusSubmitting
                  ? (isActive ? 'Desactivando...' : 'Activando...')
                  : (isActive ? 'Desactivar' : 'Activar')}
              </button>
            </section>
          )}

          <label htmlFor="username">Usuario</label>
          <input
            aria-describedby={fieldErrors.username?.length ? 'username-error' : undefined}
            autoComplete="username"
            id="username"
            name="username"
            onChange={handleChange}
            required
            value={form.username}
          />
          {renderFieldError('username')}

          <label htmlFor="first_name">Nombre</label>
          <input
            aria-describedby={fieldErrors.first_name?.length ? 'first_name-error' : undefined}
            autoComplete="given-name"
            id="first_name"
            name="first_name"
            onChange={handleChange}
            required
            value={form.first_name}
          />
          {renderFieldError('first_name')}

          <label htmlFor="last_name">Apellido</label>
          <input
            aria-describedby={fieldErrors.last_name?.length ? 'last_name-error' : undefined}
            autoComplete="family-name"
            id="last_name"
            name="last_name"
            onChange={handleChange}
            required
            value={form.last_name}
          />
          {renderFieldError('last_name')}

          <label htmlFor="email">Correo electrónico (opcional)</label>
          <input
            aria-describedby={fieldErrors.email?.length ? 'email-error' : undefined}
            autoComplete="email"
            id="email"
            name="email"
            onChange={handleChange}
            type="email"
            value={form.email}
          />
          {renderFieldError('email')}

          {!isEditing && (
            <>
              <label htmlFor="password">Contraseña</label>
              <input
                aria-describedby={fieldErrors.password?.length ? 'password-error' : undefined}
                autoComplete="new-password"
                id="password"
                name="password"
                onChange={handleChange}
                required
                type="password"
                value={form.password}
              />
              {renderFieldError('password')}
            </>
          )}

          <label htmlFor="role">Rol</label>
          <select
            aria-describedby={fieldErrors.role?.length ? 'role-error' : undefined}
            disabled={isCurrentUser}
            id="role"
            name="role"
            onChange={handleChange}
            required
            value={form.role}
          >
            <option disabled value="">Selecciona un rol</option>
            {roles.map(({ value, label }) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          {renderFieldError('role')}
          {isCurrentUser && (
            <p className="field-hint">No puedes cambiar el rol de tu propia cuenta.</p>
          )}

          <div className="form-actions">
            <Link className="secondary-button button-link" to="/users">
              Cancelar
            </Link>
            <button
              className="primary-button"
              disabled={submitting || statusSubmitting}
              type="submit"
            >
              {submitting ? 'Guardando...' : 'Guardar'}
            </button>
          </div>
        </form>
      </section>
    </main>
  )
}

export default UserFormPage
