import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  createBed,
  getBed,
  getBedApiMessage,
  getBedValidationErrors,
  updateBed,
} from './bedsApi.js'
import { DashboardPage } from './DashboardChrome.jsx'

const EMPTY_FORM = {
  code: '',
  ward: '',
  notes: '',
}

function BedFormPage() {
  const { id } = useParams()
  const isEditing = Boolean(id)
  const navigate = useNavigate()
  const [form, setForm] = useState(EMPTY_FORM)
  const [loading, setLoading] = useState(isEditing)
  const [submitting, setSubmitting] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [formError, setFormError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  useEffect(() => {
    if (!isEditing) {
      return undefined
    }

    let active = true
    getBed(id)
      .then(({ data }) => {
        if (active) {
          setForm({
            code: data.code || '',
            ward: data.ward || '',
            notes: data.notes || '',
          })
        }
      })
      .catch((error) => {
        if (active) {
          setLoadError(
            getBedApiMessage(error, 'No se pudo cargar la cama.'),
          )
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [id, isEditing])

  function handleChange(event) {
    const { name, value } = event.target
    setForm((previous) => ({ ...previous, [name]: value }))
    setFieldErrors((previous) => ({ ...previous, [name]: undefined }))
    setFormError('')
  }

  function renderFieldError(field) {
    if (!fieldErrors[field]?.length) {
      return null
    }
    return (
      <span className="field-error" id={`${field}-error`} role="alert">
        {fieldErrors[field].join(' ')}
      </span>
    )
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitting(true)
    setFormError('')
    setFieldErrors({})

    try {
      if (isEditing) {
        await updateBed(id, form)
      } else {
        await createBed(form)
      }
      navigate('/beds/manage', { replace: true })
    } catch (error) {
      const validation = getBedValidationErrors(error)
      setFieldErrors(validation.fieldErrors)
      setFormError(validation.formError)
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <DashboardPage title={isEditing ? 'Editar cama' : 'Registrar cama'}>
        <p className="page-status" aria-live="polite">Cargando cama...</p>
      </DashboardPage>
    )
  }

  if (loadError) {
    return (
      <DashboardPage title={isEditing ? 'Editar cama' : 'Registrar cama'}>
        <p className="message message-error" role="alert">{loadError}</p>
        <Link className="secondary-button button-link" to="/beds/manage">
          Volver a administración de camas
        </Link>
      </DashboardPage>
    )
  }

  return (
    <DashboardPage
      actions={
        <Link className="secondary-button button-link" to="/beds/manage">
          Volver a camas
        </Link>
      }
      subtitle="Administración de camas"
      title={isEditing ? 'Editar cama' : 'Registrar cama'}
    >

      <section className="home-card user-form-card glass">
        {(formError || Object.keys(fieldErrors).length > 0) && (
          <p className="message message-error" role="alert">
            {formError || 'Corrige los errores indicados para continuar.'}
          </p>
        )}
        <form className="user-form" onSubmit={handleSubmit}>
          <label htmlFor="bed-code">Código</label>
          <input
            aria-describedby={fieldErrors.code?.length ? 'bed-code-error' : undefined}
            aria-invalid={Boolean(fieldErrors.code?.length)}
            autoComplete="off"
            id="bed-code"
            name="code"
            onChange={handleChange}
            required
            value={form.code}
          />
          {renderFieldError('code')}

          <label htmlFor="bed-ward">Sala o unidad</label>
          <input
            aria-describedby={fieldErrors.ward?.length ? 'bed-ward-error' : undefined}
            aria-invalid={Boolean(fieldErrors.ward?.length)}
            id="bed-ward"
            name="ward"
            onChange={handleChange}
            required
            value={form.ward}
          />
          {renderFieldError('ward')}

          <label htmlFor="bed-notes">Notas (opcional)</label>
          <textarea
            aria-describedby={fieldErrors.notes?.length ? 'bed-notes-error' : undefined}
            aria-invalid={Boolean(fieldErrors.notes?.length)}
            id="bed-notes"
            name="notes"
            onChange={handleChange}
            rows="4"
            value={form.notes}
          />
          {renderFieldError('notes')}

          <div className="form-actions">
            <Link className="secondary-button button-link" to="/beds/manage">
              Cancelar
            </Link>
            <button
              className="primary-button"
              disabled={submitting}
              type="submit"
            >
              {submitting ? 'Guardando...' : 'Guardar cama'}
            </button>
          </div>
        </form>
      </section>
    </DashboardPage>
  )
}

export default BedFormPage
