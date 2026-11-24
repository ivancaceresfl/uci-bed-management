import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  getBedApiMessage,
  getBedHistory,
} from './bedsApi.js'
import {
  getBedStatusColor,
  getBedStatusLabel,
} from './bedPresentation.js'
import { DashboardPage } from './DashboardChrome.jsx'

function formatDateTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value || '—'
  }
  return new Intl.DateTimeFormat('es-BO', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(date)
}

function BedHistoryPage() {
  const { id } = useParams()
  const [history, setHistory] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let active = true
    getBedHistory(id)
      .then((logs) => {
        if (active) {
          setHistory(logs)
        }
      })
      .catch((error) => {
        if (active) {
          setErrorMessage(
            getBedApiMessage(error, 'No se pudo cargar el historial.'),
          )
        }
      })

    return () => {
      active = false
    }
  }, [id])

  return (
    <DashboardPage
      actions={
        <Link className="secondary-button button-link" to="/beds/manage">
          Administración de camas
        </Link>
      }
      subtitle="Trazabilidad de cambios de estado"
      title="Historial de cama"
    >

      {errorMessage && (
        <p className="message message-error" role="alert">{errorMessage}</p>
      )}

      {history === null ? (
        errorMessage ? null : (
          <p className="page-status" aria-live="polite">
            Cargando historial...
          </p>
        )
      ) : history.length === 0 ? (
        <section className="home-card glass">
          <p>Esta cama todavía no tiene registros de historial.</p>
        </section>
      ) : (
        <div className="users-table-wrapper glass">
          <table className="users-table history-table">
            <thead>
              <tr>
                <th scope="col">Estado anterior</th>
                <th scope="col">Estado nuevo</th>
                <th scope="col">Usuario responsable</th>
                <th scope="col">Fecha y hora</th>
                <th scope="col">Comentario</th>
              </tr>
            </thead>
            <tbody>
              {history.map((entry) => (
                <tr key={entry.id}>
                  <td>
                    {entry.previous_status
                      ? (
                        <span
                          className="status-pill status-pill--bed"
                          style={{ '--s': getBedStatusColor(entry.previous_status) }}
                        >
                          {getBedStatusLabel(entry.previous_status)}
                        </span>
                      )
                      : 'Registro inicial'}
                  </td>
                  <td>
                    <span
                      className="status-pill status-pill--bed"
                      style={{ '--s': getBedStatusColor(entry.new_status) }}
                    >
                      {getBedStatusLabel(entry.new_status)}
                    </span>
                  </td>
                  <td>{entry.changed_by_username || entry.changed_by || '—'}</td>
                  <td>{formatDateTime(entry.created_at)}</td>
                  <td>{entry.comment || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DashboardPage>
  )
}

export default BedHistoryPage
