import { useAuth } from '../auth/useAuth.js'
import { DashboardPage } from '../features/beds/DashboardChrome.jsx'

function LaboratoryAccess({ children }) {
  const { user } = useAuth()

  if (user.role !== 'laboratorio') {
    return (
      <DashboardPage title="Laboratorio">
        <p className="message message-error" role="alert">
          No autorizado
        </p>
      </DashboardPage>
    )
  }
  return children
}

export default LaboratoryAccess
