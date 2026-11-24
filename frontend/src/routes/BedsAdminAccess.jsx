import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

function BedsAdminAccess({ children }) {
  const { user } = useAuth()

  if (user.role !== 'administrador') {
    return (
      <DashboardPage title="Administrar camas">
        <section className="home-card glass" role="alert">
          <p>No autorizado para administrar camas.</p>
          <Link className="secondary-button button-link" to="/beds">
            Volver al tablero de camas
          </Link>
        </section>
      </DashboardPage>
    )
  }

  return children
}

export default BedsAdminAccess
