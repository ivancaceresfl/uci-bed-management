import api from '../../api/client.js'

function getTaskList(data) {
  const tasks = Array.isArray(data)
    ? data
    : Array.isArray(data?.results)
      ? data.results
      : null

  if (!tasks) {
    throw new Error('La respuesta de la bandeja de tareas tiene un formato no válido.')
  }

  return tasks
}

export async function getBedTasks({ status } = {}) {
  const params = status ? { status } : {}
  const { data } = await api.get('/api/housekeeping/tasks/', { params })
  return getTaskList(data)
}

export function startBedTask(taskId) {
  return api.post(`/api/housekeeping/tasks/${taskId}/start/`, {})
}

export function finishBedTask(taskId, requiresMaintenance) {
  return api.post(`/api/housekeeping/tasks/${taskId}/finish/`, {
    requires_maintenance: requiresMaintenance,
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

export function getHousekeepingApiMessage(error, fallback) {
  const messages = messagesFor(error.response?.data)
  return messages.length ? messages.join(' ') : fallback
}
