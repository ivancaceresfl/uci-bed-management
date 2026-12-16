import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useAuth } from '../../auth/useAuth.js'
import useSignalRefresh from '../notifications/useSignalRefresh.js'
import { getBed } from '../beds/bedsApi.js'
import { DashboardPage } from '../beds/DashboardChrome.jsx'
import {
  dischargeWaitlistEntry,
  getWaitlistApiMessage,
} from '../waitlist/waitlistApi.js'
import {
  cancelLabRequest,
  createVitalSigns,
  createLabRequest,
  createMedicationOrder,
  getClinicalApiMessage,
  getClinicalBed,
  getClinicalValidationErrors,
  markLabResultSeen,
  suspendMedicationOrder,
} from './clinicalApi.js'
import ClinicalActionDialog from './ClinicalActionDialog.jsx'
import NursingVitalSignsSection from './NursingVitalSignsSection.jsx'
import {
  formatClinicalDate,
  getExamLabel,
  getLabStatusLabel,
  getOrderStatusLabel,
  getPriorityLabel,
  getRouteLabel,
} from './clinicalPresentation.js'

const CLINICAL_MANAGE_ROLES = new Set(['administrador', 'medico'])
const DISCHARGE_ROLES = new Set(['administrador', 'medico', 'enfermeria'])
const NURSING_RECORD_ROLES = new Set(['enfermeria'])
const LAB_REFRESH_ROLES = new Set(['administrador', 'medico', 'laboratorio'])
const REFRESH_INTERVAL_MS = 15_000
const PATIENT_FIELDS = [
  ['full_name', 'Nombre'],
  ['document_number', 'Documento'],
  ['age', 'Edad'],
  ['reason', 'Motivo de ingreso'],
  ['severity', 'Gravedad'],
  ['status', 'Estado de ingreso'],
]

function getLoadError(error) {
  if (error.response?.status === 404) {
    return 'La cama no tiene un paciente internado activo'
  }
  if (error.response?.status === 403) {
    return 'No autorizado'
  }
  return getClinicalApiMessage(error, 'No se pudo cargar la ficha clínica.')
}

