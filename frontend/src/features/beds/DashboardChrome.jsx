import { useRef } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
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

function BarraLateralIconos() {
  const { user } = useAuth()

  return (
    <nav aria-label="Navegación principal" className="dashboard-sidebar">
      <NavLink
        aria-label="Camas"
        className={({ isActive }) =>
          `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
        }
        end={false}
        title="Camas"
        to="/beds"
      >
        <span aria-hidden="true">C</span>
      </NavLink>
      {WAITLIST_READ_ROLES.has(user.role) && (
        <NavLink
          aria-label="Espera"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          title="Espera"
          to="/waitlist"
        >
          <span aria-hidden="true">E</span>
        </NavLink>
      )}
      {user.role === 'administrador' && (
        <NavLink
          aria-label="Usuarios"
          className={({ isActive }) =>
            `dashboard-sidebar__item${isActive ? ' is-active' : ''}`
          }
          title="Usuarios"
          to="/users"
        >
          <span aria-hidden="true">U</span>
        </NavLink>
      )}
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
  children,
  ...headerProps
}) {
  return (
    <div className="dashboard-layout">
      <BarraLateralIconos />
      <main className="dashboard-content">
        <DashboardHeader
          actions={actions}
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
