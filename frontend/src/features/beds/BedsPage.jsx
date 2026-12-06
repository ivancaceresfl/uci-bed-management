import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
import BedStatusDialog from './BedStatusDialog.jsx'
import {
  changeBedStatus,
  getActiveBeds,
  getBedApiMessage,
} from './bedsApi.js'
import {
  BED_STATUS_COLORS,
  BED_STATUS_LABELS,
  getBedStatusColor,
  getBedStatusLabel,
} from './bedPresentation.js'
import {
  DashboardPage,
  IndicadorKPI,
  OcupacionKPI,
} from './DashboardChrome.jsx'
import {
  getWaitlistApiMessage,
  getWaitlistEntries,
  WAITLIST_READ_ROLES,
  WAITLIST_REFRESH_INTERVAL_MS,
  WAITLIST_UPDATED_EVENT,
} from '../waitlist/waitlistApi.js'
import { getSeverityLabel } from '../waitlist/waitlistPresentation.js'

const REFRESH_INTERVAL_MS = 15_000
const EMPTY_BEDS = []
const EMPTY_WAITLIST_ROLES = new Set(WAITLIST_READ_ROLES)
const CLINICAL_READ_ROLES = new Set([
  'administrador',
  'medico',
  'enfermeria',
])
const STATUS_LEGEND_ORDER = [
  'ocupada',
  'disponible',
  'en_limpieza',
  'reservada',
  'en_mantenimiento',
]

function CamaCard({ bed, onChooseTransition, canReadClinical }) {
  const transitions = Array.isArray(bed.allowed_transitions)
    ? bed.allowed_transitions
    : []
  const occupantSeverity = bed.status === 'ocupada'
    && typeof bed.occupant_severity === 'string'
    ? getSeverityLabel(bed.occupant_severity)
    : null

  return (
    <article
      className="bed-card glass"
      style={{ '--s': getBedStatusColor(bed.status) }}
    >
      <h3>{bed.code}</h3>
      <span className="bed-card__status">
        {occupantSeverity
          ? `${getBedStatusLabel(bed.status)} · ${occupantSeverity}`
          : getBedStatusLabel(bed.status)}
      </span>
      <p className="bed-card__ward">{bed.ward}</p>
      {bed.notes && <p className="bed-card__notes">{bed.notes}</p>}

      {(transitions.length > 0 || (canReadClinical && bed.status === 'ocupada')) && (
        <div
          aria-label={`Acciones para ${bed.code}`}
          className="bed-card__actions"
        >
          {transitions.map((toStatus) => (
            <button
              className="secondary-button"
              key={toStatus}
              onClick={() => onChooseTransition(bed, toStatus)}
              type="button"
            >
              Cambiar a {getBedStatusLabel(toStatus)}
            </button>
          ))}
          {canReadClinical && bed.status === 'ocupada' && (
            <Link
              className="secondary-button button-link"
              to={`/beds/${bed.id}/patient`}
            >
              Ver ficha
            </Link>
          )}
        </div>
      )}
    </article>
  )
}

