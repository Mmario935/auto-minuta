import { Alert } from '@/components/ui/alert'

import { useSettings } from '../api/get-settings'

/** Avisa si no se pudo usar lo que se pidió (p. ej. falló la GPU y se pasó a la CPU). */
export const EngineWarning = () => {
  const warning = useSettings().data?.engine.warning
  return warning ? <Alert variant="warning">{warning}</Alert> : null
}
