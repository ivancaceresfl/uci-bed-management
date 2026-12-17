import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import { useAuth } from '../../auth/useAuth.js'
import { SESSION_ENDED_EVENT } from '../../auth/session.js'
import api from '../../api/client.js'
import { NotificationsContext } from './notificationsContext.js'
import { isRefreshTopic, publishRefresh } from './notificationsSocket.js'
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  requestWebSocketTicket,
} from './notificationsApi.js'

const NOTIFICATION_FIELDS = [
  'bed_code',
  'bed_id',
  'created_at',
  'destination',
  'event_type',
  'id',
  'is_read',
  'message',
]
const INITIAL_DATA = {
  items: [],
  unreadCount: 0,
  userId: null,
}

function isNotification(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    return false
  }

  const keys = Object.keys(value).sort()
  if (
    keys.length !== NOTIFICATION_FIELDS.length
    || keys.some((key, index) => key !== NOTIFICATION_FIELDS[index])
  ) {
    return false
  }

  return Number.isInteger(value.id)
    && typeof value.event_type === 'string'
    && typeof value.message === 'string'
    && (value.bed_id === null || Number.isInteger(value.bed_id))
    && (value.bed_code === null || typeof value.bed_code === 'string')
    && typeof value.destination === 'string'
    && typeof value.created_at === 'string'
    && typeof value.is_read === 'boolean'
}

function notificationErrorMessage(error, fallback) {
  const detail = error?.response?.data?.detail
  return typeof detail === 'string' ? detail : fallback
}

function sortNotifications(items) {
  return items.sort((left, right) => (
    new Date(right.created_at).getTime() - new Date(left.created_at).getTime()
    || right.id - left.id
  ))
}

function webSocketUrl(ticket) {
  const baseUrl = import.meta.env.VITE_API_URL || api.defaults.baseURL
  const url = new URL('/ws/notifications/', new URL(baseUrl, window.location.href))
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('ticket', ticket)
  return url.toString()
}

