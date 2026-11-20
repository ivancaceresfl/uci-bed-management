import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  getBedApiMessage,
  getBedHistory,
} from './bedsApi.js'
import { getBedStatusLabel } from './bedPresentation.js'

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
    <main className="home-page">
      <header className="home-header">
        <div>
          <p className="eyebrow">Gestión operativa UCI</p>
          <h1>Historial de cama</h1>
        </div>
        <Link className="secondary-button button-link" to="/beds/manage">
          Administración de camas
        </Link>
      </header>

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
        <section className="user-card">
          <p>Esta cama todavía no tiene registros de historial.</p>
        </section>
      ) : (
        <div className="users-table-wrapper">
          <table className="users-table">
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
                      ? getBedStatusLabel(entry.previous_status)
                      : 'Registro inicial'}
                  </td>
                  <td>{getBedStatusLabel(entry.new_status)}</td>
                  <td>{entry.changed_by_username || entry.changed_by || '—'}</td>
                  <td>{formatDateTime(entry.created_at)}</td>
                  <td>{entry.comment || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  )
}

export default BedHistoryPage
