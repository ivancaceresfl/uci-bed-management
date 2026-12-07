import { useEffect, useMemo, useRef, useState } from 'react'
import { useAuth } from '../../auth/useAuth.js'
import { ConfirmationDialog, DashboardPage } from '../beds/DashboardChrome.jsx'
import { getBedStatusColor } from '../beds/bedPresentation.js'
import ClinicalActionDialog from '../clinical/ClinicalActionDialog.jsx'
import {
  finishBedTask,
  getBedTasks,
  getHousekeepingApiMessage,
  startBedTask,
} from './housekeepingApi.js'
import {
  formatHousekeepingDateTime,
  formatTaskElapsedTime,
  getCleaningReasonLabel,
} from './housekeepingPresentation.js'

const REFRESH_INTERVAL_MS = 15_000
const TYPE_FILTERS = [
  { value: 'todas', label: 'Todas' },
  { value: 'limpieza', label: 'Limpieza' },
  { value: 'mantenimiento', label: 'Mantenimiento' },
]
const STATUS_FILTERS = [
  { value: 'abiertas', label: 'Pendientes y en proceso' },
  { value: 'finalizada', label: 'Finalizadas' },
]

function getTaskStatusClass(status) {
  return status === 'pendiente' ? 'status-pill--active' : 'status-pill--role'
}

function getTaskActor(task) {
  if (task.status === 'pendiente'
    && Object.prototype.hasOwnProperty.call(task, 'requested_by_username')) {
    return {
      label: 'Solicitada por',
      value: task.requested_by_username,
    }
  }
  if (task.status === 'en_proceso'
    && Object.prototype.hasOwnProperty.call(task, 'started_by_username')) {
    return {
      label: 'Iniciada por',
      value: task.started_by_username,
    }
  }
  if (task.status === 'finalizada'
    && Object.prototype.hasOwnProperty.call(task, 'finished_by_username')) {
    return {
      label: 'Finalizada por',
      value: task.finished_by_username,
    }
  }
  return null
}