export function NotificationsProvider({ children }) {
  const { user } = useAuth()
  const userId = user?.id
  const userRole = user?.role
  const [data, setData] = useState(INITIAL_DATA)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [connectionState, setConnectionState] = useState({
    status: 'offline',
    userId: null,
    userRole: null,
    retryVersion: 0,
  })
  const [announcement, setAnnouncement] = useState(null)
  const [retryVersion, setRetryVersion] = useState(0)
  const dataRef = useRef(INITIAL_DATA)
  const seenIdsRef = useRef(new Set())
  const revisionRef = useRef(0)
  const fetchSequenceRef = useRef(0)
  const sessionEpochRef = useRef(0)
  const announcementSequenceRef = useRef(0)

  const connectionStatus = userId == null
    ? 'offline'
    : connectionState.userId === userId
      && connectionState.userRole === userRole
      && connectionState.retryVersion === retryVersion
      ? connectionState.status
      : 'reconnecting'

  const setConnectionStatus = useCallback((status, forUserId) => {
    setConnectionState({
      status,
      userId: forUserId,
      userRole,
      retryVersion,
    })
  }, [retryVersion, userRole])

  const updateData = useCallback((nextData) => {
    const ownedData = { ...nextData, userId }
    dataRef.current = ownedData
    setData(ownedData)
  }, [userId])

  const refresh = useCallback(async () => {
    const sessionEpoch = sessionEpochRef.current
    const fetchSequence = fetchSequenceRef.current + 1
    fetchSequenceRef.current = fetchSequence
    const requestRevision = revisionRef.current
    const currentData = dataRef.current.userId === userId
      ? dataRef.current
      : INITIAL_DATA
    setLoading(currentData.items.length === 0)
    setError('')

    try {
      const response = await fetchNotifications()
      if (
        sessionEpochRef.current !== sessionEpoch
        || fetchSequenceRef.current !== fetchSequence
      ) {
        return
      }
      if (
        !Array.isArray(response?.results)
        || !Number.isInteger(response?.unread_count)
      ) {
        throw new Error('Respuesta de notificaciones no válida.')
      }

      const received = response.results.filter(isNotification)
      const latestData = dataRef.current.userId === userId
        ? dataRef.current
        : INITIAL_DATA
      const mergedById = new Map(
        latestData.items.map((item) => [item.id, item]),
      )

      for (const item of received) {
        const current = mergedById.get(item.id)
        mergedById.set(item.id, {
          ...item,
          is_read: Boolean(current?.is_read || item.is_read),
        })
        seenIdsRef.current.add(item.id)
      }

      const items = sortNotifications([...mergedById.values()]).slice(0, 50)
      const unreadCount = revisionRef.current === requestRevision
        ? response.unread_count
        : latestData.unreadCount

      updateData({ items, unreadCount })
    } catch (requestError) {
      if (
        sessionEpochRef.current === sessionEpoch
        && fetchSequenceRef.current === fetchSequence
      ) {
        setError(
          notificationErrorMessage(
            requestError,
            'No se pudieron cargar las notificaciones.',
          ),
        )
      }
    } finally {
      if (
        sessionEpochRef.current === sessionEpoch
        && fetchSequenceRef.current === fetchSequence
      ) {
        setLoading(false)
      }
    }
  }, [updateData, userId])

  const receiveNotification = useCallback((notification) => {
    if (!isNotification(notification)) {
      return
    }

    const currentData = dataRef.current.userId === userId
      ? dataRef.current
      : INITIAL_DATA
    const currentItem = currentData.items.find(
      (item) => item.id === notification.id,
    )
    const wasSeen = seenIdsRef.current.has(notification.id)
    const nextItem = {
      ...notification,
      is_read: Boolean(currentItem?.is_read || notification.is_read),
    }
    const byId = new Map(currentData.items.map((item) => [item.id, item]))
    byId.set(notification.id, nextItem)
    seenIdsRef.current.add(notification.id)
    revisionRef.current += 1

    updateData({
      items: sortNotifications([...byId.values()]).slice(0, 50),
      unreadCount: currentData.unreadCount
        + (!wasSeen && !notification.is_read ? 1 : 0),
    })

    if (!wasSeen && !notification.is_read) {
      announcementSequenceRef.current += 1
      setAnnouncement({
        id: announcementSequenceRef.current,
        message: notification.message,
      })
    }
  }, [updateData, userId])

  const receiveWebSocketMessage = useCallback((event) => {
    let message
    try {
      message = JSON.parse(event.data)
    } catch {
      return
    }

    if (
      !message
      || typeof message !== 'object'
      || Array.isArray(message)
    ) {
      return
    }

    if (
      message.type === 'notification'
      && Object.keys(message).length === 2
      && Object.hasOwn(message, 'notification')
    ) {
      receiveNotification(message.notification)
      return
    }

    if (
      message.type === 'refresh'
      && Object.keys(message).length === 2
      && Object.hasOwn(message, 'topic')
      && isRefreshTopic(message.topic)
    ) {
      publishRefresh(message.topic)
    }
  }, [receiveNotification])

  const markRead = useCallback(async (notificationId) => {
    const sessionEpoch = sessionEpochRef.current
    await markNotificationRead(notificationId)
    if (sessionEpochRef.current !== sessionEpoch) {
      return
    }
    const currentData = dataRef.current.userId === userId
      ? dataRef.current
      : INITIAL_DATA
    const currentItem = currentData.items.find(
      (item) => item.id === notificationId,
    )
    if (!currentItem || currentItem.is_read) {
      return
    }

    revisionRef.current += 1
    updateData({
      items: currentData.items.map((item) => (
        item.id === notificationId ? { ...item, is_read: true } : item
      )),
      unreadCount: Math.max(0, currentData.unreadCount - 1),
    })
  }, [updateData, userId])

  const markAllRead = useCallback(async () => {
    const sessionEpoch = sessionEpochRef.current
    const { data: response } = await markAllNotificationsRead()
    if (sessionEpochRef.current !== sessionEpoch) {
      return
    }
    const markedRead = Number.isInteger(response?.marked_read)
      ? response.marked_read
      : 0
    const currentData = dataRef.current.userId === userId
      ? dataRef.current
      : INITIAL_DATA
    revisionRef.current += 1
    updateData({
      items: currentData.items.map((item) => ({ ...item, is_read: true })),
      unreadCount: Math.max(0, currentData.unreadCount - markedRead),
    })
  }, [updateData, userId])

  const retryConnection = useCallback(() => {
    setRetryVersion((version) => version + 1)
  }, [])

  useEffect(() => {
    const resetSessionState = () => {
      dataRef.current = INITIAL_DATA
      setData(INITIAL_DATA)
      seenIdsRef.current.clear()
      revisionRef.current = 0
      sessionEpochRef.current += 1
      fetchSequenceRef.current += 1
      setLoading(false)
      setError('')
      setAnnouncement(null)
      setConnectionStatus('offline', null)
    }

    window.addEventListener(SESSION_ENDED_EVENT, resetSessionState)
    return () => {
      window.removeEventListener(SESSION_ENDED_EVENT, resetSessionState)
    }
  }, [setConnectionStatus])

  useEffect(() => {
    let active = true
    let reconnectTimer = null
    let socket = null
    let attempt = 0
    let authenticationFailures = 0

    if (userId == null) {
      seenIdsRef.current.clear()
      revisionRef.current = 0
      sessionEpochRef.current += 1
      fetchSequenceRef.current += 1
      return undefined
    }

    if (dataRef.current.userId !== userId) {
      seenIdsRef.current.clear()
      revisionRef.current = 0
      sessionEpochRef.current += 1
    }
    const sessionEpoch = sessionEpochRef.current
    void refresh()

    const scheduleReconnect = () => {
      const baseDelay = Math.min(30000, 1000 * (2 ** attempt))
      const jitter = Math.random() * Math.min(1500, baseDelay * 0.2)
      const delay = Math.min(30000, Math.round(baseDelay + jitter))
      attempt += 1
      setConnectionStatus('reconnecting', userId)
      reconnectTimer = window.setTimeout(connect, delay)
    }

    const handleConnectionFailure = (statusCode) => {
      if (statusCode === 401 || statusCode === 403) {
        authenticationFailures += 1
        if (authenticationFailures >= 3) {
          setConnectionStatus('offline', userId)
          return
        }
      }
      scheduleReconnect()
    }

    const connect = async () => {
      if (!active) {
        return
      }

      try {
        const ticketResponse = await requestWebSocketTicket()
        if (!active) {
          return
        }
        if (typeof ticketResponse?.ticket !== 'string' || !ticketResponse.ticket) {
          throw new Error('No se recibió un ticket WebSocket válido.')
        }

        socket = new WebSocket(webSocketUrl(ticketResponse.ticket))
        const currentSocket = socket
        currentSocket.onopen = () => {
          if (!active) {
            return
          }
          attempt = 0
          authenticationFailures = 0
          setConnectionStatus('live', userId)
          void refresh()
        }
        currentSocket.onmessage = (event) => {
          if (active && sessionEpochRef.current === sessionEpoch) {
            receiveWebSocketMessage(event)
          }
        }
        currentSocket.onerror = () => {}
        currentSocket.onclose = (closeEvent) => {
          if (!active) {
            return
          }
          if (closeEvent.code === 4401 || closeEvent.code === 4403) {
            authenticationFailures += 1
            if (authenticationFailures >= 3) {
              setConnectionStatus('offline', userId)
              return
            }
          }
          scheduleReconnect()
        }
      } catch (requestError) {
        if (!active) {
          return
        }
        handleConnectionFailure(requestError?.response?.status)
      }
    }

    void connect()

    return () => {
      active = false
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer)
      }
      if (socket) {
        socket.onopen = null
        socket.onmessage = null
        socket.onerror = null
        socket.onclose = null
        socket.close()
      }
    }
  }, [
    receiveWebSocketMessage,
    refresh,
    retryVersion,
    setConnectionStatus,
    userId,
    userRole,
  ])

  const visibleData = data.userId === userId ? data : INITIAL_DATA
  const value = useMemo(
    () => ({
      items: visibleData.items,
      unreadCount: visibleData.unreadCount,
      announcement,
      connectionStatus,
      error,
      loading,
      markAllRead,
      markRead,
      refresh,
      retryConnection,
    }),
    [
      announcement,
      connectionStatus,
      error,
      loading,
      markAllRead,
      markRead,
      refresh,
      retryConnection,
      visibleData,
    ],
  )

  return (
    <NotificationsContext.Provider value={value}>
      {children}
      <div aria-live="polite" className="visually-hidden" role="status">
        {announcement && (
          <span key={announcement.id}>{announcement.message}</span>
        )}
      </div>
    </NotificationsContext.Provider>
  )
}
