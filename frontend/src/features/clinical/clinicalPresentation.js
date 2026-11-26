export const CLINICAL_ROUTES = [
  { value: 'oral', label: 'Oral' },
  { value: 'intravenosa', label: 'Intravenosa' },
  { value: 'intramuscular', label: 'Intramuscular' },
  { value: 'subcutanea', label: 'Subcutánea' },
  { value: 'sublingual', label: 'Sublingual' },
  { value: 'inhalatoria', label: 'Inhalatoria' },
  { value: 'enteral', label: 'Enteral (por sonda)' },
  { value: 'topica', label: 'Tópica' },
  { value: 'rectal', label: 'Rectal' },
]

export const LAB_EXAMS = [
  { value: 'hemograma', label: 'Hemograma' },
  { value: 'glucosa', label: 'Glucosa' },
  { value: 'urea_creatinina', label: 'Urea y creatinina' },
  { value: 'electrolitos', label: 'Electrolitos' },
  { value: 'gases_arteriales', label: 'Gases arteriales' },
  { value: 'lactato', label: 'Lactato' },
  { value: 'perfil_hepatico', label: 'Perfil hepático' },
  { value: 'pcr', label: 'PCR' },
  { value: 'coagulacion', label: 'Coagulación' },
  { value: 'troponina', label: 'Troponina' },
  { value: 'hemocultivo', label: 'Hemocultivo' },
  { value: 'urocultivo', label: 'Urocultivo' },
  { value: 'orina', label: 'Orina' },
  { value: 'grupo_sanguineo', label: 'Grupo sanguíneo' },
]

const ORDER_STATUS_LABELS = {
  activa: 'Activa',
  suspendida: 'Suspendida',
}

const LAB_STATUS_LABELS = {
  pendiente: 'Pendiente',
  muestra_tomada: 'Muestra tomada',
  completada: 'Completada',
  cancelada: 'Cancelada',
}

const PRIORITY_LABELS = {
  rutina: 'Rutina',
  urgente: 'Urgente',
}

function getOptionLabel(options, value) {
  return options.find((option) => option.value === value)?.label ?? value ?? '—'
}

export function getRouteLabel(value) {
  return getOptionLabel(CLINICAL_ROUTES, value)
}

export function getExamLabel(exam) {
  return getOptionLabel(LAB_EXAMS, exam)
}

export function getOrderStatusLabel(status) {
  return ORDER_STATUS_LABELS[status] ?? status ?? '—'
}

export function getLabStatusLabel(status) {
  return LAB_STATUS_LABELS[status] ?? status ?? '—'
}

export function getPriorityLabel(priority) {
  return PRIORITY_LABELS[priority] ?? priority ?? '—'
}

export function formatClinicalDate(value) {
  if (!value) {
    return '—'
  }
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? String(value)
    : new Intl.DateTimeFormat('es', {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(date)
}
