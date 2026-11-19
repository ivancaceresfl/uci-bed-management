const userFields = new Set([
  'username',
  'first_name',
  'last_name',
  'email',
  'password',
  'role',
])

function messagesFor(value) {
  if (Array.isArray(value)) {
    return value.flatMap(messagesFor)
  }
  if (typeof value === 'string' || typeof value === 'number') {
    return [String(value)]
  }
  return []
}

export function getApiMessage(error, fallback) {
  const data = error.response?.data
  if (typeof data?.detail === 'string') {
    return data.detail
  }
  if (typeof data === 'string') {
    return data
  }
  return fallback
}

export function getUserValidationErrors(error) {
  const data = error.response?.data
  const fieldErrors = {}
  const generalErrors = []

  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return { fieldErrors, formError: getApiMessage(error, 'No se pudo guardar el usuario.') }
  }

  Object.entries(data).forEach(([field, value]) => {
    const messages = messagesFor(value)
    if (userFields.has(field)) {
      fieldErrors[field] = messages
    } else {
      generalErrors.push(...messages.map((message) => (
        field === 'detail' || field === 'non_field_errors'
          ? message
          : `${field}: ${message}`
      )))
    }
  })

  return {
    fieldErrors,
    formError: generalErrors.join(' ') || '',
  }
}
