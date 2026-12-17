import api from '../../api/client.js'

export async function fetchNotifications() {
  const { data } = await api.get('/api/notifications/')
  return data
}

export async function requestWebSocketTicket() {
  const { data } = await api.post('/api/notifications/ws-ticket/', {})
  return data
}

export async function markNotificationRead(notificationId) {
  return api.post(`/api/notifications/${notificationId}/read/`, {})
}

export async function markAllNotificationsRead() {
  return api.post('/api/notifications/read-all/', {})
}
