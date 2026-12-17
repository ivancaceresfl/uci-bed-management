import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { useNotifications } from './notificationsContext.js'

const AREA_LABELS = {
  'bed.cleaning': 'Camas',
  'bed.maintenance': 'Camas',
  'bed.available': 'Camas',
  'lab.request_created': 'Laboratorio',
  'lab.result_recorded': 'Laboratorio',
  'clinical.indication_created': 'Clínica',
  'waitlist.critical_registered': 'Lista de espera',
}

const NOTIFICATION_ROUTES = {
  'bed.cleaning': () => '/tasks',
  'bed.maintenance': () => '/tasks',
  'bed.available': () => '/beds',
  'lab.request_created': () => '/lab',
  'lab.result_recorded': (notification) => (
    Number.isInteger(notification.bed_id)
      ? `/beds/${notification.bed_id}/patient`
      : null
  ),
  'clinical.indication_created': (notification) => (
    Number.isInteger(notification.bed_id)
      ? `/beds/${notification.bed_id}/patient`
      : null
  ),
  'waitlist.critical_registered': () => '/waitlist',
}

const RELATIVE_TIME_FORMATTER = new Intl.RelativeTimeFormat('es', {
  numeric: 'auto',
})
const FULL_DATE_FORMATTER = new Intl.DateTimeFormat('es-BO', {
  dateStyle: 'full',
  timeStyle: 'short',
  timeZone: 'America/La_Paz',
})

function getRelativeTime(value) {
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) {
    return 'Fecha no disponible'
  }

  const elapsedSeconds = Math.round((timestamp - Date.now()) / 1000)
  const units = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ]

  for (const [unit, secondsPerUnit] of units) {
    if (Math.abs(elapsedSeconds) >= secondsPerUnit) {
      return RELATIVE_TIME_FORMATTER.format(
        Math.round(elapsedSeconds / secondsPerUnit),
        unit,
      )
    }
  }
  return RELATIVE_TIME_FORMATTER.format(elapsedSeconds, 'second')
}

function getFullDate(value) {
  const date = new Date(value)
  return Number.isFinite(date.getTime())
    ? FULL_DATE_FORMATTER.format(date)
    : 'Fecha no disponible'
}

function getDestination(notification) {
  return NOTIFICATION_ROUTES[notification.event_type]?.(notification) ?? null
}

function BellIcon() {
  return (
    <svg
      aria-hidden="true"
      fill="none"
      height="22"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.8"
      viewBox="0 0 24 24"
      width="22"
    >
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
      <path d="M10 21h4" />
    </svg>
  )
}

function getPanelPosition(trigger, panel) {
  const triggerBounds = trigger.getBoundingClientRect()
  const panelBounds = panel.getBoundingClientRect()
  const margin = 12
  const maxLeft = Math.max(
    margin,
    window.innerWidth - panelBounds.width - margin,
  )
  const maxTop = Math.max(
    margin,
    window.innerHeight - panelBounds.height - margin,
  )

  return {
    left: Math.min(Math.max(triggerBounds.right + margin, margin), maxLeft),
    top: Math.min(Math.max(triggerBounds.top, margin), maxTop),
  }
}