function PatientSummary({ patient, bed, canDischarge, onDischarge }) {
  return (
    <section aria-labelledby="clinical-patient-title" className="clinical-summary glass">
      <div className="clinical-summary__heading">
        <div>
          <h2 id="clinical-patient-title">
            {patient.full_name || 'Ficha del paciente'}
          </h2>
          <p className="clinical-summary__bed">
            Cama {bed?.code ?? '—'}{bed?.ward ? ` · ${bed.ward}` : ''}
          </p>
        </div>
        {canDischarge && (
          <button
            className="primary-button primary-button--danger"
            onClick={onDischarge}
            type="button"
          >
            Egresar paciente
          </button>
        )}
      </div>
      <dl className="clinical-patient-fields">
        {PATIENT_FIELDS.filter(([key]) => patient[key] !== undefined
          && patient[key] !== null).map(([key, label]) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd>{String(patient[key]) || '—'}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function PatientClinicalPage() {
  const { id: bedId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useAuth()
  const canManage = CLINICAL_MANAGE_ROLES.has(user.role)
  const canDischarge = DISCHARGE_ROLES.has(user.role)
  const canMarkSeen = user.role === 'medico'
  const canRecordVitals = NURSING_RECORD_ROLES.has(user.role)
  const [profile, setProfile] = useState(null)
  const [bed, setBed] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [nursingRefreshVersion, setNursingRefreshVersion] = useState(0)
  const [dialog, setDialog] = useState(null)
  const [dialogError, setDialogError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [busyRequestId, setBusyRequestId] = useState(null)
  const [markSeenError, setMarkSeenError] = useState('')
  const dialogTrigger = useRef(null)
  const actionInProgress = useRef(false)
  const requestInProgress = useRef(false)
  const dialogOpenRef = useRef(false)
  const activeBedIdRef = useRef(bedId)

  useEffect(() => {
    activeBedIdRef.current = bedId
  }, [bedId])

  const refreshProfile = useCallback(async ({ isCurrent = () => true } = {}) => {
    const requestedBedId = bedId
    try {
      const [loadedProfile, bedResponse] = await Promise.all([
        getClinicalBed(requestedBedId),
        getBed(requestedBedId),
      ])
      if (isCurrent() && !dialogOpenRef.current
        && activeBedIdRef.current === requestedBedId) {
        setProfile(loadedProfile)
        setBed(bedResponse.data)
        setLastUpdatedAt(Date.now())
        setLoadError('')
      }
    } catch (error) {
      if (isCurrent() && !dialogOpenRef.current
        && activeBedIdRef.current === requestedBedId) {
        setLoadError(getLoadError(error))
      }
    } finally {
      if (isCurrent() && activeBedIdRef.current === requestedBedId) {
        setLoading(false)
      }
    }
  }, [bedId])
  const requestRefresh = useSignalRefresh({
    topics: [
      'beds',
      ...(CLINICAL_MANAGE_ROLES.has(user.role)
        || DISCHARGE_ROLES.has(user.role)
        ? ['clinical']
        : []),
      ...(LAB_REFRESH_ROLES.has(user.role) ? ['lab'] : []),
    ],
    userId: user.id,
    userRole: user.role,
    refresh: refreshProfile,
    paused: Boolean(dialog),
  })

  useEffect(() => {
    void requestRefresh()
    const intervalId = window.setInterval(
      () => void requestRefresh(),
      REFRESH_INTERVAL_MS,
    )
    return () => window.clearInterval(intervalId)
  }, [bedId, requestRefresh])

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(intervalId)
  }, [])

  function openDialog(type, item, event) {
    dialogTrigger.current = event.currentTarget
    dialogOpenRef.current = true
    setDialog({ type, item })
    setDialogError('')
    setFieldErrors({})
  }

  function restoreDialogFocus() {
    window.requestAnimationFrame(() => {
      if (dialogTrigger.current?.isConnected) {
        dialogTrigger.current.focus()
      }
    })
  }

  function closeDialog() {
    if (submitting) {
      return
    }
    dialogOpenRef.current = false
    setDialog(null)
    setDialogError('')
    setFieldErrors({})
    restoreDialogFocus()
  }

  async function submitDialog(payload) {
    if (!dialog || actionInProgress.current) {
      return
    }

    actionInProgress.current = true
    setSubmitting(true)
    setDialogError('')
    setFieldErrors({})
    try {
      if (dialog.type === 'order') {
        await createMedicationOrder(payload)
      } else if (dialog.type === 'lab') {
        await createLabRequest(payload)
      } else if (dialog.type === 'suspend') {
        await suspendMedicationOrder(dialog.item.id, payload.reason)
      } else if (dialog.type === 'cancel') {
        await cancelLabRequest(dialog.item.id, payload.reason)
      } else if (dialog.type === 'vitals') {
        await createVitalSigns(payload)
      } else if (dialog.type === 'discharge') {
        await dischargeWaitlistEntry(profile.patient.id, payload.discharge_reason)
      }
      if (dialog.type === 'discharge') {
        dialogOpenRef.current = false
        setDialog(null)
        navigate('/beds', {
          replace: true,
          state: {
            notice: 'Egreso registrado. El paciente dejó de estar internado y la cama pasó a limpieza.',
          },
        })
      } else {
        dialogOpenRef.current = false
        setDialog(null)
        restoreDialogFocus()
        void requestRefresh()
        if (dialog.type === 'vitals') {
          setNursingRefreshVersion((version) => version + 1)
        }
      }
    } catch (error) {
      if (dialog.type === 'discharge') {
        setDialogError(
          getWaitlistApiMessage(error, 'No se pudo egresar al paciente.'),
        )
        void requestRefresh()
      } else {
        const validation = getClinicalValidationErrors(error)
        setFieldErrors(validation.fieldErrors)
        const hasFieldErrors = Object.keys(validation.fieldErrors).length > 0
        setDialogError(
          validation.formError
          || (dialog.type === 'vitals' && hasFieldErrors
            ? 'No se pudieron guardar los signos vitales. Corrige los campos indicados.'
            : hasFieldErrors
              ? ''
              : getClinicalApiMessage(error, 'No se pudo completar la acción.')),
        )
      }
    } finally {
      actionInProgress.current = false
      setSubmitting(false)
    }
  }

  async function handleMarkSeen(requestId) {
    if (requestInProgress.current) {
      return
    }
    requestInProgress.current = true
    setBusyRequestId(requestId)
    setMarkSeenError('')
    try {
      await markLabResultSeen(requestId)
      void requestRefresh()
    } catch (error) {
      setMarkSeenError(
        getClinicalApiMessage(error, 'No se pudo marcar el resultado como visto.'),
      )
      void requestRefresh()
    } finally {
      requestInProgress.current = false
      setBusyRequestId(null)
    }
  }

  const medicationOrders = Array.isArray(profile?.medication_orders)
    ? profile.medication_orders
    : []
  const labRequests = Array.isArray(profile?.lab_requests)
    ? profile.lab_requests
    : []
  const unseenCount = Number.isFinite(profile?.unseen_results_count)
    ? profile.unseen_results_count
    : null
  const backAction = (
    <Link
      className="secondary-button button-link"
      state={location.state?.from?.pathname === '/checklist'
        ? { statusFilter: location.state.from.statusFilter }
        : undefined}
      to={location.state?.from?.pathname === '/checklist'
        ? '/checklist'
        : '/beds'}
    >
      ← Volver
    </Link>
  )
  const updatedSubtitle = lastUpdatedAt === null
    ? 'Paciente internado'
    : `Paciente internado · Actualizado hace ${Math.max(0, Math.floor((now - lastUpdatedAt) / 1000))} s`

  return (
    <DashboardPage
      actions={backAction}
      title="Ficha clínica"
      subtitle={updatedSubtitle}
      updatedAt={lastUpdatedAt}
      now={now}
    >
      {loadError && (
        <p className="message message-error" role="alert">
          {loadError}
        </p>
      )}
      {loading && !profile && !loadError && (
        <p aria-live="polite" className="page-status">
          Cargando ficha clínica...
        </p>
      )}

      {profile?.patient && (
        <PatientSummary
          bed={bed}
          canDischarge={canDischarge}
          onDischarge={(event) => openDialog('discharge', null, event)}
          patient={profile.patient}
        />
      )}

      <NursingVitalSignsSection
        bedId={bedId}
        canRecord={canRecordVitals
          && profile?.patient?.id !== undefined
          && profile?.patient?.id !== null}
        entryId={profile?.patient?.id}
        key={bedId}
        onRecord={(event) => openDialog('vitals', null, event)}
        refreshVersion={nursingRefreshVersion}
      />

      {profile && (
        <>
          <section aria-labelledby="clinical-orders-title" className="clinical-section glass">
            <div className="clinical-section__heading">
              <h2 id="clinical-orders-title">Indicaciones</h2>
              {canManage && (
                <button
                  className="primary-button"
                  onClick={(event) => openDialog('order', null, event)}
                  type="button"
                >
                  Nueva indicación
                </button>
              )}
            </div>
            {medicationOrders.length === 0 ? (
              <p className="clinical-empty">Sin indicaciones</p>
            ) : (
              <div className="clinical-table-scroll" tabIndex="0">
                <table className="clinical-table">
                  <thead>
                    <tr>
                      <th scope="col">Fármaco</th>
                      <th scope="col">Dosis</th>
                      <th scope="col">Vía</th>
                      <th scope="col">Frecuencia</th>
                      <th scope="col">Inicio</th>
                      <th scope="col">Estado</th>
                      <th scope="col">Creada por</th>
                      {canManage && <th scope="col">Acciones</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {medicationOrders.map((order) => (
                      <tr key={order.id}>
                        <td>{order.drug ?? '—'}</td>
                        <td>{order.dose ?? '—'}</td>
                        <td>{order.route_label ?? getRouteLabel(order.route)}</td>
                        <td>
                          {order.frequency_hours === undefined
                            ? '—'
                            : `Cada ${order.frequency_hours} h`}
                        </td>
                        <td>{formatClinicalDate(order.start_at)}</td>
                        <td>
                          <span className={`status-pill ${order.status === 'activa'
                            ? 'status-pill--active'
                            : 'status-pill--inactive'}`}
                          >
                            {getOrderStatusLabel(order.status)}
                          </span>
                        </td>
                        <td>
                          {order.created_by_username
                            ?? (order.created_by === undefined
                              ? '—'
                              : `Usuario #${order.created_by}`)}
                        </td>
                        {canManage && (
                          <td>
                            {order.status === 'activa' && (
                              <button
                                className="row-action row-action--danger"
                                onClick={(event) => openDialog('suspend', order, event)}
                                type="button"
                              >
                                Suspender
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section aria-labelledby="clinical-lab-title" className="clinical-section glass">
            <div className="clinical-section__heading">
              <h2 id="clinical-lab-title">Laboratorio</h2>
              {canManage && (
                <button
                  className="primary-button"
                  onClick={(event) => openDialog('lab', null, event)}
                  type="button"
                >
                  Nueva solicitud
                </button>
              )}
            </div>
            {markSeenError && (
              <p className="message message-error" role="alert">
                {markSeenError}
              </p>
            )}
            {unseenCount !== null && unseenCount > 0 && (
              <p className="clinical-unseen-count" role="status">
                {unseenCount} resultado{unseenCount === 1 ? '' : 's'} sin ver
              </p>
            )}
            {labRequests.length === 0 ? (
              <p className="clinical-empty">Sin solicitudes</p>
            ) : (
              <div className="clinical-table-scroll" tabIndex="0">
                <table className="clinical-table clinical-table--lab">
                  <thead>
                    <tr>
                      <th scope="col">Examen</th>
                      <th scope="col">Prioridad</th>
                      <th scope="col">Estado</th>
                      <th scope="col">Fecha</th>
                      {canManage && <th scope="col">Acciones</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {labRequests.map((request) => (
                      <tr key={request.id}>
                        <td>{request.exam_label ?? getExamLabel(request.exam)}</td>
                        <td>
                          <span className={`status-pill ${request.priority === 'urgente'
                            ? 'status-pill--urgent'
                            : 'status-pill--active'}`}
                          >
                            {request.priority_label ?? getPriorityLabel(request.priority)}
                          </span>
                        </td>
                        <td>{getLabStatusLabel(request.status)}</td>
                        <td>{formatClinicalDate(request.created_at)}</td>
                        {canManage && (
                          <td>
                            {request.status === 'pendiente' && (
                              <button
                                className="row-action row-action--danger"
                                onClick={(event) => openDialog('cancel', request, event)}
                                type="button"
                              >
                                Cancelar
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {labRequests.some((request) => (
              request.status === 'completada'
              && typeof request.result_text === 'string'
              && request.result_text.length > 0
            ))
              && (
                <section aria-label="Resultados de laboratorio" className="clinical-results">
                  <h3>Resultados</h3>
                  {labRequests.filter((request) => (
                    request.status === 'completada'
                    && typeof request.result_text === 'string'
                    && request.result_text.length > 0
                  )).map((request) => (
                      <article className="clinical-result glass" key={request.id}>
                        <div className="clinical-result__heading">
                          <h4>{request.exam_label ?? getExamLabel(request.exam)}</h4>
                          {request.has_new_result === true && (
                            <span className="status-pill status-pill--urgent">
                              Resultado nuevo
                            </span>
                          )}
                        </div>
                        {request.result_text && (
                          <p className="clinical-result__text">{request.result_text}</p>
                        )}
                        {request.resulted_at && (
                          <p className="clinical-result__date">
                            Cargado: {formatClinicalDate(request.resulted_at)}
                          </p>
                        )}
                        {canMarkSeen && request.has_new_result === true && (
                          <button
                            className="secondary-button"
                            disabled={busyRequestId === request.id}
                            onClick={() => handleMarkSeen(request.id)}
                            type="button"
                          >
                            {busyRequestId === request.id
                              ? 'Actualizando...'
                              : 'Marcar como visto'}
                          </button>
                        )}
                      </article>
                  ))}
                </section>
              )}
          </section>
        </>
      )}

      {dialog && (
        (canManage
          || (dialog.type === 'vitals' && canRecordVitals)
          || (dialog.type === 'discharge' && canDischarge))
      ) && (
        <ClinicalActionDialog
          entryId={profile?.patient?.id}
          errorMessage={dialogError}
          fieldErrors={fieldErrors}
          onCancel={closeDialog}
          onSubmit={submitDialog}
          submitting={submitting}
          type={dialog.type}
        />
      )}
    </DashboardPage>
  )
}

export default PatientClinicalPage
