import { useCallback, useEffect, useRef, useState } from 'react'
import { useAuth } from '../../auth/useAuth.js'
import useSignalRefresh from '../notifications/useSignalRefresh.js'
import {
  getBedApiMessage,
  getBedsForAssignment,
} from '../beds/bedsApi.js'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  assignWaitlistEntry,
  cancelWaitlistEntry,
  changeWaitlistSeverity,
  createWaitlistEntry,
  getWaitlistApiMessage,
  getWaitlistEntries,
  getWaitlistValidationErrors,
  WAITLIST_REFRESH_INTERVAL_MS,
  WAITLIST_UPDATED_EVENT,
} from './waitlistApi.js'
import {
  getSeverityClass,
  formatDischargeDateTime,
  getDischargeReasonLabel,
  getSeverityLabel,
  getWaitTimeLabel,
} from './waitlistPresentation.js'
import WaitlistActionDialog from './WaitlistActionDialog.jsx'

const WAITLIST_MANAGE_ROLES = new Set(['administrador', 'medico'])

const WAITLIST_STATUSES = [
  { value: 'en_espera', label: 'En espera' },
  { value: 'asignado', label: 'Asignados' },
  { value: 'cancelado', label: 'Cancelados' },
  { value: 'egresado', label: 'Egresados' },
]

function WaitlistEntryCard({ entry, now, canManage, onOpenAction }) {
  const patientTitle = entry.full_name || (
    entry.id === undefined ? 'Entrada de espera' : `Entrada #${entry.id}`
  )

  return (
    <article className="waitlist-card glass">
      <div className="waitlist-card__heading">
        <div>
          <h2>{patientTitle}</h2>
          {entry.document_number !== undefined && entry.document_number !== null && (
            <p className="waitlist-card__document">
              Documento: {entry.document_number || 'No informado'}
            </p>
          )}
        </div>
        {entry.suggested === true && (
          <span className="waitlist-suggested">Sugerido</span>
        )}
      </div>

      <div className="waitlist-card__metadata">
        {entry.age !== undefined && entry.age !== null && (
          <p>Edad: {entry.age}</p>
        )}
        {entry.reason && <p className="waitlist-card__reason">{entry.reason}</p>}
      </div>

      <div className="waitlist-card__footer">
        {entry.severity !== undefined && entry.severity !== null && (
          <span className={`waitlist-severity ${getSeverityClass(entry.severity)}`}>
            {getSeverityLabel(entry.severity)}
          </span>
        )}
        <span className="waitlist-card__wait">
          Espera: {getWaitTimeLabel(entry, now)}
        </span>
        {Number.isFinite(entry.queue_position) && (
          <span className="waitlist-card__position">
            Posición: {entry.queue_position}
          </span>
        )}
      </div>

      {canManage && entry.status === 'en_espera' && (
        <div
          aria-label={`Acciones para ${patientTitle}`}
          className="waitlist-card__actions"
        >
          <button
            className="secondary-button"
            onClick={(event) => onOpenAction('severity', entry, event)}
            type="button"
          >
            Cambiar gravedad
          </button>
          <button
            className="secondary-button"
            onClick={(event) => onOpenAction('assign', entry, event)}
            type="button"
          >
            Asignar cama
          </button>
          <button
            className="secondary-button row-action--danger"
            onClick={(event) => onOpenAction('cancel', entry, event)}
            type="button"
          >
            Cancelar
          </button>
        </div>
      )}
    </article>
  )
}