function BedsPage() {
  const { user } = useAuth()
  const location = useLocation()
  const [notice] = useState(() => (
    typeof location.state?.notice === 'string' ? location.state.notice : ''
  ))
  const [beds, setBeds] = useState(null)
  const [waitingCount, setWaitingCount] = useState(null)
  const [waitlistError, setWaitlistError] = useState('')
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [searchTerm, setSearchTerm] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [selectedTransition, setSelectedTransition] = useState(null)
  const [statusError, setStatusError] = useState('')
  const [submittingStatus, setSubmittingStatus] = useState(false)
  const [refreshVersion, setRefreshVersion] = useState(0)

  useEffect(() => {
    let active = true
    let requestId = 0

    function refreshBeds() {
      const currentRequestId = ++requestId
      getActiveBeds()
        .then((loadedBeds) => {
          if (active && currentRequestId === requestId) {
            setBeds(loadedBeds)
            setLastUpdatedAt(Date.now())
            setErrorMessage('')
          }
        })
        .catch((error) => {
          if (active && currentRequestId === requestId) {
            setErrorMessage(
              getBedApiMessage(error, 'No se pudo cargar el tablero de camas.'),
            )
          }
        })
    }

    refreshBeds()
    const intervalId = window.setInterval(
      refreshBeds,
      REFRESH_INTERVAL_MS,
    )
    window.addEventListener(WAITLIST_UPDATED_EVENT, refreshBeds)

    return () => {
      active = false
      window.clearInterval(intervalId)
      window.removeEventListener(WAITLIST_UPDATED_EVENT, refreshBeds)
    }
  }, [refreshVersion])

  useEffect(() => {
    if (!EMPTY_WAITLIST_ROLES.has(user.role)) {
      return undefined
    }

    let active = true
    let requestId = 0

    async function refreshWaitingCount() {
      const currentRequestId = ++requestId
      try {
        const entries = await getWaitlistEntries('en_espera')
        if (active && currentRequestId === requestId) {
          setWaitingCount(entries.length)
          setWaitlistError('')
        }
      } catch (error) {
        if (active && currentRequestId === requestId) {
          setWaitlistError(
            getWaitlistApiMessage(
              error,
              'No se pudo cargar el indicador de lista de espera.',
            ),
          )
        }
      }
    }

    refreshWaitingCount()
    const intervalId = window.setInterval(
      refreshWaitingCount,
      WAITLIST_REFRESH_INTERVAL_MS,
    )
    window.addEventListener(WAITLIST_UPDATED_EVENT, refreshWaitingCount)

    return () => {
      active = false
      window.clearInterval(intervalId)
      window.removeEventListener(WAITLIST_UPDATED_EVENT, refreshWaitingCount)
    }
  }, [user.role])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  const activeBeds = beds ?? EMPTY_BEDS
  const searchQuery = searchTerm.trim().toLocaleLowerCase('es')
  const filteredBeds = useMemo(
    () => activeBeds.filter((bed) =>
      bed.code.toLocaleLowerCase('es').includes(searchQuery),
    ),
    [activeBeds, searchQuery],
  )
  const bedsByWard = useMemo(
    () => filteredBeds.reduce((groups, bed) => {
      const ward = bed.ward || 'Sin sala'
      groups[ward] = [...(groups[ward] || []), bed]
      return groups
    }, {}),
    [filteredBeds],
  )

  const occupiedCount = activeBeds.filter(
    (bed) => bed.status === 'ocupada',
  ).length
  const availableCount = activeBeds.filter(
    (bed) => bed.status === 'disponible',
  ).length
  const cleaningCount = activeBeds.filter(
    (bed) => bed.status === 'en_limpieza',
  ).length

  function handleChooseTransition(bed, toStatus) {
    setStatusError('')
    setSelectedTransition({
      bed: { ...bed, statusLabel: getBedStatusLabel(bed.status) },
      toStatus,
    })
  }

  async function handleConfirmStatus(comment) {
    if (!selectedTransition) {
      return
    }

    setSubmittingStatus(true)
    setStatusError('')
    try {
      await changeBedStatus(
        selectedTransition.bed.id,
        selectedTransition.toStatus,
        comment,
      )
      setSelectedTransition(null)
    } catch (error) {
      setStatusError(
        getBedApiMessage(error, 'No se pudo cambiar el estado de la cama.'),
      )
    } finally {
      setRefreshVersion((version) => version + 1)
      setSubmittingStatus(false)
    }
  }

  return (
    <DashboardPage
      now={now}
      onSearchChange={setSearchTerm}
      searchTerm={searchTerm}
      showManageBeds={user.role === 'administrador'}
      showBedTools
      title="Tablero de camas"
      updatedAt={lastUpdatedAt}
    >
      {notice && (
        <p className="message message-success" role="status">
          {notice}
        </p>
      )}
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}
        {EMPTY_WAITLIST_ROLES.has(user.role) && waitlistError && (
          <p className="message message-error" role="alert">
            {waitlistError}
          </p>
        )}

        <section aria-label="Indicadores de camas" className="kpi-grid">
          <OcupacionKPI
            color={BED_STATUS_COLORS.ocupada}
            occupied={occupiedCount}
            total={activeBeds.length}
          />
          <IndicadorKPI label="Libres" value={availableCount} />
          <IndicadorKPI label="En limpieza" value={cleaningCount} />
          {EMPTY_WAITLIST_ROLES.has(user.role) && (
            <IndicadorKPI
              label="En espera"
              value={waitingCount === null ? '—' : waitingCount}
            />
          )}
        </section>

        <section className="bed-legend glass" aria-label="Leyenda de estados">
          <ul>
            {STATUS_LEGEND_ORDER.map((status) => (
              <li key={status}>
                <span
                  aria-hidden="true"
                  className="bed-legend__swatch"
                  style={{ '--s': getBedStatusColor(status) }}
                />
                {BED_STATUS_LABELS[status]}
              </li>
            ))}
          </ul>
        </section>

        {beds === null ? (
          errorMessage ? null : (
            <p className="page-status" aria-live="polite">
              Cargando camas...
            </p>
          )
        ) : activeBeds.length === 0 ? (
          <section className="empty-state glass">
            No hay camas activas para mostrar.
          </section>
        ) : filteredBeds.length === 0 ? (
          <section className="empty-state glass" aria-live="polite">
            No se encontraron camas cuyo código coincida con “{searchTerm}”.
          </section>
        ) : (
          <div className="bed-board">
            {Object.entries(bedsByWard).map(([ward, wardBeds]) => (
              <section className="bed-group" key={ward}>
                <h2>{ward}</h2>
                <div className="bed-group__grid">
                  {wardBeds.map((bed) => (
                    <CamaCard
                      bed={bed}
                      canReadClinical={CLINICAL_READ_ROLES.has(user.role)}
                      key={bed.id}
                      onChooseTransition={handleChooseTransition}
                    />
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}

        {selectedTransition && (
          <BedStatusDialog
            bed={selectedTransition.bed}
            errorMessage={statusError}
            onCancel={() => {
              if (!submittingStatus) {
                setSelectedTransition(null)
              }
            }}
            onConfirm={handleConfirmStatus}
            statusLabel={getBedStatusLabel(selectedTransition.toStatus)}
            submitting={submittingStatus}
          />
        )}
    </DashboardPage>
  )
}

export default BedsPage
