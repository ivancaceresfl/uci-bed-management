import { useEffect, useState } from 'react'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  getClinicalApiMessage,
} from '../clinical/clinicalApi.js'
import { getRouteLabel } from '../clinical/clinicalPresentation.js'
import {
  DOSE_STATUS_PRESENTATION,
  formatChecklistDateTime,
  formatChecklistTime,
  getDoseStatusPresentation,
  getMedicationShiftLabel,
} from '../clinical/nursingPresentation.js'
import { getMedicationChecklist } from './nursingApi.js'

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

function DoseTable({ doses, emptyMessage }) {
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
          </tr>
        </thead>
        <tbody>
          {doses.map((dose) => (
            <tr key={`${dose.medication_order_id}-${dose.scheduled_for}`}>
              <td>{formatChecklistDateTime(dose.scheduled_for)}</td>
              <td>{dose.full_name}</td>
              <td>{dose.bed_code}</td>
              <td>{dose.drug}</td>
              <td>{dose.dose}</td>
              <td>{getRouteLabel(dose.route)}</td>
              <td><DoseStatusPill status={dose.status} /></td>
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
  const [checklist, setChecklist] = useState(null)
  const [statusFilter, setStatusFilter] = useState('todas')
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let active = true
    let requestInProgress = false

    async function refreshChecklist() {
      if (requestInProgress) {
        return
      }

      requestInProgress = true
      try {
        const response = await getMedicationChecklist()
        if (active) {
          setChecklist(response)
          setErrorMessage('')
        }
      } catch (error) {
        if (active) {
          setErrorMessage(getChecklistError(error))
        }
      } finally {
        requestInProgress = false
        if (active) {
          setLoading(false)
        }
      }
    }

    refreshChecklist()
    const intervalId = window.setInterval(
      refreshChecklist,
      REFRESH_INTERVAL_MS,
    )

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [])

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

  return (
    <DashboardPage
      subtitle="Consulta de dosis por turno"
      title="Checklist"
    >
      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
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
              doses={visibleCurrentDoses}
              emptyMessage={getFilteredEmptyMessage({
                filter: statusFilter,
                section: 'este turno',
                total: currentDoses.length,
              })}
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
              doses={visibleOverdueDoses}
              emptyMessage={getFilteredEmptyMessage({
                filter: statusFilter,
                section: 'turnos anteriores',
                total: overdueDoses.length,
              })}
            />
          </section>
        </>
      )}
    </DashboardPage>
  )
}

export default MedicationChecklistPage
