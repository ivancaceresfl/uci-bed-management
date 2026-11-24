export const BED_STATUS_LABELS = {
  ocupada: 'Ocupada',
  disponible: 'Libre',
  en_limpieza: 'Limpieza',
  reservada: 'Reservada',
  en_mantenimiento: 'Mantenimiento',
}

export const BED_STATUS_COLORS = {
  ocupada: '#60A5FA',
  disponible: '#34D399',
  en_limpieza: '#FBBF24',
  reservada: '#A78BFA',
  en_mantenimiento: '#F87171',
}

export function getBedStatusLabel(status) {
  if (BED_STATUS_LABELS[status]) {
    return BED_STATUS_LABELS[status]
  }
  return typeof status === 'string'
    ? status.replaceAll('_', ' ')
    : 'Estado desconocido'
}

export function getBedStatusColor(status) {
  return BED_STATUS_COLORS[status] || 'var(--text-secondary)'
}