function HousekeepingTasksPage() {
  const { user } = useAuth()
  const isAdministrator = user.role === 'administrador'
  const canOperate = user.role === 'limpieza' || user.role === 'mantenimiento'
  const [tasks, setTasks] = useState(null)
  const [typeFilter, setTypeFilter] = useState('todas')
  const [statusFilter, setStatusFilter] = useState('abiertas')
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [refreshCompletion, setRefreshCompletion] = useState(0)
  const [dialog, setDialog] = useState(null)
  const [dialogError, setDialogError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const dialogOpen = useRef(false)
  const dialogTrigger = useRef(null)
  const filterRef = useRef(null)
  const filterPanelRef = useRef(null)
  const restoreFocusAfterRefresh = useRef(false)
  const allowRefreshDuringDialog = useRef(false)
  const actionInProgress = useRef(false)

  useEffect(() => {
    let active = true
    let requestId = 0

    async function refreshTasks() {
      const currentRequestId = ++requestId
      const actionRefresh = allowRefreshDuringDialog.current
      try {
        const loadedTasks = await getBedTasks({
          status: statusFilter === 'finalizada' ? 'finalizada' : undefined,
        })
        if (active && currentRequestId === requestId
          && (!dialogOpen.current || actionRefresh)) {
          setTasks(loadedTasks)
          setLastUpdatedAt(Date.now())
          if (!dialogOpen.current) {
            setErrorMessage('')
          }
        }
      } catch (error) {
        if (active && currentRequestId === requestId && !dialogOpen.current) {
          setErrorMessage(
            getHousekeepingApiMessage(error, 'No se pudo cargar la bandeja de tareas.'),
          )
        }
      } finally {
        if (active && currentRequestId === requestId
          && (!dialogOpen.current || actionRefresh)) {
          setLoading(false)
          setRefreshCompletion((version) => version + 1)
          if (actionRefresh) {
            allowRefreshDuringDialog.current = false
          }
        }
      }
    }

    refreshTasks()
    const intervalId = window.setInterval(() => {
      if (!dialogOpen.current) {
        refreshTasks()
      }
    }, REFRESH_INTERVAL_MS)

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [statusFilter, refreshVersion])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  useEffect(() => {
    if (!restoreFocusAfterRefresh.current) {
      return
    }
    restoreFocusAfterRefresh.current = false
    window.requestAnimationFrame(() => {
      const target = dialogTrigger.current?.isConnected
        ? dialogTrigger.current
        : filterRef.current ?? filterPanelRef.current
      target?.focus()
    })
  }, [refreshCompletion])

  const visibleTasks = useMemo(() => {
    if (!Array.isArray(tasks)) {
      return []
    }
    if (!isAdministrator || typeFilter === 'todas') {
      return tasks
    }
    return tasks.filter((task) => task.task_type === typeFilter)
  }, [isAdministrator, tasks, typeFilter])

  function openDialog(type, task, event) {
    dialogTrigger.current = event.currentTarget
    dialogOpen.current = true
    setDialogError('')
    setDialog({ type, task })
  }

  function closeDialog() {
    if (submitting) {
      return
    }
    dialogOpen.current = false
    restoreFocusAfterRefresh.current = true
    setDialog(null)
    setDialogError('')
    setRefreshVersion((version) => version + 1)
  }

  async function submitAction(payload = {}) {
    if (!dialog || actionInProgress.current) {
      return
    }

    actionInProgress.current = true
    setSubmitting(true)
    setDialogError('')
    try {
      if (dialog.type === 'start') {
        await startBedTask(dialog.task.id)
      } else {
        await finishBedTask(
          dialog.task.id,
          payload.requires_maintenance === true,
        )
      }
      dialogOpen.current = false
      restoreFocusAfterRefresh.current = true
      setDialog(null)
      setRefreshVersion((version) => version + 1)
    } catch (error) {
      setDialogError(
        getHousekeepingApiMessage(error, 'No se pudo completar la acción.'),
      )
      allowRefreshDuringDialog.current = true
      setRefreshVersion((version) => version + 1)
    } finally {
      actionInProgress.current = false
      setSubmitting(false)
    }
  }

  const pageTitle = isAdministrator
    ? 'Limpieza y mantenimiento'
    : user.role === 'limpieza'
      ? 'Limpieza'
      : 'Mantenimiento'
  const subtitle = lastUpdatedAt === null
    ? 'Bandeja de tareas operativas'
    : `Actualizado hace ${Math.max(0, Math.floor((now - lastUpdatedAt) / 1000))} s`

  return (
    <DashboardPage
      now={now}
      subtitle={subtitle}
      title={pageTitle}
      updatedAt={lastUpdatedAt}
    >
      <section
        aria-label="Filtros de tareas"
        className="housekeeping-toolbar glass"
        ref={filterPanelRef}
        tabIndex="-1"
      >
        {isAdministrator && (
          <>
            <label htmlFor="housekeeping-type-filter">Tipo</label>
            <select
              id="housekeeping-type-filter"
              onChange={(event) => setTypeFilter(event.target.value)}
              value={typeFilter}
            >
              {TYPE_FILTERS.map((filter) => (
                <option key={filter.value} value={filter.value}>
                  {filter.label}
                </option>
              ))}
            </select>
            <label htmlFor="housekeeping-status-filter">Estado</label>
            <select
              id="housekeeping-status-filter"
              onChange={(event) => {
                setLoading(true)
                setErrorMessage('')
                setStatusFilter(event.target.value)
              }}
              ref={filterRef}
              value={statusFilter}
            >
              {STATUS_FILTERS.map((filter) => (
                <option key={filter.value} value={filter.value}>
                  {filter.label}
                </option>
              ))}
            </select>
          </>
        )}
        {!isAdministrator && (
          <span className="housekeeping-toolbar__label">
            {user.role === 'limpieza' ? 'Tareas de limpieza' : 'Tareas de mantenimiento'}
          </span>
        )}
      </section>

      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}
      {loading && tasks === null && !errorMessage && (
        <p aria-live="polite" className="page-status">
          Cargando tareas...
        </p>
      )}

      {tasks !== null && visibleTasks.length === 0 && !errorMessage && (
        <section aria-live="polite" className="empty-state glass">
          {statusFilter === 'finalizada'
            ? 'No hay tareas finalizadas.'
            : 'No hay tareas pendientes'}
        </section>
      )}

      {visibleTasks.length > 0 && (
        <section
          aria-label="Bandeja de limpieza y mantenimiento"
          className="housekeeping-card glass"
        >
          <div className="housekeeping-table-scroll" tabIndex="0">
            <table className="housekeeping-table">
              <thead>
                <tr>
                  <th scope="col">Cama</th>
                  <th scope="col">Tipo</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Motivo o descripción</th>
                  <th scope="col">Tiempo desde solicitud</th>
                  <th scope="col">Solicitada</th>
                  <th scope="col">Responsable</th>
                  {canOperate && statusFilter === 'abiertas' && (
                    <th scope="col">Acciones</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {visibleTasks.map((task) => {
                  const actor = getTaskActor(task)
                  const hasReason = Object.prototype.hasOwnProperty.call(task, 'reason')
                  const taskTypeStatus = task.task_type === 'limpieza'
                    ? 'en_limpieza'
                    : 'en_mantenimiento'
                  const canActOnTask = canOperate
                    && user.role === task.task_type
                    && statusFilter === 'abiertas'

                  return (
                    <tr key={task.id}>
                      <td>
                        <strong>{task.bed_code}</strong>
                        {task.ward && <span className="housekeeping-table__ward">{task.ward}</span>}
                      </td>
                      <td>
                        <span
                          className="status-pill status-pill--bed"
                          style={{ '--s': getBedStatusColor(taskTypeStatus) }}
                        >
                          {task.task_type_label}
                        </span>
                      </td>
                      <td>
                        <span className={`status-pill ${getTaskStatusClass(task.status)}`}>
                          {task.status_label}
                        </span>
                      </td>
                      <td>
                        {hasReason
                          ? task.task_type === 'limpieza'
                            ? getCleaningReasonLabel(task.reason)
                            : task.reason || 'Sin descripción'
                          : '—'}
                      </td>
                      <td>
                        {formatTaskElapsedTime(
                          task.created_at,
                          task.status === 'finalizada' ? task.finished_at : null,
                          now,
                        )}
                      </td>
                      <td>{formatHousekeepingDateTime(task.created_at)}</td>
                      <td>
                        {actor
                          ? (
                            <>
                              <span className="housekeeping-table__actor-label">
                                {actor.label}
                              </span>
                                {actor.value === undefined || actor.value === null
                                  ? '—'
                                  : actor.value}
                            </>
                          )
                          : '—'}
                      </td>
                      {canOperate && statusFilter === 'abiertas' && (
                        <td>
                          {canActOnTask && task.status === 'pendiente' && (
                            <button
                              className="secondary-button"
                              disabled={submitting}
                              onClick={(event) => openDialog('start', task, event)}
                              type="button"
                            >
                              Iniciar
                            </button>
                          )}
                          {canActOnTask && task.status === 'en_proceso' && (
                            <button
                              className="primary-button"
                              disabled={submitting}
                              onClick={(event) => openDialog('finish', task, event)}
                              type="button"
                            >
                              Finalizar
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {dialog?.type === 'start' && (
        <ConfirmationDialog
          confirmLabel="Iniciar tarea"
          errorMessage={dialogError}
          message={`¿Iniciar ${dialog.task.task_type_label.toLocaleLowerCase('es')} de la cama ${dialog.task.bed_code}?`}
          onCancel={closeDialog}
          onConfirm={() => submitAction()}
          submitting={submitting}
          title="Confirmar inicio de tarea"
        />
      )}
      {dialog?.type === 'finish' && (
        <ClinicalActionDialog
          errorMessage={dialogError}
          fieldErrors={{}}
          onCancel={closeDialog}
          onSubmit={submitAction}
          submitting={submitting}
          task={dialog.task}
          type="task_finish"
        />
      )}
    </DashboardPage>
  )
}

export default HousekeepingTasksPage
