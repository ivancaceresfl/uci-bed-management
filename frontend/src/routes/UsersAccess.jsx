import { useAuth } from '../auth/useAuth.js'

function UsersAccess({ children }) {
  const { user } = useAuth()

  if (user.role !== 'administrador') {
    return (
      <main className="page-status" role="alert">
        No autorizado para gestionar usuarios.
      </main>
    )
  }

  return children
}

export default UsersAccess
