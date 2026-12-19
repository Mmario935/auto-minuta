import { useEffect, useReducer } from 'react'

import { env } from '@/config/env'

import type { StreamMessage, TranscriptionSegment, TranscriptionStatus } from '../types'

const RECONNECT_DELAY_MS = 1500
const MAX_RECONNECT_ATTEMPTS = 5

type StreamState = {
  segments: TranscriptionSegment[]
  partial: string
  status: TranscriptionStatus | null
  error: string | null
  isConnected: boolean
}

type Action =
  | { type: 'reset' }
  | { type: 'connected' }
  | { type: 'disconnected' }
  | { type: 'message'; message: StreamMessage }
  | { type: 'connection-lost' }

const initialState: StreamState = {
  segments: [],
  partial: '',
  status: null,
  error: null,
  isConnected: false,
}

const reducer = (state: StreamState, action: Action): StreamState => {
  switch (action.type) {
    case 'reset':
      return initialState
    case 'connected':
      return { ...state, isConnected: true, error: null }
    case 'disconnected':
      return { ...state, isConnected: false }
    case 'connection-lost':
      return { ...state, isConnected: false, error: 'Se perdió la conexión con el servidor.' }
    case 'message': {
      const { message } = action
      if (message.type === 'segment') {
        // Al reconectar, el servidor reenvía todos los segmentos: se evitan duplicados por id.
        if (state.segments.some((segment) => segment.id === message.data.id)) return state
        return { ...state, segments: [...state.segments, message.data], partial: '' }
      }
      if (message.type === 'partial') return { ...state, partial: message.data.text }
      if (message.type === 'status') return { ...state, status: message.data.status }
      return { ...state, error: message.data.message }
    }
  }
}

/** Escucha en vivo los segmentos y cambios de estado de una transcripción. */
export const useTranscriptStream = (transcriptionId: string | null) => {
  const [state, dispatch] = useReducer(reducer, initialState)

  useEffect(() => {
    dispatch({ type: 'reset' })
    if (!transcriptionId) return

    let socket: WebSocket | null = null
    let attempts = 0
    let finished = false
    let disposed = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined

    const connect = () => {
      socket = new WebSocket(`${env.WS_URL}/transcriptions/${transcriptionId}/stream`)
      socket.onopen = () => {
        attempts = 0
        dispatch({ type: 'connected' })
      }
      socket.onmessage = (event: MessageEvent<string>) => {
        const message = JSON.parse(event.data) as StreamMessage
        if (message.type === 'status' && message.data.status === 'stopped') finished = true
        dispatch({ type: 'message', message })
      }
      socket.onclose = () => {
        if (disposed) return
        if (finished) {
          dispatch({ type: 'disconnected' })
          return
        }
        if (attempts >= MAX_RECONNECT_ATTEMPTS) {
          dispatch({ type: 'connection-lost' })
          return
        }
        attempts += 1
        dispatch({ type: 'disconnected' })
        retryTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }

    connect()
    return () => {
      disposed = true
      clearTimeout(retryTimer)
      socket?.close()
    }
  }, [transcriptionId])

  return state
}
