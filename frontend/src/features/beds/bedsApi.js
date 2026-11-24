import api from '../../api/client.js'

function getList(data, resource) {
  const beds = Array.isArray(data)
    ? data
    : Array.isArray(data?.results)
      ? data.results
      : null

  if (!beds) {
    throw new Error(`La respuesta de ${resource} tiene un formato no válido.`)
  }

  return beds
}

export async function getActiveBeds() {
  const { data } = await api.get('/api/beds/', {
    params: { is_active: 'true' },
  })
  return getList(data, 'camas')
}

export async function getBedsForAssignment() {
  const { data } = await api.get('/api/beds/')
  return getList(data, 'camas')
}

export async function getManagedBeds(filter) {
  const params = filter === 'all' ? {} : { is_active: filter }
  const { data } = await api.get('/api/beds/', { params })
  return getList(data, 'camas')
}

export function getBed(id) {
  return api.get(`/api/beds/${id}/`)
}

export function createBed(bed) {
  return api.post('/api/beds/', bed)
}

export function updateBed(id, bed) {
  return api.put(`/api/beds/${id}/`, bed)
}

export function setBedActive(id, active) {
  const action = active ? 'activate' : 'deactivate'
  return api.post(`/api/beds/${id}/${action}/`)
}

export async function getBedHistory(id) {
  const { data } = await api.get(`/api/beds/${id}/history/`)
  return getList(data, 'historial de camas')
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

const BED_FIELDS = new Set(['code', 'ward', 'notes'])

export function getBedValidationErrors(error) {
  const data = error.response?.data
  const fieldErrors = {}
  const generalErrors = []

  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return {
      fieldErrors,
      formError: getBedApiMessage(error, 'No se pudo guardar la cama.'),
    }
  }

  Object.entries(data).forEach(([field, value]) => {
    const messages = messagesFor(value)
    if (BED_FIELDS.has(field)) {
      fieldErrors[field] = messages
    } else {
      generalErrors.push(...messages)
    }
  })

  return {
    fieldErrors,
    formError: generalErrors.join(' ') || '',
  }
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
