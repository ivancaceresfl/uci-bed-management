import api from '../../api/client.js'

export const WAITLIST_READ_ROLES = [
  'administrador',
  'medico',
  'enfermeria',
]

export const WAITLIST_REFRESH_INTERVAL_MS = 15_000

function getList(data) {
  const entries = Array.isArray(data)
    ? data
    : Array.isArray(data?.results)
      ? data.results
      : null

  if (!entries) {
    throw new Error('La respuesta de la lista de espera tiene un formato no válido.')
  }

  return entries
}

export async function getWaitlistEntries(status) {
  const params = status ? { status } : {}
  const { data } = await api.get('/api/waitlist/', { params })
  return getList(data)
}

function messagesFor(value) {
  if (Array.isArray(value)) {
    return value.flatMap(messagesFor)
  }
  if (typeof value === 'string' || typeof value === 'number') {
    return [String(value)]
  }
  if (value && typeof value === 'object') {
    return Object.values(value).flatMap(messagesFor)
  }
  return []
}

export function getWaitlistApiMessage(error, fallback) {
  const data = error.response?.data
  const messages = messagesFor(data)
  if (messages.length) {
    return messages.join(' ')
  }
  return fallback
}
