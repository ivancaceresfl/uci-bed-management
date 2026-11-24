const SEVERITY_LABELS = {
  critico: 'Crítico',
  urgente: 'Urgente',
  estable: 'Estable',
}

export function getSeverityLabel(severity) {
  return SEVERITY_LABELS[severity] || 'Gravedad no informada'
}

export function getSeverityClass(severity) {
  if (severity === 'critico' || severity === 'urgente' || severity === 'estable') {
    return `waitlist-severity--${severity}`
  }
  return 'waitlist-severity--unknown'
}

export function getWaitTimeLabel(entry, now) {
  if (Number.isFinite(entry.waiting_time_seconds)) {
    return formatDuration(entry.waiting_time_seconds)
  }

  if (typeof entry.created_at !== 'string') {
    return 'No disponible'
  }

  const startTime = Date.parse(entry.created_at)
  if (!Number.isFinite(startTime)) {
    return 'No disponible'
  }

  const terminalTime = entry.status === 'asignado'
    ? Date.parse(entry.assigned_at || entry.updated_at || '')
    : entry.status === 'cancelado'
      ? Date.parse(entry.updated_at || '')
      : now
  const endTime = Number.isFinite(terminalTime) ? terminalTime : now
  const elapsedSeconds = Math.max(0, Math.floor((endTime - startTime) / 1000))

  return formatDuration(elapsedSeconds)
}

function formatDuration(seconds) {
  const totalMinutes = Math.floor(Math.max(0, seconds) / 60)
  if (totalMinutes < 1) {
    return 'Menos de 1 min'
  }
  if (totalMinutes < 60) {
    return `${totalMinutes} min`
  }

  const hours = Math.floor(totalMinutes / 60)
  const remainingMinutes = totalMinutes % 60
  return remainingMinutes === 0
    ? `${hours} h`
    : `${hours} h ${remainingMinutes} min`
}
