import { useRegister } from '@/lib/auth'

import { CredentialsForm } from './credentials-form'

export const RegisterForm = () => {
  const register = useRegister()
  return (
    <CredentialsForm
      isNewUser
      submitLabel="Crear cuenta"
      isPending={register.isPending}
      error={register.error}
      onSubmit={(credentials) => register.mutate(credentials)}
    />
  )
}
