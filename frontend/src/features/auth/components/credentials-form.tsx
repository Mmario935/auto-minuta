import type { FormEvent } from 'react'

import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { Credentials } from '@/lib/auth'

type CredentialsFormProps = {
  submitLabel: string
  isNewUser?: boolean
  isPending: boolean
  error: Error | null
  onSubmit: (credentials: Credentials) => void
}

/** Usuario y contraseña, con las mismas reglas que valida el backend (auth/schemas.py). */
export const CredentialsForm = ({
  submitLabel,
  isNewUser = false,
  isPending,
  error,
  onSubmit,
}: CredentialsFormProps) => {
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    onSubmit({ username: String(data.get('username')).trim(), password: String(data.get('password')) })
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      {error && <Alert>{error.message}</Alert>}
      <Input
        label="Usuario"
        name="username"
        autoComplete="username"
        autoCapitalize="none"
        autoFocus
        required
        minLength={3}
        maxLength={30}
        pattern="[A-Za-z0-9_.\-]+"
        title="Solo letras sin tilde, números, punto, guion y guion bajo"
        hint={isNewUser ? 'De 3 a 30 letras sin tilde, números, puntos o guiones.' : undefined}
      />
      <Input
        label="Contraseña"
        name="password"
        type="password"
        autoComplete={isNewUser ? 'new-password' : 'current-password'}
        required
        minLength={8}
        maxLength={128}
        hint={isNewUser ? 'Mínimo 8 caracteres. Guárdala bien: aún no se puede recuperar.' : undefined}
      />
      <Button type="submit" variant="dark" isLoading={isPending}>
        {submitLabel}
      </Button>
    </form>
  )
}
