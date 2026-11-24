import { useEffect } from 'react'

function useDialogKeyboardNavigation(dialogRef, onCancel, disabled) {
  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) {
      return undefined
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        event.preventDefault()
        if (!disabled) {
          onCancel()
        }
        return
      }

      if (event.key !== 'Tab') {
        return
      }

      const focusableElements = dialog.querySelectorAll(
        'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])',
      )
      const firstElement = focusableElements[0]
      const lastElement = focusableElements[focusableElements.length - 1]

      if (!firstElement) {
        event.preventDefault()
      } else if (event.shiftKey && document.activeElement === firstElement) {
        event.preventDefault()
        lastElement.focus()
      } else if (!event.shiftKey && document.activeElement === lastElement) {
        event.preventDefault()
        firstElement.focus()
      }
    }

    dialog.addEventListener('keydown', handleKeyDown)
    return () => dialog.removeEventListener('keydown', handleKeyDown)
  }, [dialogRef, onCancel, disabled])
}

export default useDialogKeyboardNavigation
