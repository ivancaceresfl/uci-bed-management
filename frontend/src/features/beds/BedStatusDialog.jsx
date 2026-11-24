import { useRef, useState } from 'react'
import useDialogKeyboardNavigation from './useDialogKeyboardNavigation.js'

function BedStatusDialog({
  bed,
  statusLabel,
  errorMessage,
  submitting,
  onCancel,
  onConfirm,
}) {
  const [comment, setComment] = useState('')
  const dialogRef = useRef(null)
  useDialogKeyboardNavigation(dialogRef, onCancel, submitting)

  function handleSubmit(event) {
    event.preventDefault()
    onConfirm(comment)
  }

  return (
    <div className="bed-dialog-backdrop">
      <section
        aria-labelledby="bed-dialog-title"
        aria-modal="true"
        className="bed-dialog glass"
        ref={dialogRef}
        role="dialog"
      >
        <h2 id="bed-dialog-title">Confirmar cambio de estado</h2>
        <p>
          ¿Cambiar la cama <strong>{bed.code}</strong> de{' '}
          <strong>{bed.statusLabel}</strong> a <strong>{statusLabel}</strong>?
        </p>

        {errorMessage && (
          <p className="message message-error" role="alert">
            {errorMessage}
          </p>
        )}

        <form className="bed-dialog__form" onSubmit={handleSubmit}>
          <label htmlFor="bed-status-comment">Comentario (opcional)</label>
          <textarea
            autoFocus
            id="bed-status-comment"
            name="comment"
            onChange={(event) => setComment(event.target.value)}
            rows="3"
            value={comment}
          />
          <div className="form-actions">
            <button
              className="secondary-button"
              disabled={submitting}
              onClick={onCancel}
              type="button"
            >
              Cancelar
            </button>
            <button
              className="primary-button"
              disabled={submitting}
              type="submit"
            >
              {submitting ? 'Guardando...' : 'Confirmar cambio'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

export default BedStatusDialog
