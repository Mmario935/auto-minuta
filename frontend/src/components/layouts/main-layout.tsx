import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router'

import { Button } from '@/components/ui/button'
import { useLogout, useUser } from '@/lib/auth'
import { cn } from '@/utils/cn'

const UserMenu = () => {
  const user = useUser()
  const logout = useLogout()
  if (!user.data) return null

  return (
    <div className="ml-auto flex items-center gap-3">
      <NavLink
        to="/ajustes"
        className={({ isActive }) =>
          cn('text-sm hover:text-slate-900', isActive ? 'font-medium text-slate-900' : 'text-slate-600')
        }
      >
        Ajustes
      </NavLink>
      <span className="text-sm text-slate-600">{user.data.username}</span>
      <Button isLoading={logout.isPending} onClick={() => logout.mutate()}>
        Cerrar sesión
      </Button>
    </div>
  )
}

export const MainLayout = ({ children }: { children: ReactNode }) => (
  <div className="flex h-full flex-col bg-slate-50 text-slate-900">
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-4xl items-center gap-2 px-6 py-4">
        <h1 className="font-title text-2xl font-semibold tracking-tight">
          <Link to="/">Auto-Minuta</Link>
        </h1>
        <UserMenu />
      </div>
    </header>
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 overflow-hidden px-6 py-6">
      {children}
    </main>
  </div>
)
