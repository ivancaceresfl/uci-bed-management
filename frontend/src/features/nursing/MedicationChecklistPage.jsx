import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
import useSignalRefresh from '../notifications/useSignalRefresh.js'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  getClinicalApiMessage,
} from '../clinical/clinicalApi.js'
import ClinicalActionDialog from '../clinical/ClinicalActionDialog.jsx'
import { getRouteLabel } from '../clinical/clinicalPresentation.js'
import {
  DOSE_STATUS_PRESENTATION,
  formatChecklistDateTime,
  formatChecklistTime,
  getDoseStatusPresentation,
  getMedicationShiftLabel,
} from '../clinical/nursingPresentation.js'
import {
  getMedicationChecklist,
  recordMedicationAdministration,
} from './nursingApi.js'

const REFRESH_INTERVAL_MS = 15_000
const STATUS_FILTERS = [
  { value: 'todas', label: 'Todos los estados' },
  ...DOSE_STATUS_PRESENTATION,
]

function getChecklistError(error) {
  if (error.response?.status === 403) {
    return 'No autorizado'
  }
  return getClinicalApiMessage(error, 'No se pudo cargar el checklist de medicación.')
}

function DoseStatusPill({ status }) {
  const presentation = getDoseStatusPresentation(status)
  return (
    <span className={`dose-status-pill ${presentation.className}`}>
      {presentation.label}
    </span>
  )
}

