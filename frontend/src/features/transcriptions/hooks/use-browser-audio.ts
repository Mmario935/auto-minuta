import { useCallback, useEffect, useRef, useState } from 'react'

import { env } from '@/config/env'

import processorUrl from './pcm-processor?worker&url'

const SAMPLE_RATE = 16_000 // lo que espera Whisper: el navegador remuestrea

// TypeScript aún no conoce systemAudio: sin él, Chrome no ofrece compartir el audio del sistema.
type DisplayAudioOptions = DisplayMediaStreamOptions & { systemAudio?: 'include' | 'exclude' }

const DISPLAY_OPTIONS: DisplayAudioOptions = {
  video: true, // obligatorio para getDisplayMedia: se descarta apenas empieza
  audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
  systemAudio: 'include',
}
const MICROPHONE_OPTIONS: MediaStreamConstraints = {
  audio: { echoCancellation: true, noiseSuppression: true },
}

type Capture = {
  streams: MediaStream[]
  context: AudioContext
  node: AudioWorkletNode
  socket: WebSocket | null
}

const toCaptureError = (error: unknown): Error => {
  if (error instanceof DOMException && error.name === 'NotAllowedError') {
    return new Error('Se canceló o no se permitió la captura del audio.')
  }
  return error instanceof Error ? error : new Error('No se pudo capturar el audio.')
}

const stopTracks = (streams: MediaStream[]) =>
  streams.forEach((stream) => stream.getTracks().forEach((track) => track.stop()))

/** Modo browser: captura el audio del sistema (y el micrófono) y lo envía al backend. */
export const useBrowserAudio = () => {
  const captureRef = useRef<Capture | null>(null)
  const [isCapturing, setIsCapturing] = useState(false)

  const stop = useCallback(() => {
    const capture = captureRef.current
    captureRef.current = null
    setIsCapturing(false)
    if (!capture) return
    capture.socket?.close()
    capture.node.port.onmessage = null
    void capture.context.close()
    stopTracks(capture.streams)
  }, [])

  /** Pide el audio al usuario. Debe llamarse desde un clic: Chrome muestra su diálogo. */
  const start = useCallback(
    async (withMicrophone: boolean) => {
      stop()
      const streams: MediaStream[] = []
      try {
        const display = await navigator.mediaDevices.getDisplayMedia(DISPLAY_OPTIONS)
        streams.push(display)
        display.getVideoTracks().forEach((track) => track.stop())
        if (display.getAudioTracks().length === 0) {
          throw new Error(
            'No se compartió audio. Elige "Pantalla completa" y activa la opción de compartir el audio del sistema.',
          )
        }
        if (withMicrophone) streams.push(await navigator.mediaDevices.getUserMedia(MICROPHONE_OPTIONS))

        const context = new AudioContext({ sampleRate: SAMPLE_RATE })
        await context.audioWorklet.addModule(processorUrl)
        // Sin salidas: no se reproduce nada, y las entradas se mezclan en mono.
        const node = new AudioWorkletNode(context, 'pcm-processor', {
          numberOfOutputs: 0,
          channelCount: 1,
          channelCountMode: 'explicit',
        })
        for (const stream of streams) context.createMediaStreamSource(stream).connect(node)
        await context.resume()

        captureRef.current = { streams, context, node, socket: null }
        setIsCapturing(true)
        // Si el usuario deja de compartir desde Chrome, la captura termina.
        streams.forEach((stream) => stream.getAudioTracks().forEach((track) => (track.onended = stop)))
      } catch (error) {
        stopTracks(streams)
        throw toCaptureError(error)
      }
    },
    [stop],
  )

  /** Deja de enviar el audio sin cerrar la captura: al reanudar, Chrome no vuelve a preguntar. */
  const disconnect = useCallback(() => {
    const capture = captureRef.current
    if (!capture?.socket) return
    const { socket } = capture
    capture.socket = null // antes de cerrar: así onclose no detiene la captura
    capture.node.port.onmessage = null
    socket.close()
  }, [])

  /** Empieza a enviar el audio capturado a la grabación indicada. */
  const connect = useCallback(
    (transcriptionId: string) => {
      const capture = captureRef.current
      if (!capture) return
      disconnect()
      const socket = new WebSocket(`${env.WS_URL}/transcriptions/${transcriptionId}/audio`)
      capture.socket = socket
      capture.node.port.onmessage = (event: MessageEvent<ArrayBuffer>) => {
        if (socket.readyState === WebSocket.OPEN) socket.send(event.data)
      }
      // Sin conexión, el audio no llega a ninguna parte: se deja de capturar.
      socket.onclose = () => {
        if (captureRef.current?.socket === socket) stop()
      }
    },
    [disconnect, stop],
  )

  useEffect(() => stop, [stop]) // al salir de la página se liberan el audio y la pantalla

  return { isCapturing, start, connect, disconnect, stop }
}
