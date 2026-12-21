export type TranscriptionStatus = 'recording' | 'paused' | 'stopped'

export type TranscriptionSegment = {
  id: string
  start_seconds: number
  end_seconds: number
  text: string
}

export type TranscriptionSummary = {
  id: string
  user_id: string
  title: string
  status: TranscriptionStatus
  language: string
  model: string
  started_at: string
  ended_at: string | null
  duration_seconds: number
}

export type Transcription = TranscriptionSummary & {
  segments: TranscriptionSegment[]
}

export type AppConfig = {
  app_version: string
  audio_capture_mode: 'local' | 'browser'
  audio_capture_microphone: boolean
  whisper_model: string
  whisper_device: string
}

/** Mensajes que envía el backend por el WebSocket. */
export type StreamMessage =
  | { type: 'segment'; data: TranscriptionSegment }
  | { type: 'partial'; data: { text: string } }
  | { type: 'status'; data: { status: TranscriptionStatus } }
  | { type: 'error'; data: { code: string; message: string } }
