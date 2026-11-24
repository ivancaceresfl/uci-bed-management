import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

function UsersAccess({ children }) {
  const { user } = useAuth()

  if (user.role !== 'administrador') {
    return (
      <DashboardPage title="Usuarios">
        <section className="home-card glass" role="alert">
          <p>No autorizado para gestionar usuarios.</p>
        </section>
      </DashboardPage>
    )
  }

  return children
}

export default UsersAccess
