export const BED_STATUS_LABELS = {
  disponible: 'Disponible',
  ocupada: 'Ocupada',
  en_limpieza: 'En limpieza',
  en_mantenimiento: 'En mantenimiento',
  reservada: 'Reservada',
}

export function getBedStatusLabel(status) {
  return BED_STATUS_LABELS[status] || status.replaceAll('_', ' ')
}
