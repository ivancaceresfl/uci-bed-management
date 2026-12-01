import api from '../../api/client.js'

export async function getClinicalBed(bedId) {
  const { data } = await api.get(`/api/clinical/beds/${bedId}/`)
  return data
}

export async function getNursingBed(bedId) {
  const { data } = await api.get(`/api/nursing/beds/${bedId}/`)
  return data
}

export async function createVitalSigns(vitalSigns) {
  const { data } = await api.post('/api/nursing/vitals/', vitalSigns)
  return data
}

export async function createMedicationOrder(order) {
  const { data } = await api.post('/api/clinical/orders/', order)
  return data
}

export async function suspendMedicationOrder(orderId, reason) {
  const { data } = await api.post(
    `/api/clinical/orders/${orderId}/suspend/`,
    { reason },
  )
  return data
}

export async function createLabRequest(request) {
  const { data } = await api.post('/api/lab/requests/', request)
  return data
}

export async function getLabTray() {
  const { data } = await api.get('/api/lab/tray/')
  const requests = Array.isArray(data)
    ? data
    : Array.isArray(data?.results)
      ? data.results
      : null
  if (!requests) {
    throw new Error('La respuesta de la bandeja de laboratorio tiene un formato no válido.')
  }
  return requests
}

export function takeLabSample(requestId) {
  return api.post(`/api/lab/requests/${requestId}/take-sample/`)
}

export function recordLabResult(requestId, resultText) {
  return api.post(`/api/lab/requests/${requestId}/result/`, {
    result_text: resultText,
  })
}

export async function cancelLabRequest(requestId, reason) {
  const { data } = await api.post(
    `/api/lab/requests/${requestId}/cancel/`,
    { reason },
  )
  return data
}

export async function markLabResultSeen(requestId) {
  const { data } = await api.post(
    `/api/lab/requests/${requestId}/mark-seen/`,
  )
  return data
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

export function getClinicalApiMessage(error, fallback) {
  const messages = messagesFor(error.response?.data)
  return messages.length ? messages.join(' ') : fallback
}

const CLINICAL_FIELDS = new Set([
  'drug',
  'dose',
  'route',
  'frequency_hours',
  'start_at',
  'exam',
  'priority',
  'notes',
  'reason',
  'result_text',
  'entry_id',
  'systolic',
  'diastolic',
  'heart_rate',
  'respiratory_rate',
  'oxygen_saturation',
  'temperature_c',
])

export function getClinicalValidationErrors(error) {
  const data = error.response?.data
  const fieldErrors = {}
  const generalErrors = []

  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return {
      fieldErrors,
      formError: getClinicalApiMessage(error, 'No se pudo completar la acción.'),
    }
  }

  Object.entries(data).forEach(([field, value]) => {
    const messages = messagesFor(value)
    if (field === 'drug'
      && messages.some((message) => /duplicad|ya existe.*indicaci/i.test(message))) {
      fieldErrors.drug = [
        'Ya existe una indicación activa con ese fármaco y vía para este paciente.',
      ]
    } else if (CLINICAL_FIELDS.has(field)) {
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
