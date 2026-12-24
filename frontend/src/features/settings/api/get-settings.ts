import { queryOptions, useQuery } from '@tanstack/react-query'

import { api } from '@/lib/api-client'

import type { SettingsData } from '../types'

export const getSettings = (): Promise<SettingsData> => api.get('/settings')

export const getSettingsQueryOptions = () => queryOptions({ queryKey: ['settings'], queryFn: getSettings })

export const useSettings = () => useQuery(getSettingsQueryOptions())
