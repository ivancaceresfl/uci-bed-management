import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../../api/client.js'
import { useAuth } from '../../auth/useAuth.js'
import { ConfirmationDialog, DashboardPage } from '../beds/DashboardChrome.jsx'
import { getApiMessage } from './userErrors.js'

function getList(data) {
  if (Array.isArray(data)) {
    return data
  }
  if (Array.isArray(data?.results)) {
    return data.results
  }
  throw new Error('La respuesta de usuarios tiene un formato no válido.')
}

function UsersPage() {
  const { user } = useAuth()
  const [users, setUsers] = useState([])
  const [roles, setRoles] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [updatingUserId, setUpdatingUserId] = useState(null)
  const [confirmationTarget, setConfirmationTarget] = useState(null)

  function fetchUsers() {
    return Promise.all([
      api.get('/api/accounts/users/'),
      api.get('/api/accounts/roles/'),
    ]).then(([usersResponse, rolesResponse]) => {
      if (!Array.isArray(rolesResponse.data)) {
        throw new Error('La respuesta de roles tiene un formato no válido.')
      }
      return {
        users: getList(usersResponse.data),
        roles: rolesResponse.data,
      }
    })
  }

  useEffect(() => {
    let active = true
    fetchUsers()
      .then(({ users: loadedUsers, roles: loadedRoles }) => {
        if (active) {
          setUsers(loadedUsers)
          setRoles(loadedRoles)
        }
      })
      .catch((error) => {
        if (active) {
          setErrorMessage(getApiMessage(error, 'No se pudo cargar la lista de usuarios.'))
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  async function loadUsers() {
    setLoading(true)
    setErrorMessage('')
    try {
      const { users: loadedUsers, roles: loadedRoles } = await fetchUsers()
      setUsers(loadedUsers)
      setRoles(loadedRoles)
    } catch (error) {
      setErrorMessage(getApiMessage(error, 'No se pudo cargar la lista de usuarios.'))
    } finally {
      setLoading(false)
    }
  }

  function handleToggleActive(target) {
    if (target.is_active && target.username === user.username) {
      return
    }
    setConfirmationTarget(target)
  }

  async function confirmToggleActive() {
    if (!confirmationTarget) {
      return
    }
    const target = confirmationTarget
    const action = target.is_active ? 'deactivate' : 'activate'
    const actionLabel = target.is_active ? 'Desactivar' : 'Activar'

    setErrorMessage('')
    setUpdatingUserId(target.id)
    try {
      await api.post(`/api/accounts/users/${target.id}/${action}/`)
      await loadUsers()
    } catch (error) {
      setErrorMessage(
        getApiMessage(error, `No se pudo ${actionLabel.toLowerCase()} el usuario.`),
      )
    } finally {
      setUpdatingUserId(null)
      setConfirmationTarget(null)
    }
  }

  const roleLabels = Object.fromEntries(
    roles.map(({ value, label }) => [value, label]),
  )

  return (
    <DashboardPage
      actions={
        <>
          <Link className="secondary-button button-link" to="/">
            Inicio
          </Link>
          <Link className="primary-button button-link" to="/users/new">
            Crear usuario
          </Link>
        </>
      }
      subtitle="Gestión de usuarios y roles"
      title="Usuarios"
    >

      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}

      {loading ? (
        <p className="page-status" aria-live="polite">Cargando usuarios...</p>
      ) : users.length === 0 ? (
        <section className="home-card glass">
          <p>No hay usuarios registrados.</p>
        </section>
      ) : (
        <div className="users-table-wrapper glass">
          <table className="users-table">
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Usuario</th>
                <th scope="col">Rol</th>
                <th scope="col">Estado</th>
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {users.map((target) => {
                const isCurrentUser = target.username === user.username
                const name = [target.first_name, target.last_name]
                  .filter(Boolean)
                  .join(' ')

                return (
                  <tr key={target.id}>
                    <td>{name || '—'}</td>
                    <td>{target.username}</td>
                    <td>
                      <span className="status-pill status-pill--role">
                        {roleLabels[target.role] || target.role}
                      </span>
                    </td>
                    <td>
                      <span className={`status-pill status-pill--${target.is_active ? 'active' : 'inactive'}`}>
                        {target.is_active ? 'Activo' : 'Inactivo'}
                      </span>
                    </td>
                    <td className="user-actions">
                      <Link
                        className="row-action"
                        to={`/users/${target.id}/edit`}
                      >
                        Editar
                      </Link>
                      <button
                        className={`row-action${target.is_active ? ' row-action--danger' : ''}`}
                        disabled={updatingUserId === target.id || (isCurrentUser && target.is_active)}
                        onClick={() => handleToggleActive(target)}
                        title={isCurrentUser && target.is_active ? 'No puedes desactivar tu propia cuenta.' : undefined}
                        type="button"
                      >
                        {updatingUserId === target.id
                          ? `${target.is_active ? 'Desactivando' : 'Activando'}...`
                          : target.is_active ? 'Desactivar' : 'Activar'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {confirmationTarget && (
        <ConfirmationDialog
          confirmLabel={confirmationTarget.is_active ? 'Desactivar' : 'Activar'}
          destructive={confirmationTarget.is_active}
          message={`¿${confirmationTarget.is_active ? 'Desactivar' : 'Activar'} la cuenta de ${confirmationTarget.username}?`}
          onCancel={() => setConfirmationTarget(null)}
          onConfirm={confirmToggleActive}
          submitting={updatingUserId === confirmationTarget.id}
          title="Confirmar cambio de estado"
        />
      )}
    </DashboardPage>
  )
}

export default UsersPage
