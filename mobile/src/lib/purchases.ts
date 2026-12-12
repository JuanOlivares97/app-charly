import { useInfiniteQuery, useQuery, type InfiniteData } from '@tanstack/react-query';

import { api, type Purchase, type PurchaseDetail, type PurchasePage } from './api';
import { mockPurchase, mockPurchases } from './purchases-mock';
import { queryClient } from './query';

// Solo para desarrollo: EXPO_PUBLIC_MOCK_PURCHASES=1 muestra compras de ejemplo sin backend.
const MOCK = process.env.EXPO_PUBLIC_MOCK_PURCHASES === '1';

const PAGE_SIZE = 20;
export const purchasesKey = ['purchases'] as const;
const purchaseKey = (id: number) => ['purchase', id] as const;

function fetchPage(cursor: string | null): Promise<PurchasePage> {
  if (MOCK) return mockPurchases(cursor, PAGE_SIZE);
  const qs = `limit=${PAGE_SIZE}` + (cursor ? `&cursor=${encodeURIComponent(cursor)}` : '');
  return api<PurchasePage>(`/purchases?${qs}`);
}

/**
 * Lista paginada por cursor. Pide una página de 20 a la vez y la siguiente solo cuando
 * la pantalla llega al final (`fetchNextPage`). Lo cargado queda en caché.
 */
export function usePurchases() {
  return useInfiniteQuery({
    queryKey: purchasesKey,
    queryFn: ({ pageParam }) => fetchPage(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    // Al volver a la pantalla no se piden de nuevo todas las páginas: ver `refreshPurchases`.
    refetchOnMount: false,
  });
}

/**
 * Refresca solo la primera página: descarta las demás antes de pedir, así un
 * "tirar para actualizar" con 10 páginas cargadas no hace 10 llamadas.
 */
export async function refreshPurchases() {
  queryClient.setQueryData<InfiniteData<PurchasePage, string | null>>(purchasesKey, (d) =>
    d ? { pages: d.pages.slice(0, 1), pageParams: d.pageParams.slice(0, 1) } : d,
  );
  await queryClient.refetchQueries({ queryKey: purchasesKey, exact: true });
}

/** Si la lista en caché tiene más de un minuto, la recorta y pide la primera página. */
export function refreshPurchasesIfStale() {
  const state = queryClient.getQueryState(purchasesKey);
  if (state?.data && Date.now() - state.dataUpdatedAt > 60_000) refreshPurchases();
}

function findInList(id: number): Purchase | undefined {
  const data = queryClient.getQueryData<InfiniteData<PurchasePage>>(purchasesKey);
  for (const page of data?.pages ?? []) {
    const hit = page.items.find((p) => p.id === id);
    if (hit) return hit;
  }
  return undefined;
}

/**
 * Detalle de una compra: se pide solo al abrirla. Una compra cerrada no cambia, así que
 * queda en caché sin volver a pedirse. Mientras carga se muestra la cabecera que ya venía en la lista.
 */
export function usePurchase(id: number) {
  return useQuery({
    queryKey: purchaseKey(id),
    queryFn: () => (MOCK ? mockPurchase(id) : api<PurchaseDetail>(`/purchases/${id}`)),
    enabled: Number.isFinite(id),
    staleTime: Infinity,
    gcTime: 30 * 60_000,
    placeholderData: () => {
      const p = findInList(id);
      return p ? { ...p, points_used: 0, lines: [], payments: [], change: 0 } : undefined;
    },
  });
}

/** Bomba de Charly es la empresa 1 en Odoo; Súper Charly, la 9. */
export function isBomba(p: { store: string | null; company_id: number | null }) {
  return p.company_id === 1 || /bomba/i.test(p.store ?? '');
}
