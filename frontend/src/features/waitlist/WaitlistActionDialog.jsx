import { useRef, useState } from 'react'
import useDialogKeyboardNavigation from '../beds/useDialogKeyboardNavigation.js'
import { getSeverityLabel } from './waitlistPresentation.js'

const SEVERITY_OPTIONS = [
  { value: 'critico', label: 'Crítico' },
  { value: 'urgente', label: 'Urgente' },
  { value: 'estable', label: 'Estable' },
]

function WaitlistActionDialog({
  type,
  entry,
  beds,
  bedsLoading,
  bedsError,
  submitting,
  errorMessage,
  fieldErrors,
  onCancel,
  onSubmit,
}) {
  const [form, setForm] = useState({
    full_name: '',
    document_number: '',
    age: '',
    reason: '',
    severity: '',
  })
  const [severity, setSeverity] = useState(entry?.severity || '')
  const [bedId, setBedId] = useState('')
  const [cancelReason, setCancelReason] = useState('')
  const [cancelReasonError, setCancelReasonError] = useState('')
  const dialogRef = useRef(null)
  useDialogKeyboardNavigation(dialogRef, onCancel, submitting)

  const titles = {
    register: 'Registrar paciente',
    severity: 'Cambiar gravedad',
    assign: 'Asignar cama',
    cancel: 'Cancelar entrada',
  }

  function handleCreateChange(event) {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
  }

  function renderFieldError(field) {
    const messages = fieldErrors[field]
    if (!messages?.length) {
      return null
    }

    return (
      <span
        className="field-error"
        id={`waitlist-${field}-error`}
        role="alert"
      >
        {messages.join(' ')}
      </span>
    )
  }

  function handleSubmit(event) {
    event.preventDefault()

    if (type === 'register') {
      onSubmit({
        ...form,
        age: Number(form.age),
      })
      return
    }
    if (type === 'severity') {
      onSubmit({ severity })
      return
    }
    if (type === 'assign') {
      onSubmit({ bed_id: Number(bedId) })
      return
    }

    const trimmedReason = cancelReason.trim()
    if (!trimmedReason) {
      setCancelReasonError('Indica el motivo de cancelación.')
      return
    }
    setCancelReasonError('')
    onSubmit({ reason: trimmedReason })
  }

  const hasAvailableBeds = beds.length > 0
  const canConfirm = type !== 'assign'
    || (!bedsLoading && !bedsError && hasAvailableBeds && bedId !== '')
  const cancelReasonDescription = [
    'waitlist-cancel-warning',
    'waitlist-cancel-count',
    cancelReasonError ? 'waitlist-cancel-error' : null,
  ].filter(Boolean).join(' ')

  return (
    <div className="bed-dialog-backdrop">
      <section
        aria-labelledby="waitlist-dialog-title"
        aria-modal="true"
        className="bed-dialog waitlist-dialog glass"
        ref={dialogRef}
        role="dialog"
      >
        <h2 id="waitlist-dialog-title">{titles[type]}</h2>
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}

        {type === 'register' && (
          <form
            className="bed-dialog__form waitlist-dialog__form"
            onSubmit={handleSubmit}
          >
            <label htmlFor="waitlist-full-name">Nombre completo</label>
            <input
              aria-describedby={fieldErrors.full_name?.length
                ? 'waitlist-full_name-error'
                : undefined}
              aria-invalid={Boolean(fieldErrors.full_name?.length)}
              autoComplete="name"
              autoFocus
              disabled={submitting}
              id="waitlist-full-name"
              name="full_name"
              onChange={handleCreateChange}
              required
              value={form.full_name}
            />
            {renderFieldError('full_name')}

            <label htmlFor="waitlist-document-number">Documento</label>
            <input
              aria-describedby={fieldErrors.document_number?.length
                ? 'waitlist-document_number-error'
                : undefined}
              aria-invalid={Boolean(fieldErrors.document_number?.length)}
              autoComplete="off"
              disabled={submitting}
              id="waitlist-document-number"
              name="document_number"
              onChange={handleCreateChange}
              required
              value={form.document_number}
            />
            {renderFieldError('document_number')}

            <label htmlFor="waitlist-age">Edad</label>
            <input
              aria-describedby={fieldErrors.age?.length
                ? 'waitlist-age-error'
                : undefined}
              aria-invalid={Boolean(fieldErrors.age?.length)}
              disabled={submitting}
              id="waitlist-age"
              min="0"
              name="age"
              onChange={handleCreateChange}
              required
              type="number"
              value={form.age}
            />
            {renderFieldError('age')}

            <label htmlFor="waitlist-reason">Motivo de ingreso</label>
            <textarea
              aria-describedby={fieldErrors.reason?.length
                ? 'waitlist-reason-error'
                : undefined}
              aria-invalid={Boolean(fieldErrors.reason?.length)}
              disabled={submitting}
              id="waitlist-reason"
              name="reason"
              onChange={handleCreateChange}
              required
              rows="3"
              value={form.reason}
            />
            {renderFieldError('reason')}

            <label htmlFor="waitlist-severity">Gravedad</label>
            <select
              aria-describedby={fieldErrors.severity?.length
                ? 'waitlist-severity-error'
                : undefined}
              aria-invalid={Boolean(fieldErrors.severity?.length)}
              disabled={submitting}
              id="waitlist-severity"
              name="severity"
              onChange={handleCreateChange}
              required
              value={form.severity}
            >
              <option value="">Selecciona una gravedad</option>
              {SEVERITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            {renderFieldError('severity')}

            <div className="form-actions">
              <button
                className="secondary-button"
                disabled={submitting}
                onClick={onCancel}
                type="button"
              >
                Cerrar
              </button>
              <button
                className="primary-button"
                disabled={submitting}
                type="submit"
              >
                {submitting ? 'Registrando...' : 'Registrar paciente'}
              </button>
            </div>
          </form>
        )}

        {type === 'severity' && (
          <form
            className="bed-dialog__form waitlist-dialog__form"
            onSubmit={handleSubmit}
          >
            <label htmlFor="waitlist-change-severity">Nueva gravedad</label>
            <select
              autoFocus
              disabled={submitting}
              id="waitlist-change-severity"
              onChange={(event) => setSeverity(event.target.value)}
              required
              value={severity}
            >
              {SEVERITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <p>
              Gravedad actual: {getSeverityLabel(entry.severity)}. Confirma el
              cambio para actualizar la clasificación.
            </p>
            <div className="form-actions">
              <button
                className="secondary-button"
                disabled={submitting}
                onClick={onCancel}
                type="button"
              >
                Cerrar
              </button>
              <button
                className="primary-button"
                disabled={submitting || !severity}
                type="submit"
              >
                {submitting ? 'Guardando...' : 'Confirmar cambio'}
              </button>
            </div>
          </form>
        )}

        {type === 'assign' && (
          <form
            className="bed-dialog__form waitlist-dialog__form"
            onSubmit={handleSubmit}
          >
            {bedsLoading ? (
              <p aria-live="polite" className="page-status">
                Cargando camas disponibles...
              </p>
            ) : bedsError ? (
              <p className="message message-error" role="alert">
                {bedsError}
              </p>
            ) : hasAvailableBeds ? (
              <>
                <label htmlFor="waitlist-assign-bed">Cama disponible</label>
                <select
                  autoFocus
                  disabled={submitting}
                  id="waitlist-assign-bed"
                  onChange={(event) => setBedId(event.target.value)}
                  required
                  value={bedId}
                >
                  <option value="">Selecciona una cama</option>
                  {beds.map((bed) => (
                    <option key={bed.id} value={bed.id}>
                      {bed.code} · {bed.ward}
                    </option>
                  ))}
                </select>
                <p>Confirma para asignar la cama seleccionada.</p>
              </>
            ) : (
              <section className="empty-state glass" role="status">
                No hay camas activas disponibles para asignar.
              </section>
            )}

            <div className="form-actions">
              <button
                autoFocus={!hasAvailableBeds}
                className="secondary-button"
                disabled={submitting}
                onClick={onCancel}
                type="button"
              >
                Cerrar
              </button>
              <button
                className="primary-button"
                disabled={submitting || !canConfirm}
                type="submit"
              >
                {submitting ? 'Asignando...' : 'Confirmar asignación'}
              </button>
            </div>
          </form>
        )}

        {type === 'cancel' && (
          <form
            className="bed-dialog__form waitlist-dialog__form"
            onSubmit={handleSubmit}
          >
            <label htmlFor="waitlist-cancel-reason">Motivo de cancelación</label>
            <textarea
              aria-describedby={cancelReasonDescription}
              aria-invalid={Boolean(cancelReasonError)}
              autoFocus
              disabled={submitting}
              id="waitlist-cancel-reason"
              maxLength={200}
              onChange={(event) => {
                setCancelReason(event.target.value)
                setCancelReasonError('')
              }}
              required
              rows="3"
              value={cancelReason}
            />
            <p className="waitlist-dialog__warning" id="waitlist-cancel-warning">
              No incluya nombres ni documentos en el motivo
            </p>
            <p className="waitlist-dialog__counter" id="waitlist-cancel-count">
              {cancelReason.length}/200 caracteres
            </p>
            {cancelReasonError && (
              <span
                className="field-error"
                id="waitlist-cancel-error"
                role="alert"
              >
                {cancelReasonError}
              </span>
            )}
            <div className="form-actions">
              <button
                className="secondary-button"
                disabled={submitting}
                onClick={onCancel}
                type="button"
              >
                Cerrar
              </button>
              <button
                className="primary-button"
                disabled={submitting || !cancelReason.trim()}
                type="submit"
              >
                {submitting ? 'Cancelando...' : 'Confirmar cancelación'}
              </button>
            </div>
          </form>
        )}
      </section>
    </div>
  )
}

export default WaitlistActionDialog
