import type { ReactNode } from 'react'

import { cn } from '@/utils/cn'

const variants = {
  error: 'border-red-200 bg-red-50 text-red-800',
  warning: 'border-amber-200 bg-amber-50 text-amber-800',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
} as const

type AlertProps = {
  children: ReactNode
  variant?: keyof typeof variants
  onDismiss?: () => void
}

export const Alert = ({ children, variant = 'error', onDismiss }: AlertProps) => (
  <div
    role={variant === 'error' ? 'alert' : 'status'}
    className={cn('flex items-start justify-between gap-4 rounded-lg border px-4 py-3 text-sm', variants[variant])}
  >
    <span>{children}</span>
    {onDismiss && (
      <button type="button" onClick={onDismiss} className="opacity-70 hover:opacity-100" aria-label="Cerrar">
        ✕
      </button>
    )}
  </div>
)
