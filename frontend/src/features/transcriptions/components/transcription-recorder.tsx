import { useState } from 'react'

import { Alert } from '@/components/ui/alert'

import { useAppConfig } from '../api/get-app-config'
import { useTranscriptions } from '../api/get-transcriptions'
import { useCreateTranscription } from '../api/create-transcription'
import { usePauseTranscription } from '../api/pause-transcription'
import { useResumeTranscription } from '../api/resume-transcription'
import { useStopTranscription } from '../api/stop-transcription'
import { useTranscriptStream } from '../hooks/use-transcript-stream'
import type { Transcription, TranscriptionStatus } from '../types'

import { DownloadButton } from './download-button'
import { RecorderControls } from './recorder-controls'
import { StatusBadge } from './status-badge'
import { TranscriptPanel } from './transcript-panel'

type Current = { id: string; title: string; status: TranscriptionStatus }

export const TranscriptionRecorder = () => {
  const [selected, setSelected] = useState<Current | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const config = useAppConfig()
  const history = useTranscriptions()

  // Si se recarga la página durante una grabación, se retoma la que sigue activa.
  const resumable = history.data?.find((t) => t.status !== 'stopped')
  const current: Current | null =
    selected ?? (resumable ? { id: resumable.id, title: resumable.title, status: resumable.status } : null)
  const stream = useTranscriptStream(current?.id ?? null)

  const mutationConfig = {
    onSuccess: (transcription: Transcription) => {
      setActionError(null)
      setSelected({ id: transcription.id, title: transcription.title, status: transcription.status })
    },
    onError: (error: Error) => setActionError(error.message),
  }
  const create = useCreateTranscription({ mutationConfig })
  const pause = usePauseTranscription({ mutationConfig })
  const resume = useResumeTranscription({ mutationConfig })
  const stop = useStopTranscription({ mutationConfig })

  // El WebSocket tiene el estado más reciente (p. ej. si la grabación se cortó por un error).
  const status = stream.status ?? current?.status ?? null
  const pendingAction = create.isPending
    ? 'start'
    : pause.isPending
      ? 'pause'
      : resume.isPending
        ? 'resume'
        : stop.isPending
          ? 'stop'
          : null
  const error = actionError ?? stream.error ?? (config.isError ? config.error.message : null)

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <StatusBadge status={status} />
          {current && <span className="text-sm text-slate-500">{current.title}</span>}
        </div>
        <div className="flex gap-2">
          {current && status === 'stopped' && <DownloadButton transcriptionId={current.id} />}
          <RecorderControls
            status={status}
            pendingAction={pendingAction}
            onStart={() => create.mutate(undefined)}
            onPause={() => current && pause.mutate(current.id)}
            onResume={() => current && resume.mutate(current.id)}
            onStop={() => current && stop.mutate(current.id)}
          />
        </div>
      </div>

      {error && <Alert onDismiss={actionError ? () => setActionError(null) : undefined}>{error}</Alert>}

      <TranscriptPanel segments={stream.segments} partial={stream.partial} status={status} />

      {config.data && (
        <p className="text-xs text-slate-400">
          Modelo {config.data.whisper_model} · {config.data.whisper_device.toUpperCase()} · todo se procesa
          en este equipo
        </p>
      )}
    </>
  )
}
