import { useEffect, useState } from 'react'
import {
  getClinicalApiMessage,
  getNursingBed,
} from './clinicalApi.js'
import {
  formatChecklistDateTime,
  formatVitalDate,
  getAdministrationStatusLabel,
  VITAL_SIGN_FIELDS,
} from './nursingPresentation.js'

const REFRESH_INTERVAL_MS = 15_000

function getNursingLoadError(error) {
  if (error.response?.status === 404) {
    return 'La cama no tiene un paciente internado activo'
  }
  if (error.response?.status === 403) {
    return 'No autorizado'
  }
  return getClinicalApiMessage(error, 'No se pudieron cargar los signos vitales.')
}

function getRecorderLabel(record) {
  if (record.recorded_by_username !== undefined
    && record.recorded_by_username !== null) {
    return String(record.recorded_by_username)
  }
  if (record.recorded_by !== undefined && record.recorded_by !== null) {
    return `Usuario #${record.recorded_by}`
  }
  return null
}

function VitalValues({ record, className = '' }) {
  const fields = VITAL_SIGN_FIELDS.filter((field) => (
    Object.prototype.hasOwnProperty.call(record, field.name)
  ))

  return (
    <dl className={`nursing-vital-values ${className}`.trim()}>
      {fields.map((field) => (
        <div className="nursing-vital-value" key={field.name}>
          <dt>{field.label}</dt>
          <dd>
            {record[field.name] === null || record[field.name] === undefined
              ? '—'
              : String(record[field.name])}
            {' '}
            <span>{field.unit}</span>
          </dd>
        </div>
      ))}
    </dl>
  )
}

function getAdministrationRecorder(record) {
  if (record.recorded_by_username !== undefined
    && record.recorded_by_username !== null) {
    return String(record.recorded_by_username)
  }
  if (record.recorded_by !== undefined && record.recorded_by !== null) {
    return `Usuario #${record.recorded_by}`
  }
  return '—'
}

