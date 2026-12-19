import { useLogin } from '@/lib/auth'

import { CredentialsForm } from './credentials-form'

export const LoginForm = () => {
  const login = useLogin()
  return (
    <CredentialsForm
      submitLabel="Entrar"
      isPending={login.isPending}
      error={login.error}
      onSubmit={(credentials) => login.mutate(credentials)}
    />
  )
}