export default function NotificationCenter() {
  const navigate = useNavigate()
  const {
    connectionStatus,
    error,
    items,
    loading,
    markAllRead,
    markRead,
    refresh,
    retryConnection,
    unreadCount,
  } = useNotifications()
  const [open, setOpen] = useState(false)
  const [panelPosition, setPanelPosition] = useState({ left: 12, top: 12 })
  const [actionError, setActionError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const triggerRef = useRef(null)
  const panelRef = useRef(null)
  const closeRef = useRef(null)

  const closePanel = useCallback(() => {
    setOpen(false)
    window.requestAnimationFrame(() => {
      const currentTrigger = triggerRef.current
      const trigger = currentTrigger?.isConnected
        ? currentTrigger
        : document.querySelector('.notification-center__trigger')
      trigger?.focus()
    })
  }, [])

  useEffect(() => {
    if (open) {
      closeRef.current?.focus()
    }
  }, [open])

  useLayoutEffect(() => {
    if (!open) {
      return undefined
    }

    function updatePanelPosition() {
      if (!triggerRef.current || !panelRef.current) {
        return
      }

      const nextPosition = getPanelPosition(
        triggerRef.current,
        panelRef.current,
      )
      setPanelPosition((currentPosition) => (
        currentPosition.left === nextPosition.left
        && currentPosition.top === nextPosition.top
          ? currentPosition
          : nextPosition
      ))
    }

    function handleOutsidePointerDown(event) {
      if (
        !panelRef.current?.contains(event.target)
        && !triggerRef.current?.contains(event.target)
      ) {
        closePanel()
      }
    }

    updatePanelPosition()
    document.addEventListener('pointerdown', handleOutsidePointerDown)
    window.addEventListener('resize', updatePanelPosition)
    window.addEventListener('scroll', updatePanelPosition, true)
    return () => {
      document.removeEventListener('pointerdown', handleOutsidePointerDown)
      window.removeEventListener('resize', updatePanelPosition)
      window.removeEventListener('scroll', updatePanelPosition, true)
    }
  }, [
    open,
    items.length,
    loading,
    error,
    actionError,
    connectionStatus,
    closePanel,
  ])

  function handlePanelKeyDown(event) {
    if (event.key === 'Escape') {
      event.preventDefault()
      closePanel()
      return
    }

    if (event.key !== 'Tab') {
      return
    }
    const focusable = panelRef.current?.querySelectorAll(
      'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
    )
    if (!focusable?.length) {
      event.preventDefault()
      return
    }

    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

  async function handleNotificationClick(notification) {
    setSubmitting(true)
    setActionError('')
    try {
      if (!notification.is_read) {
        await markRead(notification.id)
      }
    } catch {
      setActionError('No se pudo marcar la notificación como leída.')
    } finally {
      setSubmitting(false)
    }

    const destination = getDestination(notification)
    closePanel()
    if (destination) {
      navigate(destination)
      window.requestAnimationFrame(() => {
        document.querySelector('.notification-center__trigger')?.focus()
      })
    }
  }

  async function handleMarkAllRead() {
    setSubmitting(true)
    setActionError('')
    try {
      await markAllRead()
    } catch {
      setActionError('No se pudieron marcar todas como leídas.')
    } finally {
      setSubmitting(false)
    }
  }

  function togglePanel() {
    if (open) {
      closePanel()
      return
    }
    setActionError('')
    setOpen(true)
    void refresh()
  }

  const connectionLabel = {
    live: 'En vivo',
    reconnecting: 'Reconectando...',
    offline: 'Sin conexión; los datos se actualizan cada 15 segundos',
  }[connectionStatus]

  const panel = open && (
    <section
      aria-labelledby="notification-center-title"
      aria-modal="false"
      className="notification-center__panel glass"
      id="notification-center-panel"
      onKeyDown={handlePanelKeyDown}
      ref={panelRef}
      role="dialog"
      style={{
        left: `${panelPosition.left}px`,
        top: `${panelPosition.top}px`,
      }}
    >
      <header className="notification-center__header">
        <div>
          <h2 id="notification-center-title">Notificaciones</h2>
          <p aria-live="polite" className="notification-center__connection">
            {connectionLabel}
          </p>
        </div>
        <button
          aria-label="Cerrar notificaciones"
          className="notification-center__close"
          onClick={closePanel}
          ref={closeRef}
          type="button"
        >
          Cerrar
        </button>
      </header>

      {connectionStatus === 'offline' && (
        <button
          className="notification-center__retry secondary-button"
          onClick={retryConnection}
          type="button"
        >
          Reintentar conexión
        </button>
      )}

      {actionError && (
        <p className="message message-error" role="alert">
          {actionError}
        </p>
      )}
      {error && (
        <p className="message message-error" role="alert">
          {error}
        </p>
      )}

      <button
        className="notification-center__mark-all secondary-button"
        disabled={submitting || unreadCount === 0}
        onClick={handleMarkAllRead}
        type="button"
      >
        Marcar todas como leídas
      </button>

      {loading && items.length === 0 ? (
        <p aria-live="polite" className="notification-center__state">
          Cargando notificaciones...
        </p>
      ) : items.length === 0 ? (
        !error && (
          <p aria-live="polite" className="notification-center__state">
            Sin notificaciones
          </p>
        )
      ) : (
        <ul className="notification-center__list">
          {items.map((notification) => (
            <li key={notification.id}>
              <button
                className={`notification-center__item${notification.is_read ? '' : ' is-unread'}`}
                disabled={submitting}
                onClick={() => handleNotificationClick(notification)}
                type="button"
              >
                <span className="notification-center__item-heading">
                  <strong>
                    {AREA_LABELS[notification.event_type] ?? 'Notificación'}
                  </strong>
                  <span className="notification-center__read-state">
                    {notification.is_read ? 'Leída' : 'No leída'}
                  </span>
                </span>
                <span className="notification-center__message">
                  {notification.message}
                </span>
                {notification.bed_code && (
                  <span className="notification-center__bed-code">
                    Cama {notification.bed_code}
                  </span>
                )}
                <time
                  className="notification-center__time"
                  dateTime={notification.created_at}
                  title={getFullDate(notification.created_at)}
                >
                  {getRelativeTime(notification.created_at)}
                </time>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )

  return (
    <>
      <div className="notification-center">
        <button
          aria-controls="notification-center-panel"
          aria-expanded={open}
          aria-label={`Notificaciones, ${unreadCount} sin leer`}
          className="notification-center__trigger"
          onClick={togglePanel}
          ref={triggerRef}
          title={`Notificaciones, ${unreadCount} sin leer`}
          type="button"
        >
          <BellIcon />
          {unreadCount > 0 && (
            <span aria-hidden="true" className="notification-center__badge">
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          )}
        </button>
      </div>
      {panel && createPortal(panel, document.body)}
    </>
  )
}
