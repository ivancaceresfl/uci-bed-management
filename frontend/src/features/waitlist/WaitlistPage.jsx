import { useEffect, useState } from 'react'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  getWaitlistApiMessage,
  getWaitlistEntries,
  WAITLIST_REFRESH_INTERVAL_MS,
} from './waitlistApi.js'
import {
  getSeverityClass,
  getSeverityLabel,
  getWaitTimeLabel,
} from './waitlistPresentation.js'

const WAITLIST_STATUSES = [
  { value: 'en_espera', label: 'En espera' },
  { value: 'asignado', label: 'Asignados' },
  { value: 'cancelado', label: 'Cancelados' },
]

function WaitlistEntryCard({ entry, now }) {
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
    </article>
  )
}

function WaitlistPage() {
  const [statusFilter, setStatusFilter] = useState('en_espera')
  const [entries, setEntries] = useState(null)
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let active = true
    let requestId = 0

    async function refreshEntries() {
      const currentRequestId = ++requestId
      try {
        const loadedEntries = await getWaitlistEntries(statusFilter)
        if (active && currentRequestId === requestId) {
          setEntries(loadedEntries)
          setLastUpdatedAt(Date.now())
          setErrorMessage('')
        }
      } catch (error) {
        if (active && currentRequestId === requestId) {
          setErrorMessage(
            getWaitlistApiMessage(
              error,
              'No se pudo cargar la lista de espera.',
            ),
          )
        }
      }
    }

    refreshEntries()
    const intervalId = window.setInterval(
      refreshEntries,
      WAITLIST_REFRESH_INTERVAL_MS,
    )

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [statusFilter])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  const loading = entries === null && !errorMessage

  return (
    <DashboardPage
      now={now}
      subtitle="Cola priorizada por el servidor"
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
      ) : entries ? (
        <section aria-label="Entradas de lista de espera" className="waitlist-list">
          {entries.map((entry, index) => (
            <WaitlistEntryCard
              entry={entry}
              key={entry.id ?? `${entry.document_number ?? 'entrada'}-${index}`}
              now={now}
            />
          ))}
        </section>
      ) : null}
    </DashboardPage>
  )
}

export default WaitlistPage
