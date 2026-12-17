const REFRESH_TOPICS = new Set([
  'beds',
  'waitlist',
  'clinical',
  'tasks',
  'lab',
])

const refreshSubscribers = new Map()

export function isRefreshTopic(topic) {
  return REFRESH_TOPICS.has(topic)
}

export function subscribeToRefresh(topic, callback) {
  if (!REFRESH_TOPICS.has(topic) || typeof callback !== 'function') {
    throw new TypeError('Se requiere un tema de actualización y una función válida.')
  }

  const subscribers = refreshSubscribers.get(topic) ?? new Set()
  subscribers.add(callback)
  refreshSubscribers.set(topic, subscribers)

  return () => {
    subscribers.delete(callback)
    if (subscribers.size === 0) {
      refreshSubscribers.delete(topic)
    }
  }
}

export function publishRefresh(topic) {
  for (const callback of refreshSubscribers.get(topic) ?? []) {
    try {
      callback()
    } catch {
      continue
    }
  }
}
