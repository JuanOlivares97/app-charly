// Datos de ejemplo con la forma de docs/api-historial-compras.md. Solo se usan con
// EXPO_PUBLIC_MOCK_PURCHASES=1, para ver las pantallas sin el backend.
import type { PurchaseDetail, PurchasePage } from './api';

const STORES = [
  { store: 'Súper Charly', company_id: 9 },
  { store: 'Bomba de Charly', company_id: 1 },
];
const TOTAL = 47;

function header(i: number) {
  const st = STORES[i % 3 === 1 ? 1 : 0];
  const d = new Date(Date.UTC(2026, 11, 11, 21, 3) - i * 2.6 * 86_400_000);
  const is_refund = i === 6;
  const total = (is_refund ? -1 : 1) * (4990 + ((i * 7919) % 45000));
  return {
    id: 5000 - i,
    date: d.toISOString().slice(0, 19).replace('T', ' '),
    ...st,
    reference: `Orden 00012-003-${String(5000 - i).padStart(4, '0')}`,
    total,
    items_count: 1 + (i % 9),
    points: Math.trunc(total / 1000),
    is_refund,
  };
}

const wait = () => new Promise((r) => setTimeout(r, 500));

export async function mockPurchases(cursor: string | null, limit: number): Promise<PurchasePage> {
  await wait();
  const start = cursor ? Number(cursor) : 0;
  const end = Math.min(start + limit, TOTAL);
  const items = Array.from({ length: end - start }, (_, k) => header(start + k));
  return { items, next_cursor: end < TOTAL ? String(end) : null, months: 12 };
}

export async function mockPurchase(id: number): Promise<PurchaseDetail> {
  await wait();
  const { items_count, ...h } = header(5000 - id);
  const lines = [
    { name: 'Leche entera 1 L', qty: 2, unit_price: 1090, discount: 0, total: 2180, is_reward: false },
    { name: 'Pan amasado granel', qty: 0.535, unit_price: 2990, discount: 0, total: 1600, is_reward: false },
    { name: 'Café molido 250 g', qty: 1, unit_price: 4990, discount: 10, total: 4491, is_reward: false },
  ].slice(0, Math.max(1, Math.min(3, items_count)));
  const used = h.total > 20000 ? 500 : 0;
  if (used) lines.push({ name: 'Descuento Charly Points', qty: 1, unit_price: -used, discount: 0, total: -used, is_reward: true });
  return {
    ...h,
    points_used: used,
    lines,
    payments: h.is_refund ? [{ method: 'Efectivo', amount: h.total }] : [{ method: 'Débito', amount: h.total - 2000 }, { method: 'Efectivo', amount: 2010 }],
    change: h.is_refund ? 0 : 10,
  };
}
