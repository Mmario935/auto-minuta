import { useEffect, useRef } from 'react'

import type { TranscriptionSegment, TranscriptionStatus } from '../types'
import { formatTimestamp } from '../utils/format-timestamp'

const STICK_TO_BOTTOM_THRESHOLD_PX = 48

type TranscriptPanelProps = {
  segments: TranscriptionSegment[]
  partial: string
  status: TranscriptionStatus | null
}

export const TranscriptPanel = ({ segments, partial, status }: TranscriptPanelProps) => {
  const containerRef = useRef<HTMLDivElement>(null)
  const stickToBottom = useRef(true)

  // Autoscroll al llegar texto nuevo, salvo que el usuario haya subido a leer algo anterior.
  useEffect(() => {
    const container = containerRef.current
    if (container && stickToBottom.current) container.scrollTop = container.scrollHeight
  }, [segments.length, partial])

  const handleScroll = () => {
    const container = containerRef.current
    if (!container) return
    const distanceToBottom = container.scrollHeight - container.scrollTop - container.clientHeight
    stickToBottom.current = distanceToBottom < STICK_TO_BOTTOM_THRESHOLD_PX
  }

  return (
    <section
      ref={containerRef}
      onScroll={handleScroll}
      aria-label="Transcripción"
      aria-live="polite"
      className="min-h-64 flex-1 overflow-y-auto rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      {segments.length === 0 && !partial ? (
        <p className="text-sm text-slate-400">
          {status === 'recording'
            ? 'Escuchando… el texto aparece cada pocos segundos.'
            : status === 'paused'
              ? 'Grabación en pausa.'
              : 'Presiona «Grabar» para empezar a transcribir la llamada.'}
        </p>
      ) : (
        <ol className="space-y-3">
          {segments.map((segment) => (
            <li key={segment.id} className="flex gap-3 leading-relaxed">
              <span className="shrink-0 pt-0.5 font-mono text-xs text-slate-400">
                {formatTimestamp(segment.start_seconds)}
              </span>
              <span className="text-slate-400">{segment.text}</span>
            </li>
          ))}
          {partial && (
            <li className="flex gap-3 leading-relaxed" aria-live="off">
              <span className="shrink-0 pt-0.5 font-mono text-xs text-slate-400">ahora</span>
              <span className="text-slate-400">{partial}</span>
            </li>
          )}
          {status === 'recording' && !partial && (
            <li className="flex items-center gap-2 text-sm text-slate-400" aria-hidden>
              <span className="size-2 animate-pulse rounded-full bg-red-500" />
              Escuchando…
            </li>
          )}
        </ol>
      )}
    </section>
  )
}
