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
    timeZone: 'America/La_Paz',
  }).format(date)
}
