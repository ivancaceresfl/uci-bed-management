import { useAuth } from '../../auth/useAuth.js'
import { Link } from 'react-router-dom'
import { DashboardPage } from '../beds/DashboardChrome.jsx'

function HomePage() {
  const { user } = useAuth()

  return (
    <DashboardPage
      subtitle="Resumen de gestión operativa"
      title="Inicio"
    >
      <section className="home-card glass" aria-labelledby="welcome-title">
        <h2 id="welcome-title">Bienvenido, {user.first_name || user.username}</h2>
        <dl className="user-details">
          <div>
            <dt>Usuario</dt>
            <dd>{user.username}</dd>
          </div>
          <div>
            <dt>Rol</dt>
            <dd>{user.role}</dd>
          </div>
        </dl>
      </section>

      <section className="home-card module-card glass" aria-labelledby="beds-title">
        <div>
          <h2 id="beds-title">Camas</h2>
          <p>Consulta el estado actual de las camas de UCI.</p>
        </div>
        <Link className="secondary-button button-link" to="/beds">
          Abrir tablero
        </Link>
      </section>

      {['administrador', 'medico', 'enfermeria'].includes(user.role) && (
        <section
          aria-labelledby="checklist-title"
          className="home-card module-card glass"
        >
          <div>
            <h2 id="checklist-title">Checklist de medicación</h2>
            <p>Consulta las dosis del turno actual y las atrasadas recientes.</p>
          </div>
          <Link className="secondary-button button-link" to="/checklist">
            Abrir checklist
          </Link>
        </section>
      )}

      {user.role === 'laboratorio' && (
        <section className="home-card module-card glass" aria-labelledby="laboratory-title">
          <div>
            <h2 id="laboratory-title">Laboratorio</h2>
            <p>Consulta solicitudes, registra muestras y carga resultados.</p>
          </div>
          <Link className="secondary-button button-link" to="/lab">
            Abrir bandeja
          </Link>
        </section>
      )}

      {['administrador', 'limpieza', 'mantenimiento'].includes(user.role) && (
        <section
          aria-labelledby="housekeeping-title"
          className="home-card module-card glass"
        >
          <div>
            <h2 id="housekeeping-title">
              {user.role === 'administrador'
                ? 'Limpieza y mantenimiento'
                : user.role === 'limpieza'
                  ? 'Limpieza'
                  : 'Mantenimiento'}
            </h2>
            <p>Consulta las tareas operativas pendientes y en proceso.</p>
          </div>
          <Link className="secondary-button button-link" to="/tasks">
            Abrir bandeja
          </Link>
        </section>
      )}

      {user.role === 'administrador' && (
        <section className="home-card admin-card glass" aria-labelledby="admin-title">
          <h2 id="admin-title">Administración</h2>
          <ul className="admin-links">
            <li>
              <Link className="secondary-button button-link" to="/users">
                Gestionar usuarios
              </Link>
            </li>
            <li>
              <Link className="secondary-button button-link" to="/beds/manage">
                Administrar camas
              </Link>
            </li>
          </ul>
        </section>
      )}
    </DashboardPage>
  )
}

export default HomePage
