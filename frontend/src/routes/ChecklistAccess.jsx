import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

const CHECKLIST_READ_ROLES = new Set([
  'administrador',
  'medico',
  'enfermeria',
])

function ChecklistAccess({ children }) {
  const { user } = useAuth()

  if (!CHECKLIST_READ_ROLES.has(user.role)) {
    return (
      <DashboardPage title="Checklist">
        <p className="message message-error" role="alert">
          No autorizado
        </p>
      </DashboardPage>
    )
  }
  return children
}

export default ChecklistAccess
