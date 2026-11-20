import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import BedStatusDialog from './BedStatusDialog.jsx'
import {
  changeBedStatus,
  getActiveBeds,
  getBedApiMessage,
} from './bedsApi.js'

const REFRESH_INTERVAL_MS = 15_000

const BED_STATUS_LABELS = {
  disponible: 'Disponible',
  ocupada: 'Ocupada',
  en_limpieza: 'En limpieza',
  en_mantenimiento: 'En mantenimiento',
  reservada: 'Reservada',
}

const BED_STATUS_CLASSES = {
  disponible: 'bed-status--available',
  ocupada: 'bed-status--occupied',
  en_limpieza: 'bed-status--cleaning',
  en_mantenimiento: 'bed-status--maintenance',
  reservada: 'bed-status--reserved',
}

function getStatusLabel(status) {
  return BED_STATUS_LABELS[status] || status.replaceAll('_', ' ')
}

function BedCard({ bed, onChooseTransition }) {
  const transitions = Array.isArray(bed.allowed_transitions)
    ? bed.allowed_transitions
    : []
  const statusClass = BED_STATUS_CLASSES[bed.status] || 'bed-status--unknown'

  return (
    <article className={`bed-card ${statusClass}`}>
      <div className="bed-card__heading">
        <h3>{bed.code}</h3>
        <span className={`bed-card__status ${statusClass}`}>
          {getStatusLabel(bed.status)}
        </span>
      </div>
      <p className="bed-card__ward">{bed.ward}</p>
      {bed.notes && <p className="bed-card__notes">{bed.notes}</p>}

      {transitions.length > 0 && (
        <div className="bed-card__actions" aria-label={`Acciones para ${bed.code}`}>
          {transitions.map((toStatus) => (
            <button
              className="secondary-button"
              key={toStatus}
              onClick={() => onChooseTransition(bed, toStatus)}
              type="button"
            >
              Cambiar a {getStatusLabel(toStatus)}
            </button>
          ))}
        </div>
      )}
    </article>
  )
}

function BedsPage() {
  const [beds, setBeds] = useState(null)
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

  const bedsByWard = useMemo(
    () => (beds || []).reduce((groups, bed) => {
        const ward = bed.ward || 'Sin sala'
        groups[ward] = [...(groups[ward] || []), bed]
        return groups
      }, {}),
    [beds],
  )

  function handleChooseTransition(bed, toStatus) {
    setStatusError('')
    setSelectedTransition({
      bed: { ...bed, statusLabel: getStatusLabel(bed.status) },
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
    <main className="beds-page">
      <header className="home-header">
        <div>
          <p className="eyebrow">Gestión operativa UCI</p>
          <h1>Tablero de camas</h1>
        </div>
        <Link className="secondary-button button-link" to="/">
          Inicio
        </Link>
      </header>

      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}

      <section className="bed-legend" aria-label="Leyenda de estados">
        <h2>Leyenda</h2>
        <ul>
          {Object.entries(BED_STATUS_LABELS).map(([status, label]) => (
            <li key={status}>
              <span
                aria-hidden="true"
                className={`bed-legend__swatch ${BED_STATUS_CLASSES[status]}`}
              />
              {label}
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
      ) : Object.keys(bedsByWard).length === 0 ? (
        <section className="user-card">
          <p>No hay camas activas para mostrar.</p>
        </section>
      ) : (
        <div className="bed-board">
          {Object.entries(bedsByWard).map(([ward, wardBeds]) => (
            <section className="bed-group" key={ward}>
              <h2>{ward}</h2>
              <div className="bed-group__grid">
                {wardBeds.map((bed) => (
                  <BedCard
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
          statusLabel={getStatusLabel(selectedTransition.toStatus)}
          submitting={submittingStatus}
        />
      )}
    </main>
  )
}

export default BedsPage
