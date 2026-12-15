import { useRef } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
import NotificationCenter from '../notifications/NotificationCenter.jsx'
import useDialogKeyboardNavigation from './useDialogKeyboardNavigation.js'

const ROLE_LABELS = {
  administrador: 'Administrador',
  medico: 'Médico',
  enfermeria: 'Enfermería',
  laboratorio: 'Laboratorio',
  limpieza: 'Limpieza',
  mantenimiento: 'Mantenimiento',
}

const WAITLIST_READ_ROLES = new Set([
  'administrador',
  'medico',
  'enfermeria',
])

const CHECKLIST_READ_ROLES = new Set([
  'administrador',
  'medico',
  'enfermeria',
])

function NavigationIcon({ name }) {
  const iconProps = {
    'aria-hidden': true,
    fill: 'none',
    height: 22,
    stroke: 'currentColor',
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    strokeWidth: 1.8,
    viewBox: '0 0 24 24',
    width: 22,
  }

  switch (name) {
    case 'home':
      return (
        <svg {...iconProps}>
          <path d="m3 10 9-7 9 7" />
          <path d="M5 9v12h14V9M9 21v-7h6v7" />
        </svg>
      )
    case 'beds':
      return (
        <svg {...iconProps}>
          <path d="M3 18V6m0 9h18v6M3 11h18v4M7 11V8h4a3 3 0 0 1 3 3" />
          <path d="M21 15v6" />
        </svg>
      )
    case 'waitlist':
      return (
        <svg {...iconProps}>
          <circle cx="5" cy="6" r="1" />
          <circle cx="5" cy="12" r="1" />
          <circle cx="5" cy="18" r="1" />
          <path d="M9 6h11M9 12h11M9 18h11" />
        </svg>
      )
    case 'laboratory':
      return (
        <svg {...iconProps}>
          <path d="M9 3h6m-5 0v7l-5.5 9.2A1.9 1.9 0 0 0 6.1 22h11.8a1.9 1.9 0 0 0 1.6-2.8L14 10V3" />
          <path d="M8 16h8m-6-3h4" />
        </svg>
      )
    case 'checklist':
      return (
        <svg {...iconProps}>
          <path d="M8 4h11v17H5V4h3Z" />
          <path d="M9 4V2h6v2M8 10l1.5 1.5L12 9m2 2h3m-9 5 1.5 1.5L12 15m2 2h3" />
        </svg>
      )
    case 'tasks':
      return (
        <svg {...iconProps}>
          <path d="M4 20h16M6 17l9-9m-3-3 3-3 3 3-3 3m-5 5 3 3M5 8h4m-2-2v4" />
          <path d="M4 20a2 2 0 0 1 2-2h10" />
        </svg>
      )
    case 'manageBeds':
      return (
        <svg {...iconProps}>
          <path d="M4 19V8h16v11M4 15h16M8 8V5h8v3" />
          <path d="M7 19v2m10-2v2" />
        </svg>
      )
    case 'users':
      return (
        <svg {...iconProps}>
          <circle cx="9" cy="8" r="3" />
          <path d="M3 20v-1a6 6 0 0 1 12 0v1H3Zm13-9a3 3 0 1 0 0-6m1 10a5 5 0 0 1 4 5" />
        </svg>
      )
    case 'logout':
      return (
        <svg {...iconProps}>
          <path d="M10 4H5v16h5m5-4 4-4-4-4m4 4H9" />
        </svg>
      )
    default:
      return null
  }
}

function BarraLateralIconos() {
  const { logout, user } = useAuth()

  return (
    <nav aria-label="Navegación principal" className="dashboard-sidebar">
      <NavLink
        aria-label="Inicio"
        className={({ isActive }) =>
          `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
        }
        end
        title="Inicio"
        to="/"
      >
        <NavigationIcon name="home" />
      </NavLink>
      <NavLink
        aria-label="Camas"
        className={({ isActive }) =>
          `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
        }
        end
        title="Camas"
        to="/beds"
      >
        <NavigationIcon name="beds" />
      </NavLink>
      {WAITLIST_READ_ROLES.has(user.role) && (
        <NavLink
          aria-label="Espera"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Espera"
          to="/waitlist"
        >
          <NavigationIcon name="waitlist" />
        </NavLink>
      )}
      {user.role === 'laboratorio' && (
        <NavLink
          aria-label="Laboratorio"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Laboratorio"
          to="/lab"
        >
          <NavigationIcon name="laboratory" />
        </NavLink>
      )}
      {CHECKLIST_READ_ROLES.has(user.role) && (
        <NavLink
          aria-label="Checklist"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Checklist"
          to="/checklist"
        >
          <NavigationIcon name="checklist" />
        </NavLink>
      )}
      {user.role === 'limpieza' && (
        <NavLink
          aria-label="Limpieza"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Limpieza"
          to="/tasks"
        >
          <NavigationIcon name="tasks" />
        </NavLink>
      )}
      {user.role === 'mantenimiento' && (
        <NavLink
          aria-label="Mantenimiento"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Mantenimiento"
          to="/tasks"
        >
          <NavigationIcon name="tasks" />
        </NavLink>
      )}
      {user.role === 'administrador' && (
        <NavLink
          aria-label="Tareas"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Tareas"
          to="/tasks"
        >
          <NavigationIcon name="tasks" />
        </NavLink>
      )}
      {user.role === 'administrador' && (
        <NavLink
          aria-label="Administrar camas"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Administrar camas"
          to="/beds/manage"
        >
          <NavigationIcon name="manageBeds" />
        </NavLink>
      )}
      {user.role === 'administrador' && (
        <NavLink
          aria-label="Usuarios"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          end
          title="Usuarios"
          to="/users"
        >
          <NavigationIcon name="users" />
        </NavLink>
      )}
      <NotificationCenter />
      <button
        aria-label="Cerrar sesión"
        className="dashboard-sidebar__logout"
        onClick={logout}
        title="Cerrar sesión"
        type="button"
      >
        <NavigationIcon name="logout" />
      </button>
    </nav>
  )
}

