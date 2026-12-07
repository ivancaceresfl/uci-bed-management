import { useRef, useState } from 'react'
import useDialogKeyboardNavigation from '../beds/useDialogKeyboardNavigation.js'
import {
  CLINICAL_ROUTES,
  getRouteLabel,
  LAB_EXAMS,
} from './clinicalPresentation.js'
import {
  formatChecklistDateTime,
  validateVitalSigns,
  VITAL_SIGN_FIELDS,
} from './nursingPresentation.js'

function DoseSummary({ dose }) {
  const fields = [
    ['full_name', 'Paciente'],
    ['bed_code', 'Cama'],
    ['drug', 'Fármaco'],
    ['dose', 'Dosis'],
    ['route', 'Vía'],
  ]

  return (
    <dl className="clinical-patient-fields dose-action-summary">
      {fields.map(([name, label]) => (
        <div key={name}>
          <dt>{label}</dt>
          <dd>
            {name === 'route'
              ? getRouteLabel(dose[name])
              : dose[name] ?? '—'}
          </dd>
        </div>
      ))}
      <div>
        <dt>Hora programada (La Paz)</dt>
        <dd>{formatChecklistDateTime(dose.scheduled_for)}</dd>
      </div>
    </dl>
  )
}

function ClinicalActionDialog({
  type,
  entryId,
  dose,
  submitting,
  errorMessage,
  fieldErrors,
  task,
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
    omit_reason: '',
    confirm_administered: false,
    systolic: '',
    diastolic: '',
    heart_rate: '',
    respiratory_rate: '',
    oxygen_saturation: '',
    temperature_c: '',
    discharge_reason: '',
    confirm_discharge: false,
    requires_maintenance: false,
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
    administer: 'Administrar dosis',
    omit: 'Omitir dosis',
    discharge: 'Egresar paciente',
    task_finish: 'Finalizar tarea',
  }
  const isReasonAction = type === 'suspend' || type === 'cancel'
  const reasonId = 'clinical-action-reason'

  function updateField(event) {
    const { name } = event.target
    const value = event.target.type === 'checkbox'
      ? event.target.checked
      : event.target.value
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
    } else if (type === 'administer') {
      if (!form.confirm_administered) {
        return
      }
      onSubmit({})
    } else if (type === 'omit') {
      const reason = form.omit_reason.trim()
      if (!reason) {
        setLocalFieldErrors((previous) => ({
          ...previous,
          omit_reason: ['Indica el motivo de omisión.'],
        }))
        setLocalFormError('El motivo de omisión es obligatorio.')
        return
      }
      onSubmit({ omit_reason: reason })
    } else if (type === 'discharge') {
      if (!form.discharge_reason || !form.confirm_discharge) {
        return
      }
      onSubmit({ discharge_reason: form.discharge_reason })
    } else if (type === 'task_finish') {
      onSubmit({
        requires_maintenance: task?.task_type === 'limpieza'
          && form.requires_maintenance,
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
          {(type === 'administer' || type === 'omit') && (
            <DoseSummary dose={dose} />
          )}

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

          {type === 'task_finish' && (
            <>
              <p>
                Confirma que finalizó la tarea de {task.task_type_label.toLocaleLowerCase('es')}
                {' '}en la cama <strong>{task.bed_code}</strong>.
              </p>
              {task.task_type === 'limpieza' && (
                <label
                  className="clinical-discharge-confirm"
                  htmlFor="clinical-task-requires-maintenance"
                >
                  <input
                    checked={form.requires_maintenance}
                    disabled={submitting}
                    id="clinical-task-requires-maintenance"
                    name="requires_maintenance"
                    onChange={updateField}
                    type="checkbox"
                  />
                  <span>La cama requiere mantenimiento</span>
                </label>
              )}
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

          {type === 'discharge' && (
            <>
              <p id="clinical-discharge-summary">
                La cama pasará a limpieza y el paciente dejará de estar internado.
              </p>
              <label htmlFor="clinical-discharge-reason">
                Categoría de egreso
              </label>
              <select
                aria-describedby="clinical-discharge-summary"
                autoFocus
                disabled={submitting}
                id="clinical-discharge-reason"
                name="discharge_reason"
                onChange={updateField}
                required
                value={form.discharge_reason}
              >
                <option value="">Selecciona una categoría</option>
                <option value="alta">Alta</option>
                <option value="traslado">Traslado</option>
                <option value="fallecimiento">Fallecimiento</option>
              </select>
              <label
                className="clinical-discharge-confirm"
                htmlFor="clinical-discharge-confirm"
              >
                <input
                  checked={form.confirm_discharge}
                  disabled={submitting}
                  id="clinical-discharge-confirm"
                  name="confirm_discharge"
                  onChange={updateField}
                  required
                  type="checkbox"
                />
                <span>Confirmo el egreso del paciente</span>
              </label>
            </>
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

          {type === 'administer' && (
            <>
              <label className="dose-confirmation" htmlFor="clinical-dose-confirm">
                <input
                  aria-describedby="clinical-dose-administer-warning"
                  autoFocus
                  checked={form.confirm_administered}
                  disabled={submitting}
                  id="clinical-dose-confirm"
                  name="confirm_administered"
                  onChange={updateField}
                  required
                  type="checkbox"
                />
                <span>Confirmo que esta dosis fue administrada</span>
              </label>
              <p
                className="waitlist-dialog__warning"
                id="clinical-dose-administer-warning"
              >
                La hora de administración se toma de la hora en que usted guarda este
                registro. Si administró la dosis antes, quedará marcada según la hora de
                registro.
              </p>
            </>
          )}

          {type === 'omit' && (
            <>
              <label htmlFor="clinical-dose-omit-reason">Motivo de omisión</label>
              <textarea
                aria-describedby={[
                  'clinical-dose-omit-warning',
                  'clinical-dose-omit-count',
                  localFieldErrors.omit_reason?.length
                    ? 'clinical-omit_reason-error'
                    : null,
                ].filter(Boolean).join(' ')}
                aria-invalid={Boolean(localFieldErrors.omit_reason?.length)}
                aria-required="true"
                autoFocus
                disabled={submitting}
                id="clinical-dose-omit-reason"
                maxLength={200}
                name="omit_reason"
                onChange={updateField}
                rows={3}
                value={form.omit_reason}
              />
              <span
                className="waitlist-dialog__warning"
                id="clinical-dose-omit-warning"
              >
                No incluya nombres ni documentos en el motivo
              </span>
              <span
                className="waitlist-dialog__counter"
                id="clinical-dose-omit-count"
              >
                {form.omit_reason.length}/200 caracteres
              </span>
              {renderFieldError('omit_reason')}
              {localFormError && (
                <p className="message message-error" role="alert">
                  {localFormError}
                </p>
              )}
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
            <button
              className="primary-button"
              disabled={submitting
                || (type === 'administer' && !form.confirm_administered)
                || (type === 'discharge'
                  && (!form.discharge_reason || !form.confirm_discharge))}
              type="submit"
            >
              {submitting
                ? 'Guardando...'
                : type === 'sample'
                  ? 'Confirmar toma'
                  : type === 'result'
                    ? 'Confirmar carga'
                    : type === 'administer'
                      ? 'Confirmar administración'
                      : type === 'omit'
                        ? 'Confirmar omisión'
                    : type === 'vitals'
                      ? 'Registrar signos vitales'
                      : type === 'discharge'
                        ? 'Egresar paciente'
                      : type === 'task_finish'
                        ? 'Finalizar tarea'
                    : 'Confirmar'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default ClinicalActionDialog
