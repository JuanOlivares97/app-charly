import { QueryClient } from '@tanstack/react-query';

import { ApiError } from './api';

/**
 * Caché en memoria de la app. Evita volver a pedir al servidor lo que ya se cargó
 * (por ejemplo, al entrar y salir del detalle de una compra).
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 10 * 60_000,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      // Un reintento solo si fue la red o el servidor; un 4xx no se arregla reintentando.
      retry: (count, error) => count < 1 && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500),
    },
  },
});
