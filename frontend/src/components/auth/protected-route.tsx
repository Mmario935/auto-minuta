import type { ReactNode } from 'react'
import { Navigate } from 'react-router'

import { MainLayout } from '@/components/layouts/main-layout'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useUser } from '@/lib/auth'

/** Solo muestra la página si hay sesión. Es comodidad: quien protege los datos es el backend. */
export const ProtectedRoute = ({ children }: { children: ReactNode }) => {
  const user = useUser()

  if (user.data) return children
  if (user.data === null) return <Navigate to="/login" replace />

  return (
    <MainLayout>
      {user.isError && (
        <>
          <Alert>{user.error.message}</Alert>
          <Button className="self-start" isLoading={user.isFetching} onClick={() => user.refetch()}>
            Reintentar
          </Button>
        </>
      )}
    </MainLayout>
  )
}
