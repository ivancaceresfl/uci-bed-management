import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  createBed,
  getBed,
  getBedApiMessage,
  getBedValidationErrors,
  updateBed,
} from './bedsApi.js'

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
      <main className="page-status" aria-live="polite">
        Cargando cama...
      </main>
    )
  }

  if (loadError) {
    return (
      <main className="home-page">
        <p className="message message-error" role="alert">{loadError}</p>
        <Link className="table-link" to="/beds/manage">
          Volver a administración de camas
        </Link>
      </main>
    )
  }

  return (
    <main className="home-page">
      <header className="home-header">
        <div>
          <p className="eyebrow">Gestión operativa UCI</p>
          <h1>{isEditing ? 'Editar cama' : 'Registrar cama'}</h1>
        </div>
        <Link className="secondary-button button-link" to="/beds/manage">
          Volver a camas
        </Link>
      </header>

      <section className="user-card user-form-card">
        {formError && (
          <p className="message message-error" role="alert">{formError}</p>
        )}
        <form className="user-form" onSubmit={handleSubmit}>
          <label htmlFor="bed-code">Código</label>
          <input
            aria-describedby={fieldErrors.code?.length ? 'bed-code-error' : undefined}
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
    </main>
  )
}

export default BedFormPage
