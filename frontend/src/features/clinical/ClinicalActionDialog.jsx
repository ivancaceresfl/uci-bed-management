import { useRef, useState } from 'react'
import useDialogKeyboardNavigation from '../beds/useDialogKeyboardNavigation.js'
import { CLINICAL_ROUTES, LAB_EXAMS } from './clinicalPresentation.js'
import {
  validateVitalSigns,
  VITAL_SIGN_FIELDS,
} from './nursingPresentation.js'

function ClinicalActionDialog({
  type,
  entryId,
  submitting,
  errorMessage,
  fieldErrors,
  onCancel,
  onSubmit,
}) {
  const [form, setForm] = useState({
    drug: '',
    dose: '',
    route: '',
    frequency_hours: '',
    start_at: '',
    exam: '',
    priority: 'rutina',
    notes: '',
    reason: '',
    result_text: '',
    systolic: '',
    diastolic: '',
    heart_rate: '',
    respiratory_rate: '',
    oxygen_saturation: '',
    temperature_c: '',
  })
  const [resultError, setResultError] = useState('')
  const [localFieldErrors, setLocalFieldErrors] = useState({})
  const [localFormError, setLocalFormError] = useState('')
  const dialogRef = useRef(null)
  useDialogKeyboardNavigation(dialogRef, onCancel, submitting)

  const titles = {
    order: 'Nueva indicación',
    lab: 'Nueva solicitud',
    suspend: 'Suspender indicación',
    cancel: 'Cancelar solicitud',
    sample: 'Registrar toma de muestra',
    result: 'Cargar resultado',
    vitals: 'Registrar signos vitales',
  }
  const isReasonAction = type === 'suspend' || type === 'cancel'
  const reasonId = 'clinical-action-reason'

  function updateField(event) {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
    setLocalFieldErrors((previous) => ({ ...previous, [name]: [] }))
    setLocalFormError('')
  }

  function renderFieldError(field) {
    const errors = [
      ...(fieldErrors[field] ?? []),
      ...(localFieldErrors[field] ?? []),
    ]
    if (!errors?.length) {
      return null
    }
    return (
      <span className="field-error" id={`clinical-${field}-error`} role="alert">
        {errors.join(' ')}
      </span>
    )
  }

  function submit(event) {
    event.preventDefault()
    if (type === 'order') {
      onSubmit({
        entry_id: entryId,
        drug: form.drug.trim(),
        dose: form.dose.trim(),
        route: form.route,
        frequency_hours: Number(form.frequency_hours),
        start_at: new Date(form.start_at).toISOString(),
      })
    } else if (type === 'lab') {
      onSubmit({
        entry_id: entryId,
        exam: form.exam,
        priority: form.priority,
        notes: form.notes.trim(),
      })
    } else if (type === 'sample') {
      onSubmit({})
    } else if (type === 'result') {
      const resultText = form.result_text.trim()
      if (!resultText) {
        setResultError('El resultado es obligatorio.')
        return
      }
      setResultError('')
      onSubmit({ result_text: resultText })
    } else if (type === 'vitals') {
      const validationErrors = validateVitalSigns(form)
      setLocalFieldErrors(validationErrors)
      if (Object.keys(validationErrors).length > 0) {
        setLocalFormError('Revisa los campos indicados antes de guardar.')
        return
      }

      setLocalFormError('')
      onSubmit({
        entry_id: entryId,
        ...Object.fromEntries(VITAL_SIGN_FIELDS.map((field) => [
          field.name,
          field.decimalPlaces === 0
            ? Number(form[field.name])
            : form[field.name],
        ])),
      })
    } else {
      onSubmit({ reason: form.reason.trim() })
    }
  }

  return (
    <div className="bed-dialog-backdrop">
      <section
        aria-labelledby="clinical-dialog-title"
        aria-modal="true"
        className="bed-dialog waitlist-dialog glass clinical-dialog"
        ref={dialogRef}
        role="dialog"
      >
        <h2 id="clinical-dialog-title">{titles[type]}</h2>
        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}

        <form className="bed-dialog__form waitlist-dialog__form" onSubmit={submit}>
          {type === 'order' && (
            <>
              <label htmlFor="clinical-drug">Fármaco</label>
              <input
                autoFocus
                disabled={submitting}
                id="clinical-drug"
                maxLength={120}
                name="drug"
                onChange={updateField}
                required
                value={form.drug}
              />
              {renderFieldError('drug')}

              <label htmlFor="clinical-dose">Dosis</label>
              <input
                disabled={submitting}
                id="clinical-dose"
                maxLength={100}
                name="dose"
                onChange={updateField}
                required
                value={form.dose}
              />
              {renderFieldError('dose')}

              <label htmlFor="clinical-route">Vía</label>
              <select
                disabled={submitting}
                id="clinical-route"
                name="route"
                onChange={updateField}
                required
                value={form.route}
              >
                <option value="">Selecciona una vía</option>
                {CLINICAL_ROUTES.map((route) => (
                  <option key={route.value} value={route.value}>
                    {route.label}
                  </option>
                ))}
              </select>
              {renderFieldError('route')}

              <label htmlFor="clinical-frequency">Frecuencia (horas)</label>
              <input
                disabled={submitting}
                id="clinical-frequency"
                max={24}
                min={1}
                name="frequency_hours"
                onChange={updateField}
                required
                type="number"
                value={form.frequency_hours}
              />
              {renderFieldError('frequency_hours')}

              <label htmlFor="clinical-start-at">Hora de inicio</label>
              <input
                disabled={submitting}
                id="clinical-start-at"
                name="start_at"
                onChange={updateField}
                required
                type="datetime-local"
                value={form.start_at}
              />
              {renderFieldError('start_at')}
            </>
          )}

          {type === 'lab' && (
            <>
              <label htmlFor="clinical-exam">Examen</label>
              <select
                autoFocus
                disabled={submitting}
                id="clinical-exam"
                name="exam"
                onChange={updateField}
                required
                value={form.exam}
              >
                <option value="">Selecciona un examen</option>
                {LAB_EXAMS.map((exam) => (
                  <option key={exam.value} value={exam.value}>
                    {exam.label}
                  </option>
                ))}
              </select>
              {renderFieldError('exam')}

              <label htmlFor="clinical-priority">Prioridad</label>
              <select
                disabled={submitting}
                id="clinical-priority"
                name="priority"
                onChange={updateField}
                value={form.priority}
              >
                <option value="rutina">Rutina</option>
                <option value="urgente">Urgente</option>
              </select>
              {renderFieldError('priority')}

              <label htmlFor="clinical-notes">
                Indicaciones para la toma de muestra (no incluya nombres,
                documentos ni datos clínicos)
              </label>
              <textarea
                disabled={submitting}
                id="clinical-notes"
                maxLength={200}
                name="notes"
                onChange={updateField}
                rows={3}
                value={form.notes}
              />
              <span className="waitlist-dialog__counter">
                {form.notes.length}/200 caracteres
              </span>
              {renderFieldError('notes')}
            </>
          )}

          {type === 'sample' && (
            <p>
              Confirma que se tomó la muestra de este examen. La solicitud
              cambiará a “Muestra tomada”.
            </p>
          )}

          {type === 'result' && (
            <>
              <label htmlFor="clinical-result-text">Resultado</label>
              <textarea
                autoFocus
                aria-describedby={[
                  'clinical-result-warning',
                  'clinical-result-count',
                  resultError ? 'clinical-result-local-error' : null,
                  fieldErrors.result_text?.length
                    ? 'clinical-result_text-error'
                    : null,
                ].filter(Boolean).join(' ')}
                aria-invalid={Boolean(resultError || fieldErrors.result_text?.length)}
                disabled={submitting}
                id="clinical-result-text"
                maxLength={2000}
                name="result_text"
                onChange={(event) => {
                  updateField(event)
                  setResultError('')
                }}
                required
                rows={7}
                value={form.result_text}
              />
              <span className="waitlist-dialog__warning" id="clinical-result-warning">
                No incluya nombre ni documento del paciente en el resultado.
              </span>
              <span className="waitlist-dialog__counter" id="clinical-result-count">
                {form.result_text.length}/2000 caracteres
              </span>
              {resultError && (
                <span
                  className="field-error"
                  id="clinical-result-local-error"
                  role="alert"
                >
                  {resultError}
                </span>
              )}
              {renderFieldError('result_text')}
            </>
          )}

          {type === 'vitals' && (
            <>
              <p className="clinical-field-help">
                Los registros no se pueden editar; un error se corrige con un registro nuevo.
              </p>
              {localFormError && (
                <p className="message message-error" role="alert">
                  {localFormError}
                </p>
              )}
              {VITAL_SIGN_FIELDS.map((field, index) => {
                const errorId = `clinical-${field.name}-error`
                const helpId = `clinical-${field.name}-help`
                const hasError = Boolean(
                  fieldErrors[field.name]?.length
                  || localFieldErrors[field.name]?.length,
                )
                return (
                  <div className="nursing-vital-input" key={field.name}>
                    <label htmlFor={`clinical-${field.name}`}>
                      {field.label} ({field.unit})
                    </label>
                    <input
                      aria-describedby={`${helpId}${hasError ? ` ${errorId}` : ''}`}
                      aria-invalid={hasError}
                      autoFocus={index === 0}
                      disabled={submitting}
                      id={`clinical-${field.name}`}
                      max={field.max}
                      min={field.min}
                      name={field.name}
                      onChange={updateField}
                      required
                      step={field.step}
                      type="number"
                      value={form[field.name]}
                    />
                    <span className="clinical-field-help" id={helpId}>
                      Rango de plausibilidad: {field.min}–{field.max} {field.unit}.
                    </span>
                    {renderFieldError(field.name)}
                  </div>
                )
              })}
            </>
          )}

          {isReasonAction && (
            <>
              <label htmlFor={reasonId}>Motivo</label>
              <textarea
                autoFocus
                aria-describedby="clinical-reason-warning clinical-reason-count"
                disabled={submitting}
                id={reasonId}
                maxLength={200}
                name="reason"
                onChange={updateField}
                required
                rows={3}
                value={form.reason}
              />
              <span className="waitlist-dialog__warning" id="clinical-reason-warning">
                No incluya nombres ni documentos en el motivo.
              </span>
              <span className="waitlist-dialog__counter" id="clinical-reason-count">
                {form.reason.length}/200 caracteres
              </span>
              {renderFieldError('reason')}
            </>
          )}

          <div className="form-actions">
            <button
              autoFocus={type === 'sample'}
              className="secondary-button"
              disabled={submitting}
              onClick={onCancel}
              type="button"
            >
              Volver
            </button>
            <button className="primary-button" disabled={submitting} type="submit">
              {submitting
                ? 'Guardando...'
                : type === 'sample'
                  ? 'Confirmar toma'
                  : type === 'result'
                    ? 'Confirmar carga'
                    : type === 'vitals'
                      ? 'Registrar signos vitales'
                    : 'Confirmar'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default ClinicalActionDialog
