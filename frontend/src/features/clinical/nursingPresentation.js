export const NURSING_TIME_ZONE = 'America/La_Paz'

export const DOSE_STATUS_PRESENTATION = [
  {
    value: 'pendiente',
    label: 'Pendiente',
    className: 'dose-pill--pending',
  },
  {
    value: 'atrasada',
    label: 'Atrasada',
    className: 'dose-pill--overdue',
  },
  {
    value: 'administrada_a_tiempo',
    label: 'Administrada a tiempo',
    className: 'dose-pill--on-time',
  },
  {
    value: 'administrada_con_retraso',
    label: 'Administrada con retraso',
    className: 'dose-pill--late',
  },
  {
    value: 'omitida',
    label: 'Omitida',
    className: 'dose-pill--omitted',
  },
]

const MEDICATION_SHIFT_LABELS = {
  manana: 'Mañana',
  tarde: 'Tarde',
  noche: 'Noche',
}

export function getDoseStatusPresentation(status) {
  return DOSE_STATUS_PRESENTATION.find((item) => item.value === status) ?? {
    value: status,
    label: status ?? '—',
    className: 'dose-pill--unknown',
  }
}

export function getMedicationShiftLabel(shift) {
  return MEDICATION_SHIFT_LABELS[shift] ?? shift ?? '—'
}

export function getAdministrationStatusLabel(status) {
  const labels = {
    administrada: 'Administrada',
    omitida: 'Omitida',
  }
  return labels[status] ?? status ?? '—'
}

export function formatChecklistTime(value) {
  if (value === undefined || value === null || value === '') {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return new Intl.DateTimeFormat('es-BO', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: NURSING_TIME_ZONE,
  }).format(date)
}

export function formatChecklistDateTime(value) {
  if (value === undefined || value === null || value === '') {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return new Intl.DateTimeFormat('es-BO', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: NURSING_TIME_ZONE,
  }).format(date)
}

export const VITAL_SIGN_FIELDS = [
  {
    name: 'systolic',
    label: 'Presión sistólica',
    unit: 'mmHg',
    min: 50,
    max: 260,
    step: 1,
    decimalPlaces: 0,
  },
  {
    name: 'diastolic',
    label: 'Presión diastólica',
    unit: 'mmHg',
    min: 30,
    max: 160,
    step: 1,
    decimalPlaces: 0,
  },
  {
    name: 'heart_rate',
    label: 'Frecuencia cardíaca',
    unit: 'lpm',
    min: 20,
    max: 250,
    step: 1,
    decimalPlaces: 0,
  },
  {
    name: 'respiratory_rate',
    label: 'Frecuencia respiratoria',
    unit: 'rpm',
    min: 4,
    max: 80,
    step: 1,
    decimalPlaces: 0,
  },
  {
    name: 'oxygen_saturation',
    label: 'Saturación de oxígeno',
    unit: '%',
    min: 50,
    max: 100,
    step: 1,
    decimalPlaces: 0,
  },
  {
    name: 'temperature_c',
    label: 'Temperatura',
    unit: '°C',
    min: 30,
    max: 43,
    step: 0.1,
    decimalPlaces: 1,
  },
]

export function validateVitalSigns(values) {
  const fieldErrors = {}
  const parsedValues = {}

  VITAL_SIGN_FIELDS.forEach((field) => {
    const rawValue = values[field.name]
    const value = typeof rawValue === 'string' ? rawValue.trim() : String(rawValue ?? '')
    const numericPattern = field.decimalPlaces === 0
      ? /^\d+$/
      : /^\d+(?:\.\d)?$/

    if (!value) {
      fieldErrors[field.name] = ['Este campo es obligatorio.']
      return
    }

    if (!numericPattern.test(value)) {
      fieldErrors[field.name] = [
        field.decimalPlaces === 0
          ? 'Ingresa un número entero válido.'
          : 'Ingresa un número válido con hasta un decimal.',
      ]
      return
    }

    const numericValue = Number(value)
    if (numericValue < field.min || numericValue > field.max) {
      fieldErrors[field.name] = [
        `El valor debe estar entre ${field.min} y ${field.max} ${field.unit}.`,
      ]
      return
    }

    parsedValues[field.name] = numericValue
  })

  if (
    parsedValues.diastolic !== undefined
    && parsedValues.systolic !== undefined
    && parsedValues.diastolic >= parsedValues.systolic
  ) {
    fieldErrors.diastolic = [
      'La presión diastólica debe ser menor que la sistólica.',
    ]
  }

  return fieldErrors
}

export function formatVitalDate(value) {
  if (value === undefined || value === null || value === '') {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return new Intl.DateTimeFormat('es-BO', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: NURSING_TIME_ZONE,
  }).format(date)
}
