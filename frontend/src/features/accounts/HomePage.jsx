import { useAuth } from '../../auth/useAuth.js'
import { Link } from 'react-router-dom'

function HomePage() {
  const { logout, user } = useAuth()

  return (
    <main className="home-page">
      <header className="home-header">
        <div>
          <p className="eyebrow">Gestión operativa UCI</p>
          <h1>Inicio</h1>
        </div>
        <button className="secondary-button" onClick={logout} type="button">
          Cerrar sesión
        </button>
      </header>

      <section className="user-card" aria-labelledby="welcome-title">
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

      <section className="user-card module-card" aria-labelledby="beds-title">
        <div>
          <h2 id="beds-title">Camas</h2>
          <p>Consulta el estado actual de las camas de UCI.</p>
        </div>
        <Link className="primary-button button-link" to="/beds">
          Abrir tablero
        </Link>
      </section>

      {user.role === 'administrador' && (
        <section className="user-card admin-card" aria-labelledby="admin-title">
          <h2 id="admin-title">Administración</h2>
          <ul className="admin-links">
            <li>
              <Link className="table-link" to="/users">Gestionar usuarios</Link>
            </li>
            <li>
              <Link className="table-link" to="/beds/manage">
                Administrar camas
              </Link>
            </li>
          </ul>
        </section>
      )}
    </main>
  )
}

export default HomePage
