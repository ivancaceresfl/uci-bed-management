import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useAuth } from '../../auth/useAuth.js'
import useSignalRefresh from '../notifications/useSignalRefresh.js'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  getClinicalApiMessage,
  getClinicalValidationErrors,
  getLabTray,
  recordLabResult,
  takeLabSample,
} from '../clinical/clinicalApi.js'
import ClinicalActionDialog from '../clinical/ClinicalActionDialog.jsx'
import {
  getExamLabel,
  getLabStatusLabel,
  getPriorityLabel,
} from '../clinical/clinicalPresentation.js'

const REFRESH_INTERVAL_MS = 15_000
const LAB_REFRESH_ROLES = new Set(['administrador', 'medico', 'laboratorio'])
const STATUS_FILTERS = [
  { value: 'todas', label: 'Todas' },
  { value: 'pendiente', label: 'Pendientes' },
  { value: 'muestra_tomada', label: 'Muestra tomada' },
]

function formatElapsedTime(createdAt, now) {
  const createdTime = new Date(createdAt).getTime()
  if (!Number.isFinite(createdTime)) {
    return '—'
  }
  const elapsedSeconds = Math.max(0, Math.floor((now - createdTime) / 1000))
  const days = Math.floor(elapsedSeconds / 86_400)
  const hours = Math.floor((elapsedSeconds % 86_400) / 3600)
  const minutes = Math.floor((elapsedSeconds % 3600) / 60)
  if (days > 0) {
    return `${days} d ${hours} h`
  }
  if (hours > 0) {
    return `${hours} h ${minutes} min`
  }
  return `${minutes} min`
}

function getTrayError(error) {
  if (error.response?.status === 403) {
    return 'No autorizado'
  }
  return getClinicalApiMessage(error, 'No se pudo cargar la bandeja de laboratorio.')
}

