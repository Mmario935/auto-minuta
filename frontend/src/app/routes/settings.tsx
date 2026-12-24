import { ProtectedRoute } from '@/components/auth/protected-route'
import { MainLayout } from '@/components/layouts/main-layout'
import { SettingsPage } from '@/features/settings/components/settings-page'

export const SettingsRoute = () => (
  <ProtectedRoute>
    <MainLayout>
      <SettingsPage />
    </MainLayout>
  </ProtectedRoute>
)
