import { useMutation, useQueryClient } from '@tanstack/react-query'

import { api } from '@/lib/api-client'

import type { AppSettings, SettingsData } from '../types'
import { getSettingsQueryOptions } from './get-settings'

export const updateSettings = (values: AppSettings): Promise<SettingsData> => api.put('/settings', values)

export const useUpdateSettings = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: updateSettings,
    onSuccess: (data) => {
      queryClient.setQueryData(getSettingsQueryOptions().queryKey, data)
      // El grabador muestra el modelo y necesita saber el modo de captura.
      return queryClient.invalidateQueries({ queryKey: ['app-config'] })
    },
  })
}