function WaitlistPage() {
  const { user } = useAuth()
  const canManage = WAITLIST_MANAGE_ROLES.has(user.role)
  const [statusFilter, setStatusFilter] = useState('en_espera')
  const [entries, setEntries] = useState(null)
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [errorMessage, setErrorMessage] = useState('')
  const [actionDialog, setActionDialog] = useState(null)
  const [actionError, setActionError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [assignableBeds, setAssignableBeds] = useState([])
  const [bedsLoading, setBedsLoading] = useState(false)
  const [bedsError, setBedsError] = useState('')
  const actionInProgress = useRef(false)
  const bedRequestId = useRef(0)
  const dialogTrigger = useRef(null)
  const registerButton = useRef(null)
  const actionDialogRef = useRef(false)

  const refreshWaitlist = useCallback(async ({
    topics,
    isCurrent = () => true,
  } = {}) => {
    if (!topics || topics.includes('waitlist')) {
      try {
        const loadedEntries = await getWaitlistEntries(statusFilter)
        if (isCurrent() && !actionDialogRef.current) {
          setEntries(loadedEntries)
          setLastUpdatedAt(Date.now())
          setErrorMessage('')
        }
      } catch (error) {
        if (isCurrent() && !actionDialogRef.current) {
          setErrorMessage(
            getWaitlistApiMessage(
              error,
              'No se pudo cargar la lista de espera.',
            ),
          )
        }
      }
    }

    if (topics?.includes('beds') && !actionDialogRef.current) {
      const currentRequestId = ++bedRequestId.current
      try {
        const beds = await getBedsForAssignment()
        if (isCurrent() && currentRequestId === bedRequestId.current) {
          setAssignableBeds(
            beds.filter((bed) => (
              bed.is_active === true && bed.status === 'disponible'
            )),
          )
          setBedsError('')
          setLastUpdatedAt(Date.now())
        }
      } catch (error) {
        if (isCurrent() && currentRequestId === bedRequestId.current) {
          setBedsError(getBedApiMessage(error, 'No se pudieron cargar las camas.'))
        }
      }
    }
  }, [statusFilter])
  const requestRefresh = useSignalRefresh({
    topics: ['waitlist', 'beds'],
    userId: user.id,
    userRole: user.role,
    refresh: refreshWaitlist,
    paused: Boolean(actionDialog),
  })

  useEffect(() => {
    void requestRefresh()
    const intervalId = window.setInterval(
      () => void requestRefresh(),
      WAITLIST_REFRESH_INTERVAL_MS,
    )

    return () => window.clearInterval(intervalId)
  }, [requestRefresh, statusFilter])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  const loading = entries === null && !errorMessage
  const updatedSubtitle = lastUpdatedAt === null
    ? 'Cola priorizada por el servidor'
    : `Cola priorizada por el servidor · Actualizado hace ${Math.max(0, Math.floor((now - lastUpdatedAt) / 1000))} s`
  const hasDischargedBy = entries?.some((entry) => (
    Object.prototype.hasOwnProperty.call(entry, 'discharged_by')
  )) ?? false

  function loadAssignableBeds() {
    const requestId = ++bedRequestId.current
    setAssignableBeds([])
    setBedsError('')
    setBedsLoading(true)

    getBedsForAssignment()
      .then((beds) => {
        if (requestId === bedRequestId.current) {
          setAssignableBeds(
            beds.filter((bed) => (
              bed.is_active === true && bed.status === 'disponible'
            )),
          )
        }
      })
      .catch((error) => {
        if (requestId === bedRequestId.current) {
          setBedsError(getBedApiMessage(error, 'No se pudieron cargar las camas.'))
        }
      })
      .finally(() => {
        if (requestId === bedRequestId.current) {
          setBedsLoading(false)
        }
      })
  }

  function openAction(type, entry, event) {
    dialogTrigger.current = event.currentTarget
    actionDialogRef.current = true
    setActionError('')
    setFieldErrors({})
    setActionDialog({ type, entry })
    if (type === 'assign') {
      loadAssignableBeds()
    } else {
      bedRequestId.current += 1
      setBedsLoading(false)
      setBedsError('')
      setAssignableBeds([])
    }
  }

  function closeAction() {
    actionDialogRef.current = false
    bedRequestId.current += 1
    setActionDialog(null)
    window.requestAnimationFrame(() => {
      if (dialogTrigger.current?.isConnected) {
        dialogTrigger.current.focus()
      } else {
        registerButton.current?.focus()
      }
    })
  }

  function refreshAfterMutation() {
    void requestRefresh(['waitlist'])
    window.dispatchEvent(new Event(WAITLIST_UPDATED_EVENT))
  }

  async function handleActionSubmit(payload) {
    if (!actionDialog || actionInProgress.current) {
      return
    }

    const { entry, type } = actionDialog
    actionInProgress.current = true
    setSubmitting(true)
    setActionError('')
    setFieldErrors({})

    try {
      if (type === 'register') {
        await createWaitlistEntry(payload)
      } else if (type === 'severity') {
        await changeWaitlistSeverity(entry.id, payload.severity)
      } else if (type === 'assign') {
        await assignWaitlistEntry(entry.id, payload.bed_id)
      } else if (type === 'cancel') {
        await cancelWaitlistEntry(entry.id, payload.reason)
      }

      refreshAfterMutation()
      closeAction()
    } catch (error) {
      if (type === 'register') {
        const validation = getWaitlistValidationErrors(error)
        setFieldErrors(validation.fieldErrors)
        setActionError(
          validation.formError
          || (Object.keys(validation.fieldErrors).length
            ? ''
            : getWaitlistApiMessage(
              error,
              'No se pudo registrar al paciente.',
            )),
        )
      } else {
        const fallbackMessages = {
          severity: 'No se pudo cambiar la gravedad.',
          assign: 'No se pudo asignar la cama.',
          cancel: 'No se pudo cancelar la entrada.',
        }
        setActionError(getWaitlistApiMessage(error, fallbackMessages[type]))

        if (type === 'assign') {
          refreshAfterMutation()
          loadAssignableBeds()
        }
      }
    } finally {
      actionInProgress.current = false
      setSubmitting(false)
    }
  }

  return (
    <DashboardPage
      actions={canManage && (
        <button
          className="primary-button"
          onClick={(event) => openAction('register', null, event)}
          ref={registerButton}
          type="button"
        >
          Registrar paciente
        </button>
      )}
      now={now}
      subtitle={updatedSubtitle}
      title="Lista de espera"
      updatedAt={lastUpdatedAt}
    >
      <section aria-label="Filtros de lista de espera" className="waitlist-toolbar glass">
        <label htmlFor="waitlist-status-filter">Estado</label>
        <select
          id="waitlist-status-filter"
          onChange={(event) => {
            setEntries(null)
            setErrorMessage('')
            setStatusFilter(event.target.value)
          }}
          value={statusFilter}
        >
          {WAITLIST_STATUSES.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </section>

      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}

      {loading ? (
        <p aria-live="polite" className="page-status">
          Cargando lista de espera...
        </p>
      ) : entries?.length === 0 ? (
        <section aria-live="polite" className="empty-state glass">
          No hay entradas para el estado seleccionado.
        </section>
      ) : statusFilter === 'egresado' && entries ? (
        <div
          aria-label="Pacientes egresados"
          className="clinical-table-scroll"
          tabIndex="0"
        >
          <table className="clinical-table waitlist-egressed-table">
            <caption className="visually-hidden">Pacientes egresados</caption>
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Edad</th>
                <th scope="col">Categoría de egreso</th>
                <th scope="col">Fecha y hora (La Paz)</th>
                {hasDischargedBy && <th scope="col">Egresado por (ID)</th>}
              </tr>
            </thead>
            <tbody>
              {entries.map((entry, index) => (
                <tr key={entry.id ?? `egresado-${index}`}>
                  <td>{entry.full_name ?? '—'}</td>
                  <td>{entry.age ?? '—'}</td>
                  <td>{getDischargeReasonLabel(entry.discharge_reason)}</td>
                  <td>{formatDischargeDateTime(entry.discharged_at)}</td>
                  {hasDischargedBy && (
                    <td>{entry.discharged_by ?? '—'}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : entries ? (
        <section aria-label="Entradas de lista de espera" className="waitlist-list">
          {entries.map((entry, index) => (
            <WaitlistEntryCard
              canManage={canManage}
              entry={entry}
              key={entry.id ?? `${entry.document_number ?? 'entrada'}-${index}`}
              now={now}
              onOpenAction={openAction}
            />
          ))}
        </section>
      ) : null}
      {actionDialog && canManage && (
        <WaitlistActionDialog
          beds={assignableBeds}
          bedsError={bedsError}
          bedsLoading={bedsLoading}
          entry={actionDialog.entry}
          errorMessage={actionError}
          fieldErrors={fieldErrors}
          key={`${actionDialog.type}:${actionDialog.entry?.id ?? 'new'}`}
          onCancel={closeAction}
          onSubmit={handleActionSubmit}
          submitting={submitting}
          type={actionDialog.type}
        />
      )}
    </DashboardPage>
  )
}

export default WaitlistPage
