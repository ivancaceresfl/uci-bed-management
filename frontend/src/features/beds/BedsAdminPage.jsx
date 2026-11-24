import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  getBedApiMessage,
  getManagedBeds,
  setBedActive,
} from './bedsApi.js'
import {
  getBedStatusColor,
  getBedStatusLabel,
} from './bedPresentation.js'
import { ConfirmationDialog, DashboardPage } from './DashboardChrome.jsx'

const FILTER_OPTIONS = [
  { value: 'all', label: 'Todas las camas' },
  { value: 'true', label: 'Solo activas' },
  { value: 'false', label: 'Solo inactivas' },
]

function BedsAdminPage() {
  const [beds, setBeds] = useState(null)
  const [filter, setFilter] = useState('all')
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [pendingBedId, setPendingBedId] = useState(null)
  const [confirmationTarget, setConfirmationTarget] = useState(null)

  useEffect(() => {
    let active = true

    getManagedBeds(filter)
      .then((loadedBeds) => {
        if (active) {
          setBeds(loadedBeds)
          setLoadError('')
        }
      })
      .catch((error) => {
        if (active) {
          setLoadError(
            getBedApiMessage(error, 'No se pudo cargar la lista de camas.'),
          )
        }
      })

    return () => {
      active = false
    }
  }, [filter, refreshVersion])

  function handleToggleActive(bed) {
    setConfirmationTarget(bed)
  }

  async function confirmToggleActive() {
    if (!confirmationTarget) {
      return
    }
    const bed = confirmationTarget
    const nextActive = !bed.is_active
    const actionLabel = nextActive ? 'activar' : 'desactivar'
    setPendingBedId(bed.id)
    setActionError('')
    try {
      await setBedActive(bed.id, nextActive)
    } catch (error) {
      setActionError(
        getBedApiMessage(error, `No se pudo ${actionLabel} la cama.`),
      )
    } finally {
      setPendingBedId(null)
      setConfirmationTarget(null)
      setRefreshVersion((version) => version + 1)
    }
  }

  return (
    <DashboardPage
      actions={
        <>
          <Link className="secondary-button button-link" to="/beds">
            Tablero
          </Link>
          <Link className="primary-button button-link" to="/beds/new">
            Registrar cama
          </Link>
        </>
      }
      subtitle="Administración de camas y disponibilidad"
      title="Administrar camas"
    >

      {loadError && (
        <p className="message message-error" role="alert">{loadError}</p>
      )}
      {actionError && (
        <p className="message message-error" role="alert">{actionError}</p>
      )}

      <section className="bed-admin-toolbar glass" aria-label="Filtros de camas">
        <label htmlFor="bed-active-filter">Mostrar</label>
        <select
          id="bed-active-filter"
          onChange={(event) => setFilter(event.target.value)}
          value={filter}
        >
          {FILTER_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </section>

      {beds === null ? (
        loadError ? null : (
          <p className="page-status" aria-live="polite">
            Cargando camas...
          </p>
        )
      ) : beds.length === 0 ? (
        <section className="home-card glass">
          <p>No hay camas para el filtro seleccionado.</p>
        </section>
      ) : (
        <div className="users-table-wrapper glass">
          <table className="users-table bed-admin-table">
            <thead>
              <tr>
                <th scope="col">Código</th>
                <th scope="col">Sala</th>
                <th scope="col">Estado</th>
                <th scope="col">Activación</th>
                <th scope="col">Notas</th>
                <th scope="col">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {beds.map((bed) => (
                <tr key={bed.id}>
                  <td>{bed.code}</td>
                  <td>{bed.ward}</td>
                  <td>
                    <span
                      className="status-pill status-pill--bed"
                      style={{ '--s': getBedStatusColor(bed.status) }}
                    >
                      {getBedStatusLabel(bed.status)}
                    </span>
                  </td>
                  <td>
                    <span className={`status-pill status-pill--${bed.is_active ? 'active' : 'inactive'}`}>
                      {bed.is_active ? 'Activa' : 'Inactiva'}
                    </span>
                  </td>
                  <td>{bed.notes || '—'}</td>
                  <td>
                    <div className="user-actions bed-admin-actions">
                      <Link
                        className="row-action"
                        to={`/beds/${bed.id}/edit`}
                      >
                        Editar
                      </Link>
                      <Link
                        className="row-action"
                        to={`/beds/${bed.id}/history`}
                      >
                        Historial
                      </Link>
                      <button
                        className={`row-action${bed.is_active ? ' row-action--danger' : ''}`}
                        disabled={pendingBedId === bed.id}
                        onClick={() => handleToggleActive(bed)}
                        type="button"
                      >
                        {pendingBedId === bed.id
                          ? (nextActiveLabel(bed) + '...')
                          : nextActiveLabel(bed)}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {confirmationTarget && (
        <ConfirmationDialog
          confirmLabel={confirmationTarget.is_active ? 'Desactivar' : 'Activar'}
          destructive={confirmationTarget.is_active}
          message={`¿Deseas ${confirmationTarget.is_active ? 'desactivar' : 'activar'} la cama ${confirmationTarget.code}?`}
          onCancel={() => setConfirmationTarget(null)}
          onConfirm={confirmToggleActive}
          submitting={pendingBedId === confirmationTarget.id}
          title="Confirmar cambio de activación"
        />
      )}
    </DashboardPage>
  )
}

function nextActiveLabel(bed) {
  return bed.is_active ? 'Desactivar' : 'Activar'
}

export default BedsAdminPage
