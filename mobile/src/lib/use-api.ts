import { useQuery } from '@tanstack/react-query';
import { useFocusEffect } from 'expo-router';
import { useCallback, useRef } from 'react';

import { api } from './api';
import { queryClient } from './query';

const apiKey = (path: string | null) => ['api', path] as const;

/**
 * Carga `path` al entrar a la pantalla y la vuelve a pedir cada vez que la pantalla recupera el foco.
 * `reload` para tirar y refrescar.
 *
 * Va sobre react-query: la primera carga sale al montar la pantalla, sin depender del evento de foco
 * (que en web no siempre llega a la primera pestaña justo después de iniciar sesión). Y como el
 * cierre de sesión limpia la caché, la próxima cuenta no ve datos de la anterior.
 */
export function useApi<T>(path: string | null) {
  const q = useQuery({
    queryKey: apiKey(path),
    queryFn: () => api<T>(path!),
    enabled: Boolean(path),
    staleTime: 0,
  });

  const firstFocus = useRef(true);
  const { refetch } = q;
  useFocusEffect(
    useCallback(() => {
      // Al montar ya la pide useQuery; acá solo las vueltas a la pantalla.
      if (firstFocus.current) {
        firstFocus.current = false;
        return;
      }
      if (path) refetch();
    }, [path, refetch]),
  );

  const reload = useCallback(async () => {
    if (path) await refetch();
  }, [path, refetch]);

  const setData = useCallback(
    (value: T | null | ((prev: T | null) => T | null)) =>
      queryClient.setQueryData<T | null>(apiKey(path), (prev) =>
        typeof value === 'function' ? (value as (p: T | null) => T | null)(prev ?? null) : value,
      ),
    [path],
  );

  return {
    data: (q.data ?? null) as T | null,
    error: q.error ? ((q.error as Error).message ?? 'Error') : null,
    loading: q.isFetching,
    reload,
    setData,
  };
}
