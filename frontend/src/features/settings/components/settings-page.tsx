import { Link } from 'react-router'

import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'

import { useSettings } from '../api/get-settings'

import { SettingsForm } from './settings-form'

export const SettingsPage = () => {
  const settings = useSettings()

  if (settings.isError) {
    return (
      <>
        <Alert>{settings.error.message}</Alert>
        <Button className="self-start" isLoading={settings.isFetching} onClick={() => settings.refetch()}>
          Reintentar
        </Button>
      </>
    )
  }
  if (!settings.data) return <p className="text-sm text-slate-500">Cargando…</p>

  const { engine, editable } = settings.data
  return (
    <div className="-mx-2 flex flex-1 flex-col gap-5 overflow-y-auto px-2 pb-6">
      <div>
        <Link to="/" className="mb-3 inline-block text-sm text-slate-600 hover:text-slate-900 hover:underline">
          ← Volver a la transcripción
        </Link>
        <h2 className="text-lg font-semibold">Ajustes</h2>
        <p className="text-sm text-slate-500">
          En uso: modelo {engine.model}, con {engine.device === 'cuda' ? 'la tarjeta gráfica' : 'el procesador'}.
        </p>
      </div>
      {engine.warning && <Alert variant="warning">{engine.warning}</Alert>}
      {!editable && (
        <Alert variant="warning">En este servidor los ajustes los define quien lo administra.</Alert>
      )}
      <SettingsForm data={settings.data} />
    </div>
  )
}
