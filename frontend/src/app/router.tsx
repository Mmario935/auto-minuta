import { createBrowserRouter, RouterProvider } from 'react-router'

const router = createBrowserRouter([
  {
    path: '/',
    lazy: async () => ({ Component: (await import('@/app/routes/recorder')).RecorderRoute }),
  },
  {
    path: '/login',
    lazy: async () => ({ Component: (await import('@/app/routes/login')).LoginRoute }),
  },
  {
    path: '/register',
    lazy: async () => ({ Component: (await import('@/app/routes/register')).RegisterRoute }),
  },
  {
    path: '/ajustes',
    lazy: async () => ({ Component: (await import('@/app/routes/settings')).SettingsRoute }),
  },
  {
    path: '*',
    lazy: async () => ({ Component: (await import('@/app/routes/not-found')).NotFoundRoute }),
  },
])

export const AppRouter = () => <RouterProvider router={router} />