function DashboardHeader({
  title,
  subtitle,
  updatedAt,
  now,
  searchTerm,
  onSearchChange,
  actions,
  showBedTools = false,
  showManageBeds = false,
}) {
  const { user } = useAuth()
  const secondsSinceUpdate = updatedAt === null
    ? null
    : Math.max(0, Math.floor((now - updatedAt) / 1000))
  const headerSubtitle = subtitle ?? (
    <>
      <span>UCI</span>
      <span aria-hidden="true">·</span>
      <span>
        {secondsSinceUpdate === null
          ? 'Esperando actualización'
          : `Actualizado hace ${secondsSinceUpdate} s`}
      </span>
    </>
  )

  return (
    <header className="dashboard-header">
      <div className="dashboard-header__title">
        <h1>{title}</h1>
        <p className="dashboard-header__subtitle">{headerSubtitle}</p>
      </div>
      <div className="dashboard-header__tools">
        {actions ? (
          <div className="dashboard-header__actions">{actions}</div>
        ) : showBedTools ? (
          <>
            <label className="dashboard-search">
              <span className="visually-hidden">Buscar cama por código</span>
              <input
                aria-label="Buscar cama por código"
                onChange={(event) => onSearchChange(event.target.value)}
                placeholder="Buscar cama por código"
                type="search"
                value={searchTerm}
              />
            </label>
            {showManageBeds && (
              <Link className="secondary-button button-link" to="/beds/manage">
                Administrar camas
              </Link>
            )}
            <span className="dashboard-role">
              {ROLE_LABELS[user.role] || user.role}
            </span>
          </>
        ) : null}
      </div>
    </header>
  )
}

function DashboardPage({
  title,
  subtitle = 'Gestión operativa UCI',
  actions,
  showBedTools,
  showManageBeds,
  children,
  ...headerProps
}) {
  return (
    <div className="dashboard-layout">
      <BarraLateralIconos />
      <main className="dashboard-content">
        <DashboardHeader
          actions={actions}
          showManageBeds={showManageBeds}
          showBedTools={showBedTools}
          subtitle={subtitle}
          title={title}
          {...headerProps}
        />
        <div className="dashboard-page-content">{children}</div>
      </main>
    </div>
  )
}

function ConfirmationDialog({
  title,
  message,
  confirmLabel,
  destructive = false,
  submitting = false,
  errorMessage = '',
  onCancel,
  onConfirm,
}) {
  const dialogRef = useRef(null)
  useDialogKeyboardNavigation(dialogRef, onCancel, submitting)

  return (
    <div className="dialog-backdrop">
      <section
        aria-describedby="confirmation-dialog-message"
        aria-labelledby="confirmation-dialog-title"
        aria-modal="true"
        className="confirmation-dialog glass"
        ref={dialogRef}
        role="dialog"
      >
        <h2 id="confirmation-dialog-title">{title}</h2>
        <p id="confirmation-dialog-message">{message}</p>
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}
        <div className="form-actions">
          <button
            autoFocus
            className="secondary-button"
            disabled={submitting}
            onClick={onCancel}
            type="button"
          >
            Cancelar
          </button>
          <button
            className={`primary-button${destructive ? ' primary-button--danger' : ''}`}
            disabled={submitting}
            onClick={onConfirm}
            type="button"
          >
            {submitting ? 'Procesando...' : confirmLabel}
          </button>
        </div>
      </section>
    </div>
  )
}

function IndicadorKPI({ label, value }) {
  return (
    <section aria-label={`${label}: ${value}`} className="kpi-card glass">
      <p className="kpi-card__label">{label}</p>
      <p className="kpi-card__value">{value}</p>
    </section>
  )
}

function OcupacionKPI({ occupied, total, color }) {
  const percentage = total > 0 ? Math.round((occupied / total) * 100) : 0
  const radius = 28
  const circumference = 2 * Math.PI * radius
  const progress = (percentage / 100) * circumference

  return (
    <section
      aria-label={`Ocupación: ${occupied} de ${total} camas, ${percentage}%`}
      className="kpi-card kpi-card--occupancy glass"
    >
      <svg
        aria-hidden="true"
        className="kpi-card__ring"
        height="64"
        viewBox="0 0 64 64"
        width="64"
      >
        <circle
          className="kpi-card__ring-track"
          cx="32"
          cy="32"
          r={radius}
        />
        <circle
          className="kpi-card__ring-progress"
          cx="32"
          cy="32"
          r={radius}
          strokeDasharray={`${progress} ${circumference - progress}`}
          style={{ '--s': color }}
        />
      </svg>
      <div>
        <p className="kpi-card__label">Ocupación</p>
        <p className="kpi-card__value">{occupied} / {total}</p>
      </div>
    </section>
  )
}

export {
  BarraLateralIconos,
  ConfirmationDialog,
  DashboardHeader,
  DashboardPage,
  IndicadorKPI,
  OcupacionKPI,
}
