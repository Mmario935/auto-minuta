import { ProtectedRoute } from '@/components/auth/protected-route'
import { MainLayout } from '@/components/layouts/main-layout'
import { TranscriptionRecorder } from '@/features/transcriptions/components/transcription-recorder'

export const RecorderRoute = () => (
  <ProtectedRoute>
    <MainLayout>
      <TranscriptionRecorder />
    </MainLayout>
  </ProtectedRoute>
)
