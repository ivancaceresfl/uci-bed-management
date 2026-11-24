import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import api from '../../api/client.js'
import { useAuth } from '../../auth/useAuth.js'
import { ConfirmationDialog, DashboardPage } from '../beds/DashboardChrome.jsx'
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
  const [showStatusConfirmation, setShowStatusConfirmation] = useState(false)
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

  function handleToggleActive() {
    if (
      isActive &&
      isCurrentUser
    ) {
      return
    }
    setShowStatusConfirmation(true)
  }

  async function confirmToggleActive() {
    const action = isActive ? 'deactivate' : 'activate'
    const actionLabel = isActive ? 'desactivar' : 'activar'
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
      setShowStatusConfirmation(false)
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
    return (
      <DashboardPage title={isEditing ? 'Editar usuario' : 'Crear usuario'}>
        <p className="page-status" aria-live="polite">Cargando formulario...</p>
      </DashboardPage>
    )
  }

  if (loadError) {
    return (
      <DashboardPage title={isEditing ? 'Editar usuario' : 'Crear usuario'}>
        <p className="message message-error" role="alert">{loadError}</p>
        <Link className="secondary-button button-link" to="/users">
          Volver a usuarios
        </Link>
      </DashboardPage>
    )
  }

  return (
    <DashboardPage
      actions={
        <Link className="secondary-button button-link" to="/users">
          Volver a usuarios
        </Link>
      }
      subtitle="Gestión de usuarios y roles"
      title={isEditing ? 'Editar usuario' : 'Crear usuario'}
    >

      <section className="home-card user-form-card glass">
        {(formError || Object.keys(fieldErrors).length > 0) && (
          <p className="message message-error" role="alert">
            {formError || 'Corrige los errores indicados para continuar.'}
          </p>
        )}
        <form className="user-form" onSubmit={handleSubmit}>
          {isEditing && (
            <section className="account-status" aria-label="Estado de la cuenta">
              <p>
                Estado:{' '}
                <span className={`status-pill status-pill--${isActive ? 'active' : 'inactive'}`}>
                  {isActive ? 'Activo' : 'Inactivo'}
                </span>
              </p>
              <button
                className={`row-action${isActive ? ' row-action--danger' : ''}`}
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
            aria-invalid={Boolean(fieldErrors.username?.length)}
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
            aria-invalid={Boolean(fieldErrors.first_name?.length)}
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
            aria-invalid={Boolean(fieldErrors.last_name?.length)}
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
            aria-invalid={Boolean(fieldErrors.email?.length)}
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
                aria-invalid={Boolean(fieldErrors.password?.length)}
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
            aria-invalid={Boolean(fieldErrors.role?.length)}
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
      {showStatusConfirmation && (
        <ConfirmationDialog
          confirmLabel={isActive ? 'Desactivar' : 'Activar'}
          destructive={isActive}
          message={`¿Deseas ${isActive ? 'desactivar' : 'activar'} la cuenta de ${form.username}?`}
          onCancel={() => setShowStatusConfirmation(false)}
          onConfirm={confirmToggleActive}
          submitting={statusSubmitting}
          title="Confirmar cambio de estado"
        />
      )}
    </DashboardPage>
  )
}

export default UserFormPage
