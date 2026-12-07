import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

const HOUSEKEEPING_READ_ROLES = new Set([
  'administrador',
  'limpieza',
  'mantenimiento',
])

function HousekeepingAccess({ children }) {
  const { user } = useAuth()

  if (!HOUSEKEEPING_READ_ROLES.has(user.role)) {
    return (
      <DashboardPage title="Limpieza y mantenimiento">
        <p className="message message-error" role="alert">
          No autorizado
        </p>
      </DashboardPage>
    )
  }
  return children
}

export default HousekeepingAccess
