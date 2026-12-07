const CLEANING_REASON_LABELS = {
  egreso: 'Egreso',
  otro: 'Otro',
}

export function getCleaningReasonLabel(reason) {
  return CLEANING_REASON_LABELS[reason] ?? reason ?? '—'
}

export function formatHousekeepingDateTime(value) {
  if (!value) {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return new Intl.DateTimeFormat('es-BO', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'America/La_Paz',
  }).format(date)
}

export function formatTaskElapsedTime(createdAt, endedAt, now) {
  const start = new Date(createdAt).getTime()
  const end = endedAt ? new Date(endedAt).getTime() : now
  if (!Number.isFinite(start) || !Number.isFinite(end)) {
    return '—'
  }

  const elapsedSeconds = Math.max(0, Math.floor((end - start) / 1000))
  const days = Math.floor(elapsedSeconds / 86_400)
  const hours = Math.floor((elapsedSeconds % 86_400) / 3600)
  const minutes = Math.floor((elapsedSeconds % 3600) / 60)

  if (days > 0) {
    return `${days} d ${hours} h`
  }
  if (hours > 0) {
    return `${hours} h ${minutes} min`
  }
  return `${minutes} min`
}
