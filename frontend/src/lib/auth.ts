import { queryOptions, useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { api, ApiError } from './api-client'
import { USER_QUERY_KEY } from './react-query'

// Vive en lib/ y no en una feature porque toda la app necesita saber quién inició sesión.

export type User = {
  id: string
  username: string
}

export type Credentials = {
  username: string
  password: string
}

/** null = no hay sesión. Cualquier otro fallo (p. ej. backend apagado) sí es un error. */
const getUser = async (): Promise<User | null> => {
  try {
    return await api.get('/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

const login = (credentials: Credentials): Promise<User> => api.post('/auth/login', credentials)
const register = (credentials: Credentials): Promise<User> => api.post('/auth/register', credentials)
const logout = (): Promise<void> => api.post('/auth/logout')

/** Cambia el usuario y descarta lo que quedó en caché, que era del usuario anterior. */
const changeUser = (queryClient: QueryClient, user: User | null) => {
  queryClient.setQueryData(USER_QUERY_KEY, user)
  queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== USER_QUERY_KEY[0] })
}

const userQueryOptions = queryOptions({
  queryKey: USER_QUERY_KEY,
  queryFn: getUser,
  staleTime: Infinity, // si la sesión vence, lo avisa el 401 de cualquier petición
})

export const useUser = () => useQuery(userQueryOptions)

export const useLogin = () => {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: login, onSuccess: (user) => changeUser(queryClient, user) })
}

export const useRegister = () => {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: register, onSuccess: (user) => changeUser(queryClient, user) })
}

export const useLogout = () => {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: logout, onSuccess: () => changeUser(queryClient, null) })
}
