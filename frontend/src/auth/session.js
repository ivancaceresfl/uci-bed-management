const ACCESS_TOKEN_KEY = 'uci-bed-management.access'
const REFRESH_TOKEN_KEY = 'uci-bed-management.refresh'
export const SESSION_ENDED_EVENT = 'uci-bed-management:session-ended'

export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

export function storeTokens({ access, refresh }) {
  if (!access || !refresh) {
    throw new Error('La respuesta de autenticación no incluye ambos tokens.')
  }

  localStorage.setItem(ACCESS_TOKEN_KEY, access)
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
}

export function setAccessToken(access) {
  localStorage.setItem(ACCESS_TOKEN_KEY, access)
}

export function clearSession() {
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
  window.dispatchEvent(new Event(SESSION_ENDED_EVENT))
}
