import { useEffect, useMemo, useState } from 'react'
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
  BarraLateralIconos,
  DashboardHeader,
  IndicadorKPI,
  OcupacionKPI,
} from './DashboardChrome.jsx'

const REFRESH_INTERVAL_MS = 15_000
const EMPTY_BEDS = []
const STATUS_LEGEND_ORDER = [
  'ocupada',
  'disponible',
  'en_limpieza',
  'reservada',
  'en_mantenimiento',
]

function CamaCard({ bed, onChooseTransition }) {
  const transitions = Array.isArray(bed.allowed_transitions)
    ? bed.allowed_transitions
    : []

  return (
    <article
      className="bed-card glass"
      style={{ '--s': getBedStatusColor(bed.status) }}
    >
      <h3>{bed.code}</h3>
      <span className="bed-card__status">
        {getBedStatusLabel(bed.status)}
      </span>
      <p className="bed-card__ward">{bed.ward}</p>
      {bed.notes && <p className="bed-card__notes">{bed.notes}</p>}

      {transitions.length > 0 && (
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
        </div>
      )}
    </article>
  )
}

function BedsPage() {
  const [beds, setBeds] = useState(null)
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

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [refreshVersion])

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
    <div className="dashboard-layout">
      <BarraLateralIconos />
      <main className="beds-page">
        <DashboardHeader
          now={now}
          onSearchChange={setSearchTerm}
          searchTerm={searchTerm}
          title="Tablero de camas"
          updatedAt={lastUpdatedAt}
        />

        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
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
      </main>
    </div>
  )
}

export default BedsPage