function MedicationAdministrationHistory({ data, errorMessage, loading }) {
  const administrations = Array.isArray(data?.medication_administrations)
    ? data.medication_administrations
    : []

  return (
    <section
      aria-labelledby="nursing-administrations-title"
      className="clinical-section glass"
    >
      <h2 id="nursing-administrations-title">Administración de medicamentos</h2>
      {loading && !data && (
        <p aria-live="polite" className="page-status">
          Cargando administraciones...
        </p>
      )}
      {errorMessage && (
        <p className="message message-error" role="alert">
          {errorMessage}
        </p>
      )}
      {data && (administrations.length === 0 ? (
        <p className="clinical-empty">Sin administraciones registradas</p>
      ) : (
        <div
          aria-label="Historial de administraciones de medicamentos"
          className="clinical-table-scroll"
          role="region"
          tabIndex="0"
        >
          <table className="clinical-table nursing-administration-table">
            <thead>
              <tr>
                <th scope="col">Indicación</th>
                <th scope="col">Hora programada (La Paz)</th>
                <th scope="col">Registrado a las (La Paz)</th>
                <th scope="col">Estado</th>
                <th scope="col">Motivo de omisión</th>
                <th scope="col">Registrado por</th>
              </tr>
            </thead>
            <tbody>
              {administrations.map((administration) => (
                <tr key={administration.id}>
                  <td>
                    {[administration.drug, administration.dose]
                      .filter((value) => value !== undefined
                        && value !== null
                        && value !== '')
                      .join(' · ') || '—'}
                  </td>
                  <td>{formatChecklistDateTime(administration.scheduled_for)}</td>
                  <td>{formatChecklistDateTime(administration.recorded_at)}</td>
                  <td>
                    <span className={`status-pill ${
                      administration.status === 'omitida'
                        ? 'status-pill--inactive'
                        : 'status-pill--active'
                    }`}
                    >
                      {getAdministrationStatusLabel(administration.status)}
                    </span>
                  </td>
                  <td>
                    {administration.status === 'omitida'
                      ? administration.omit_reason ?? '—'
                      : '—'}
                  </td>
                  <td>{getAdministrationRecorder(administration)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </section>
  )
}

function NursingVitalSignsSection({
  bedId,
  canRecord,
  entryId,
  onRecord,
  refreshVersion,
}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let active = true
    let requestInProgress = false

    async function loadVitalSigns() {
      if (requestInProgress) {
        return
      }

      requestInProgress = true
      try {
        const response = await getNursingBed(bedId)
        if (active) {
          setData(response)
          setErrorMessage('')
        }
      } catch (error) {
        if (active) {
          setErrorMessage(getNursingLoadError(error))
        }
      } finally {
        requestInProgress = false
        if (active) {
          setLoading(false)
        }
      }
    }

    loadVitalSigns()
    const intervalId = window.setInterval(
      loadVitalSigns,
      REFRESH_INTERVAL_MS,
    )

    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [bedId, refreshVersion])

  const latest = data?.latest_vital_signs
  const history = Array.isArray(data?.vital_signs) ? data.vital_signs : []
  const latestRecorder = latest ? getRecorderLabel(latest) : null

  return (
    <>
      <section
        aria-labelledby="nursing-vitals-title"
        className="clinical-section glass"
      >
        <div className="clinical-section__heading">
          <h2 id="nursing-vitals-title">Signos vitales</h2>
          {canRecord && (
            <button
              className="primary-button"
              disabled={entryId === undefined || entryId === null}
              onClick={onRecord}
              type="button"
            >
              Registrar signos vitales
            </button>
          )}
        </div>

        {loading && !data && (
          <p aria-live="polite" className="page-status">
            Cargando signos vitales...
          </p>
        )}
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}

        {data && (
          <>
            <section
              aria-labelledby="nursing-vitals-latest-title"
              className="nursing-vitals-block"
            >
              <h3 className="nursing-vitals__subheading" id="nursing-vitals-latest-title">
                Último registro
              </h3>
              {latest ? (
                <>
                  <VitalValues record={latest} />
                  <div className="nursing-vitals__metadata">
                    {latest.recorded_at !== undefined && (
                      <p>
                        Fecha y hora: {formatVitalDate(latest.recorded_at)}
                      </p>
                    )}
                    {latestRecorder !== null && <p>Registrado por: {latestRecorder}</p>}
                  </div>
                </>
              ) : (
                <p className="clinical-empty">Sin registros</p>
              )}
            </section>

            <section
              aria-labelledby="nursing-vitals-history-title"
              className="nursing-vitals-block"
            >
              <h3 className="nursing-vitals__subheading" id="nursing-vitals-history-title">
                Historial
              </h3>
              {history.length === 0 ? (
                <p className="clinical-empty">Sin registros</p>
              ) : (
                <div
                  aria-label="Historial de signos vitales"
                  className="clinical-table-scroll"
                  role="region"
                  tabIndex="0"
                >
                  <table className="clinical-table nursing-vitals__table">
                    <thead>
                      <tr>
                        <th scope="col">Fecha y hora</th>
                        <th scope="col">Registrado por</th>
                        {VITAL_SIGN_FIELDS.map((field) => (
                          <th key={field.name} scope="col">
                            {field.label} ({field.unit})
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((record) => (
                        <tr key={record.id}>
                          <td>{formatVitalDate(record.recorded_at)}</td>
                          <td>{getRecorderLabel(record) ?? '—'}</td>
                          {VITAL_SIGN_FIELDS.map((field) => (
                            <td key={field.name}>
                              {Object.prototype.hasOwnProperty.call(record, field.name)
                                ? String(record[field.name] ?? '—')
                                : '—'}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </section>
      <MedicationAdministrationHistory
        data={data}
        errorMessage={errorMessage}
        loading={loading}
      />
    </>
  )
}

export default NursingVitalSignsSection
