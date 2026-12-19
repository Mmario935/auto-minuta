import type { ReactNode } from 'react'
import { Navigate } from 'react-router'

import { useUser } from '@/lib/auth'

import { MainLayout } from './main-layout'

/** Páginas de login y registro: quien ya tiene sesión pasa directo a la app. */
export const AuthLayout = ({ title, children }: { title: string; children: ReactNode }) => {
  const user = useUser()
  if (user.data) return <Navigate to="/" replace />

  return (
    <MainLayout>
      <div className="mx-auto mt-10 flex w-full max-w-sm flex-col gap-6 rounded-lg bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-lg font-semibold">{title}</h2>
        {children}
      </div>
    </MainLayout>
  )
}
