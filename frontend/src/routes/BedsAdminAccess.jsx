import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'

function BedsAdminAccess({ children }) {
  const { user } = useAuth()

  if (user.role !== 'administrador') {
    return (
      <main className="page-status" role="alert">
        <p>No autorizado para administrar camas.</p>
        <Link className="table-link" to="/beds">
          Volver al tablero de camas
        </Link>
      </main>
    )
  }

  return children
}

export default BedsAdminAccess
