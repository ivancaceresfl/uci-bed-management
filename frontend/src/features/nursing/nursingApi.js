import api from '../../api/client.js'

export async function getMedicationChecklist() {
  const { data } = await api.get('/api/nursing/medication-checklist/')
  return data
}