function LabTrayPage() {
  const { user } = useAuth()
  const [requests, setRequests] = useState(null)
  const [statusFilter, setStatusFilter] = useState('todas')
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [dialog, setDialog] = useState(null)
  const [dialogError, setDialogError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [busyRequestId, setBusyRequestId] = useState(null)
  const dialogTrigger = useRef(null)
  const filterRef = useRef(null)
  const actionInProgress = useRef(false)
  const dialogOpenRef = useRef(false)

  const refreshTray = useCallback(async ({ isCurrent = () => true } = {}) => {
    try {
      const tray = await getLabTray()
      if (isCurrent() && !dialogOpenRef.current) {
        setRequests(tray)
        setLastUpdatedAt(Date.now())
        setErrorMessage('')
      }
    } catch (error) {
      if (isCurrent() && !dialogOpenRef.current) {
        setErrorMessage(getTrayError(error))
      }
    } finally {
      if (isCurrent() && !dialogOpenRef.current) {
        setLoading(false)
      }
    }
  }, [])
  const requestRefresh = useSignalRefresh({
    topics: LAB_REFRESH_ROLES.has(user.role) ? ['lab'] : [],
    userId: user.id,
    userRole: user.role,
    refresh: refreshTray,
    paused: Boolean(dialog),
  })

  useEffect(() => {
    void requestRefresh()
    const intervalId = window.setInterval(
      () => void requestRefresh(),
      REFRESH_INTERVAL_MS,
    )
    return () => window.clearInterval(intervalId)
  }, [requestRefresh])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  const visibleRequests = useMemo(() => {
    if (!Array.isArray(requests)) {
      return []
    }
    if (statusFilter === 'todas') {
      return requests
    }
    return requests.filter((request) => request.status === statusFilter)
  }, [requests, statusFilter])

  function openDialog(type, request, event) {
    dialogTrigger.current = event.currentTarget
    dialogOpenRef.current = true
    setDialog({ type, request })
    setDialogError('')
    setFieldErrors({})
  }

  function restoreFocus() {
    window.requestAnimationFrame(() => {
      const target = dialogTrigger.current?.isConnected
        ? dialogTrigger.current
        : filterRef.current
      target?.focus()
    })
  }

  function closeDialog() {
    if (submitting) {
      return
    }
    dialogOpenRef.current = false
    setDialog(null)
    setDialogError('')
    setFieldErrors({})
    restoreFocus()
  }

  async function submitAction(payload) {
    if (!dialog || actionInProgress.current) {
      return
    }
    actionInProgress.current = true
    setSubmitting(true)
    setDialogError('')
    setFieldErrors({})
    setBusyRequestId(dialog.request.id)

    try {
      if (dialog.type === 'sample') {
        await takeLabSample(dialog.request.id)
      } else {
        await recordLabResult(dialog.request.id, payload.result_text)
      }
      dialogOpenRef.current = false
      setDialog(null)
      dialogTrigger.current = null
      restoreFocus()
    } catch (error) {
      const validation = getClinicalValidationErrors(error)
      setFieldErrors(validation.fieldErrors)
      setDialogError(
        validation.formError
        || getClinicalApiMessage(error, 'No se pudo completar la acción.'),
      )
    } finally {
      actionInProgress.current = false
      setSubmitting(false)
      setBusyRequestId(null)
      void requestRefresh()
    }
  }

  const subtitle = lastUpdatedAt === null
    ? 'Bandeja de solicitudes de laboratorio'
    : `Actualizado hace ${Math.max(0, Math.floor((now - lastUpdatedAt) / 1000))} s`

  return (
    <DashboardPage
      title="Laboratorio"
      subtitle={subtitle}
      now={now}
      updatedAt={lastUpdatedAt}
    >
      <section aria-label="Filtrar solicitudes" className="lab-tray-toolbar glass">
        <label htmlFor="lab-tray-status">Estado</label>
        <select
          id="lab-tray-status"
          onChange={(event) => setStatusFilter(event.target.value)}
          ref={filterRef}
          value={statusFilter}
        >
          {STATUS_FILTERS.map((filter) => (
            <option key={filter.value} value={filter.value}>
              {filter.label}
            </option>
          ))}
        </select>
      </section>

      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}
      {loading && requests === null && !errorMessage && (
        <p aria-live="polite" className="page-status">
          Cargando solicitudes...
        </p>
      )}

      {requests !== null && visibleRequests.length === 0 && !errorMessage && (
        <section aria-live="polite" className="empty-state glass">
          {statusFilter === 'muestra_tomada'
            ? 'No hay solicitudes con muestra tomada.'
            : 'No hay solicitudes pendientes'}
        </section>
      )}

      {visibleRequests.length > 0 && (
        <section aria-label="Solicitudes del laboratorio" className="lab-tray-card glass">
          <div className="lab-tray-table-scroll" tabIndex="0">
            <table className="lab-tray-table">
              <thead>
                <tr>
                  <th scope="col">Prioridad</th>
                  <th scope="col">Examen</th>
                  <th scope="col">Paciente</th>
                  <th scope="col">Cama</th>
                  <th scope="col">Indicaciones para la toma de muestra</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Tiempo transcurrido</th>
                  <th scope="col">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {visibleRequests.map((request) => (
                  <tr key={request.id}>
                    <td>
                      <span className={`status-pill ${request.priority === 'urgente'
                        ? 'status-pill--urgent'
                        : 'status-pill--active'}`}
                      >
                        {request.priority_label ?? getPriorityLabel(request.priority)}
                      </span>
                    </td>
                    <td>{request.exam_label ?? getExamLabel(request.exam)}</td>
                    <td>
                      {request.full_name ?? '—'}
                      {request.age !== undefined && request.age !== null
                        ? ` · ${request.age} años`
                        : ''}
                    </td>
                    <td>{request.bed_code ?? '—'}</td>
                    <td>{request.notes || '—'}</td>
                    <td>
                      <span className={`status-pill ${request.status === 'pendiente'
                        ? 'status-pill--active'
                        : 'status-pill--inactive'}`}
                      >
                        {getLabStatusLabel(request.status)}
                      </span>
                    </td>
                    <td>{formatElapsedTime(request.created_at, now)}</td>
                    <td>
                      <div className="lab-tray-actions">
                        {request.status === 'pendiente' && (
                          <button
                            className="secondary-button"
                            disabled={busyRequestId === request.id}
                            onClick={(event) => openDialog('sample', request, event)}
                            type="button"
                          >
                            Registrar toma de muestra
                          </button>
                        )}
                        {request.status === 'muestra_tomada' && (
                          <button
                            className="primary-button"
                            disabled={busyRequestId === request.id}
                            onClick={(event) => openDialog('result', request, event)}
                            type="button"
                          >
                            Cargar resultado
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {dialog && (
        <ClinicalActionDialog
          errorMessage={dialogError}
          fieldErrors={fieldErrors}
          onCancel={closeDialog}
          onSubmit={submitAction}
          submitting={submitting}
          type={dialog.type}
        />
      )}
    </DashboardPage>
  )
}

export default LabTrayPage
