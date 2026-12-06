import api from '../../api/client.js'

export const WAITLIST_READ_ROLES = [
  'administrador',
  'medico',
  'enfermeria',
]

export const WAITLIST_REFRESH_INTERVAL_MS = 15_000
export const WAITLIST_UPDATED_EVENT = 'uci-bed-management:waitlist-updated'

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

export function createWaitlistEntry(entry) {
  return api.post('/api/waitlist/', entry)
}

export function changeWaitlistSeverity(id, severity) {
  return api.post(`/api/waitlist/${id}/change-severity/`, { severity })
}

export function cancelWaitlistEntry(id, reason) {
  return api.post(`/api/waitlist/${id}/cancel/`, { reason })
}

export function assignWaitlistEntry(id, bedId) {
  return api.post(`/api/waitlist/${id}/assign/`, { bed_id: bedId })
}

export function dischargeWaitlistEntry(id, dischargeReason) {
  return api.post(`/api/waitlist/${id}/discharge/`, {
    discharge_reason: dischargeReason,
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

export function getWaitlistApiMessage(error, fallback) {
  const data = error.response?.data
  const messages = messagesFor(data)
  if (messages.length) {
    return messages.join(' ')
  }
  return fallback
}

const WAITLIST_FIELDS = new Set([
  'full_name',
  'document_number',
  'age',
  'reason',
  'severity',
])

function isDuplicateDocumentMessage(message) {
  return /unique|already exists|duplicate|ya existe|duplicad|únic/i.test(message)
}

export function getWaitlistValidationErrors(error) {
  const data = error.response?.data
  const fieldErrors = {}
  const generalErrors = []

  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return {
      fieldErrors,
      formError: getWaitlistApiMessage(
        error,
        'No se pudo registrar al paciente.',
      ),
    }
  }

  Object.entries(data).forEach(([field, value]) => {
    const messages = messagesFor(value)
    if (field === 'document_number'
      && messages.some(isDuplicateDocumentMessage)) {
      fieldErrors.document_number = [
        'Ya existe una entrada en espera con ese documento.',
      ]
    } else if (WAITLIST_FIELDS.has(field)) {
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
