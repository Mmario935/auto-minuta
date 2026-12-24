import { ProtectedRoute } from '@/components/auth/protected-route'
import { MainLayout } from '@/components/layouts/main-layout'
import { EngineWarning } from '@/features/settings/components/engine-warning'
import { TranscriptionRecorder } from '@/features/transcriptions/components/transcription-recorder'

export const RecorderRoute = () => (
  <ProtectedRoute>
    <MainLayout>
      <EngineWarning />
      <TranscriptionRecorder />
    </MainLayout>
  </ProtectedRoute>
)