function DoseTable({
  canRecord,
  doses,
  emptyMessage,
  onAction,
  statusFilter,
}) {
  if (doses.length === 0) {
    return <p className="clinical-empty">{emptyMessage}</p>
  }

  return (
    <div
      aria-label="Tabla de dosis"
      className="clinical-table-scroll"
      role="region"
      tabIndex="0"
    >
      <table className="clinical-table nursing-checklist__table">
        <thead>
          <tr>
            <th scope="col">Hora programada (La Paz)</th>
            <th scope="col">Paciente</th>
            <th scope="col">Cama</th>
            <th scope="col">Fármaco</th>
            <th scope="col">Dosis</th>
            <th scope="col">Vía</th>
            <th scope="col">Estado</th>
            {canRecord && <th scope="col">Acciones</th>}
          </tr>
        </thead>
        <tbody>
          {doses.map((dose) => (
            <tr key={`${dose.medication_order_id}-${dose.scheduled_for}`}>
              <td>{formatChecklistDateTime(dose.scheduled_for)}</td>
              <td>{dose.full_name}</td>
              <td>
                {dose.bed_id !== undefined && dose.bed_id !== null ? (
                  <Link
                    aria-label={`Ver ficha de la cama ${dose.bed_code}`}
                    className="secondary-button button-link"
                    state={{
                      from: {
                        pathname: '/checklist',
                        statusFilter,
                      },
                    }}
                    to={`/beds/${dose.bed_id}/patient`}
                  >
                    {dose.bed_code}
                  </Link>
                ) : dose.bed_code}
              </td>
              <td>{dose.drug}</td>
              <td>{dose.dose}</td>
              <td>{getRouteLabel(dose.route)}</td>
              <td><DoseStatusPill status={dose.status} /></td>
              {canRecord && (
                <td>
                  {['pendiente', 'atrasada'].includes(dose.status) && (
                    <div className="dose-row-actions">
                      <button
                        aria-label={`Administrar dosis de ${dose.full_name}`}
                        className="secondary-button"
                        onClick={(event) => onAction('administer', dose, event)}
                        type="button"
                      >
                        Administrar
                      </button>
                      <button
                        aria-label={`Omitir dosis de ${dose.full_name}`}
                        className="secondary-button"
                        onClick={(event) => onAction('omit', dose, event)}
                        type="button"
                      >
                        Omitir
                      </button>
                    </div>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function getFilteredEmptyMessage({ filter, section, total }) {
  if (filter !== 'todas' && total > 0) {
    const status = getDoseStatusPresentation(filter)
    return `No hay dosis con estado «${status.label}» en ${section}.`
  }
  if (section === 'este turno') {
    return 'No hay dosis programadas en este turno'
  }
  return 'No hay dosis atrasadas de turnos anteriores.'
}

function MedicationChecklistPage() {
  const { user } = useAuth()
  const location = useLocation()
  const canRecord = user.role === 'enfermeria'
  const [checklist, setChecklist] = useState(null)
  const [statusFilter, setStatusFilter] = useState(() => {
    const restoredFilter = location.state?.statusFilter
    return STATUS_FILTERS.some(({ value }) => value === restoredFilter)
      ? restoredFilter
      : 'todas'
  })
  const [loading, setLoading] = useState(true)
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [errorMessage, setErrorMessage] = useState('')
  const [actionError, setActionError] = useState('')
  const [refreshSequence, setRefreshSequence] = useState(0)
  const [dialog, setDialog] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const dialogTrigger = useRef(null)
  const filterRef = useRef(null)
  const actionInProgress = useRef(false)
  const restoreFocusAfterRefresh = useRef(false)
  const dialogOpenRef = useRef(false)

  const restoreDialogFocus = useCallback(() => {
    const target = dialogTrigger.current?.isConnected
      ? dialogTrigger.current
      : filterRef.current
    target?.focus()
    if (target === filterRef.current) {
      dialogTrigger.current = null
    }
  }, [])

  const refreshChecklist = useCallback(async ({ isCurrent = () => true } = {}) => {
    try {
      const response = await getMedicationChecklist()
      if (isCurrent() && !dialogOpenRef.current) {
        setChecklist(response)
        setLastUpdatedAt(Date.now())
        setErrorMessage('')
      }
    } catch (error) {
      if (isCurrent() && !dialogOpenRef.current) {
        setErrorMessage(getChecklistError(error))
      }
    } finally {
      if (isCurrent() && !dialogOpenRef.current) {
        setLoading(false)
        setRefreshSequence((sequence) => sequence + 1)
      }
    }
  }, [])
  const requestRefresh = useSignalRefresh({
    topics: ['clinical'],
    userId: user.id,
    userRole: user.role,
    refresh: refreshChecklist,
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

  useEffect(() => {
    if (!restoreFocusAfterRefresh.current) {
      return
    }

    restoreFocusAfterRefresh.current = false
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(restoreDialogFocus)
    })
  }, [refreshSequence, restoreDialogFocus])

  const currentDoses = Array.isArray(checklist?.current_doses)
    ? checklist.current_doses.filter((dose) => dose.status !== 'vencida')
    : []
  const overdueDoses = Array.isArray(checklist?.overdue_doses)
    ? checklist.overdue_doses.filter((dose) => dose.status !== 'vencida')
    : []
  const allDoses = [...currentDoses, ...overdueDoses]
  const visibleCurrentDoses = statusFilter === 'todas'
    ? currentDoses
    : currentDoses.filter((dose) => dose.status === statusFilter)
  const visibleOverdueDoses = statusFilter === 'todas'
    ? overdueDoses
    : overdueDoses.filter((dose) => dose.status === statusFilter)

  const shift = checklist?.shift
  const shiftSchedule = checklist
    ? `${formatChecklistTime(checklist.shift_start)} a ${formatChecklistTime(checklist.shift_end)}${shift === 'noche' ? ' (día siguiente)' : ''}`
    : ''
  const updatedSubtitle = lastUpdatedAt === null
    ? 'Consulta de dosis por turno'
    : `Consulta de dosis por turno · Actualizado hace ${Math.max(0, Math.floor((now - lastUpdatedAt) / 1000))} s`

  function openDialog(type, dose, event) {
    dialogTrigger.current = event.currentTarget
    dialogOpenRef.current = true
    setDialog({ type, dose })
    setActionError('')
  }

  function closeDialog() {
    if (submitting) {
      return
    }
    dialogOpenRef.current = false
    setDialog(null)
    window.requestAnimationFrame(restoreDialogFocus)
  }

  async function submitAdministration(payload) {
    if (!dialog || actionInProgress.current) {
      return
    }

    actionInProgress.current = true
    setSubmitting(true)
    setActionError('')

    try {
      await recordMedicationAdministration({
        medication_order_id: dialog.dose.medication_order_id,
        scheduled_for: dialog.dose.scheduled_for,
        status: dialog.type === 'administer' ? 'administrada' : 'omitida',
        omit_reason: dialog.type === 'omit' ? payload.omit_reason : '',
      })
    } catch (error) {
      setActionError(
        getClinicalApiMessage(error, 'No se pudo registrar la dosis.'),
      )
    } finally {
      actionInProgress.current = false
      setSubmitting(false)
      dialogOpenRef.current = false
      setDialog(null)
      restoreFocusAfterRefresh.current = true
      void requestRefresh()
    }
  }

  return (
    <DashboardPage
      now={now}
      subtitle={updatedSubtitle}
      title="Checklist"
      updatedAt={lastUpdatedAt}
    >
      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}
      {actionError && (
        <p className="message message-error" role="alert">
          {actionError}
        </p>
      )}
      {loading && checklist === null && !errorMessage && (
        <p aria-live="polite" className="page-status">
          Cargando checklist de medicación...
        </p>
      )}

      {checklist && (
        <section
          aria-labelledby="checklist-shift-title"
          className="checklist-overview glass"
        >
          <div className="checklist-overview__heading">
            <div>
              <p className="checklist-overview__eyebrow">Turno actual</p>
              <h2 id="checklist-shift-title">
                {getMedicationShiftLabel(shift)}
              </h2>
              <p className="checklist-overview__schedule">
                Horario de La Paz: {shiftSchedule}
              </p>
            </div>
            <div aria-label="Conteo de dosis por estado" className="checklist-counts">
              {DOSE_STATUS_PRESENTATION.map((status) => (
                <div className="checklist-count" key={status.value}>
                  <DoseStatusPill status={status.value} />
                  <span>{allDoses.filter((dose) => dose.status === status.value).length}</span>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {checklist && (
        <section aria-label="Filtrar dosis" className="checklist-toolbar glass">
          <label htmlFor="checklist-status-filter">Filtrar por estado</label>
          <select
            id="checklist-status-filter"
            onChange={(event) => setStatusFilter(event.target.value)}
            value={statusFilter}
          >
            {STATUS_FILTERS.map((status) => (
              <option key={status.value} value={status.value}>
                {status.label}
              </option>
            ))}
          </select>
        </section>
      )}

      {checklist && (
        <>
          <section
            aria-labelledby="checklist-current-title"
            className="clinical-section glass"
          >
            <h2 id="checklist-current-title">Dosis del turno</h2>
            <DoseTable
              canRecord={canRecord}
              doses={visibleCurrentDoses}
              emptyMessage={getFilteredEmptyMessage({
                filter: statusFilter,
                section: 'este turno',
                total: currentDoses.length,
              })}
              onAction={openDialog}
              statusFilter={statusFilter}
            />
          </section>

          <section
            aria-labelledby="checklist-overdue-title"
            className="clinical-section glass"
          >
            <h2 id="checklist-overdue-title">
              Atrasadas de turnos anteriores
            </h2>
            <DoseTable
              canRecord={canRecord}
              doses={visibleOverdueDoses}
              emptyMessage={getFilteredEmptyMessage({
                filter: statusFilter,
                section: 'turnos anteriores',
                total: overdueDoses.length,
              })}
              onAction={openDialog}
              statusFilter={statusFilter}
            />
          </section>
        </>
      )}

      {dialog && (
        <ClinicalActionDialog
          dose={dialog.dose}
          errorMessage=""
          fieldErrors={{}}
          onCancel={closeDialog}
          onSubmit={submitAdministration}
          submitting={submitting}
          type={dialog.type}
        />
      )}
    </DashboardPage>
  )
}

export default MedicationChecklistPage
