import axios, { AxiosError } from 'axios'

import { env } from '@/config/env'

import { queryClient, USER_QUERY_KEY } from './react-query'

/** Error normalizado: el backend siempre responde { code, message }. */
export class ApiError extends Error {
  readonly code: string
  readonly status?: number

  constructor(code: string, message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

export const api = axios.create({
  baseURL: env.API_URL,
  headers: { Accept: 'application/json' },
  withCredentials: true, // envía la cookie de la sesión
})

api.interceptors.response.use(
  (response) => response.data,
  (error: AxiosError<{ code?: string; message?: string }>) => {
    if (!error.response) {
      return Promise.reject(
        new ApiError('NETWORK_ERROR', 'No se pudo conectar con el servidor. ¿Está encendido el backend?'),
      )
    }
    const { status, data } = error.response
    // La sesión venció: sin usuario, las rutas protegidas llevan al login.
    if (status === 401) queryClient.setQueryData(USER_QUERY_KEY, null)
    return Promise.reject(
      new ApiError(data?.code ?? 'UNKNOWN_ERROR', data?.message ?? 'Ocurrió un error inesperado.', status),
    )
  },
)
