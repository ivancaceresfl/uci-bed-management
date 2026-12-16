import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
} from 'react'
import { subscribeToRefresh } from './notificationsSocket.js'
import { useNotifications } from './notificationsContext.js'

const SIGNAL_DEBOUNCE_MS = 300

function mergePendingTopics(current, incoming) {
  if (current === null || incoming === null) {
    return null
  }
  return [...new Set([...current, ...incoming])]
}

export default function useSignalRefresh({
  topics,
  userId,
  userRole,
  refresh,
  paused = false,
}) {
  const { connectionStatus } = useNotifications()
  const refreshRef = useRef(refresh)
  const pausedRef = useRef(paused)
  const inFlightRef = useRef(false)
  const pendingTopicsRef = useRef(undefined)
  const previousConnectionStatusRef = useRef(connectionStatus)
  const refreshGenerationRef = useRef(0)

  useLayoutEffect(() => {
    refreshRef.current = refresh
    refreshGenerationRef.current += 1
    return () => {
      refreshGenerationRef.current += 1
      pendingTopicsRef.current = undefined
    }
  }, [refresh, userId, userRole])

  const requestRefresh = useCallback(function refreshRequest(requestedTopics = null) {
    if (pausedRef.current || inFlightRef.current) {
      pendingTopicsRef.current = pendingTopicsRef.current === undefined
        ? requestedTopics
        : mergePendingTopics(pendingTopicsRef.current, requestedTopics)
      return Promise.resolve()
    }

    inFlightRef.current = true
    const requestGeneration = refreshGenerationRef.current
    return Promise.resolve()
      .then(() => refreshRef.current({
        topics: requestedTopics,
        isCurrent: () => requestGeneration === refreshGenerationRef.current,
      }))
      .finally(() => {
        inFlightRef.current = false
        if (pendingTopicsRef.current !== undefined && !pausedRef.current) {
          const pendingTopics = pendingTopicsRef.current
          pendingTopicsRef.current = undefined
          void refreshRequest(pendingTopics)
        }
      })
  }, [])

  const topicsKey = topics.join('|')

  useEffect(() => {
    if (userId === undefined || userId === null || !userRole) {
      return undefined
    }

    let signalTimer = null
    const signalTopics = new Set()
    const handleSignal = (topic) => {
      signalTopics.add(topic)
      if (signalTimer !== null) {
        window.clearTimeout(signalTimer)
      }
      signalTimer = window.setTimeout(() => {
        signalTimer = null
        const receivedTopics = [...signalTopics]
        signalTopics.clear()
        void requestRefresh(receivedTopics)
      }, SIGNAL_DEBOUNCE_MS)
    }

    const unsubscribe = topicsKey
      ? topicsKey.split('|').map((topic) => (
        subscribeToRefresh(topic, () => handleSignal(topic))
      ))
      : []

    return () => {
      unsubscribe.forEach((removeSubscription) => removeSubscription())
      if (signalTimer !== null) {
        window.clearTimeout(signalTimer)
      }
      signalTopics.clear()
    }
  }, [requestRefresh, topicsKey, userId, userRole])

  useEffect(() => {
    if (previousConnectionStatusRef.current !== 'live'
      && connectionStatus === 'live') {
      void requestRefresh()
    }
    previousConnectionStatusRef.current = connectionStatus
  }, [connectionStatus, requestRefresh])

  useEffect(() => {
    pausedRef.current = paused
    if (paused && inFlightRef.current) {
      pendingTopicsRef.current = mergePendingTopics(
        pendingTopicsRef.current === undefined
          ? null
          : pendingTopicsRef.current,
        null,
      )
    }
    if (!paused && pendingTopicsRef.current !== undefined
      && !inFlightRef.current) {
      const pendingTopics = pendingTopicsRef.current
      pendingTopicsRef.current = undefined
      void requestRefresh(pendingTopics)
    }
    return () => {
      pausedRef.current = true
    }
  }, [paused, requestRefresh])

  return requestRefresh
}
