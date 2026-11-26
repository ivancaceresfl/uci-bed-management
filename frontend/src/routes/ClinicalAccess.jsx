import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

const CLINICAL_READ_ROLES = new Set([
  'administrador',
  'medico',
  'enfermeria',
])

function ClinicalAccess({ children }) {
  const { user } = useAuth()

  if (!CLINICAL_READ_ROLES.has(user.role)) {
    return (
      <DashboardPage title="Ficha clínica">
        <p className="message message-error" role="alert">
          No autorizado
        </p>
      </DashboardPage>
    )
  }
  return children
}

export default ClinicalAccess
