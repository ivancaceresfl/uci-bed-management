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

      {user.role === 'administrador' && (
        <p className="home-navigation">
          <Link className="table-link" to="/users">Gestionar usuarios</Link>
        </p>
      )}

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
    </main>
  )
}

export default HomePage
