import api from '../../api/client.js'

export async function getActiveBeds() {
  const { data } = await api.get('/api/beds/', {
    params: { is_active: 'true' },
  })
  const beds = Array.isArray(data)
    ? data
    : Array.isArray(data?.results)
      ? data.results
      : null

  if (!beds) {
    throw new Error('La respuesta de camas tiene un formato no válido.')
  }

  return beds
}

export function changeBedStatus(id, toStatus, comment) {
  return api.post(`/api/beds/${id}/change-status/`, {
    to_status: toStatus,
    comment,
  })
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

export function getBedApiMessage(error, fallback) {
  const data = error.response?.data
  if (typeof data === 'string') {
    return data
  }
  if (data && typeof data === 'object') {
    const messages = messagesFor(data)
    if (messages.length) {
      return messages.join(' ')
    }
  }
  return fallback
}
