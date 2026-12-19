import { Link } from 'react-router'

import { AuthLayout } from '@/components/layouts/auth-layout'
import { LoginForm } from '@/features/auth/components/login-form'

export const LoginRoute = () => (
  <AuthLayout title="Iniciar sesión">
    <LoginForm />
    <p className="text-sm text-slate-600">
      ¿No tienes cuenta?{' '}
      <Link to="/register" className="font-medium text-slate-900 underline">
        Créala aquí
      </Link>
    </p>
  </AuthLayout>
)
