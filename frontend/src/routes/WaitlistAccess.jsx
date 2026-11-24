import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'
import { WAITLIST_READ_ROLES } from '../features/waitlist/waitlistApi.js'

function WaitlistAccess({ children }) {
  const { user } = useAuth()

  if (!WAITLIST_READ_ROLES.includes(user.role)) {
    return (
      <DashboardPage title="Lista de espera">
        <section className="home-card glass" role="alert">
          <p>No autorizado para consultar la lista de espera.</p>
          <Link className="secondary-button button-link" to="/beds">
            Volver al tablero de camas
          </Link>
        </section>
      </DashboardPage>
    )
  }

  return children
}

export default WaitlistAccess
