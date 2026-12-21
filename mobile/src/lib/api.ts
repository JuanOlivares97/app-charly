import { storage } from './storage';

export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');

const ACCESS = 'sc_access';
const REFRESH = 'sc_refresh';

export class ApiError extends Error {
  /** `detail.code` cuando el backend lo manda (ej. consultor de precios: not_found, adults_only). */
  constructor(public status: number, message: string, public code?: string) {
    super(message);
  }
}

type Tokens = { access_token: string; refresh_token: string; welcome_points?: number };

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onLoggedOut: (() => void) | null = null;

export function setLoggedOutHandler(fn: () => void) {
  onLoggedOut = fn;
}

export async function loadTokens(): Promise<boolean> {
  accessToken = await storage.get(ACCESS);
  return Boolean(accessToken || (await storage.get(REFRESH)));
}

export async function saveTokens(t: Tokens) {
  accessToken = t.access_token;
  await storage.set(ACCESS, t.access_token);
  await storage.set(REFRESH, t.refresh_token);
}

export async function clearTokens() {
  const refresh = await storage.get(REFRESH);
  accessToken = null;
  await storage.remove(ACCESS);
  await storage.remove(REFRESH);
  if (refresh) {
    fetch(`${API_URL}/auth/logout`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refresh }),
    }).catch(() => {});
  }
}

async function refreshTokens(): Promise<boolean> {
  const refresh = await storage.get(REFRESH);
  if (!refresh) return false;
  try {
    const res = await fetch(`${API_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    await saveTokens(await res.json());
    return true;
  } catch {
    return false;
  }
}

function errorMessage(body: any, status: number): string {
  if (typeof body?.detail === 'string') return body.detail;
  if (typeof body?.detail?.message === 'string') return body.detail.message;
  if (Array.isArray(body?.detail)) {
    const first = body.detail[0];
    const msg = String(first?.msg ?? '').replace(/^Value error, /, '');
    return msg || 'Revisa los datos ingresados';
  }
  if (status >= 500) return 'Tuvimos un problema. Intenta de nuevo en un rato.';
  return 'Algo salió mal';
}

/** fetch con el token del cliente: si venció lo renueva una vez y reintenta. Lanza ApiError sin conexión. */
export async function authedFetch(path: string, init: { method?: string; headers?: Record<string, string>; body?: string } = {}, auth = true): Promise<Response> {
  const doFetch = () =>
    fetch(`${API_URL}${path}`, {
      ...init,
      headers: { ...init.headers, ...(auth && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
    });
  let res: Response;
  try {
    res = await doFetch();
    if (res.status === 401 && auth) {
      refreshing = refreshing ?? refreshTokens().finally(() => (refreshing = null));
      if (await refreshing) {
        res = await doFetch();
      } else {
        await clearTokens();
        onLoggedOut?.();
        throw new ApiError(401, 'Tu sesión venció. Vuelve a ingresar.');
      }
    }
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, 'Sin conexión. Revisa tu internet e intenta de nuevo.');
  }
  return res;
}

/** Archivo binario (PDF, imagen) del backend; lanza ApiError con el mensaje del backend si falla. */
export async function apiBytes(path: string): Promise<ArrayBuffer> {
  const res = await authedFetch(path);
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, errorMessage(data, res.status));
  }
  try {
    return await res.arrayBuffer();
  } catch {
    throw new ApiError(0, 'Sin conexión. Revisa tu internet e intenta de nuevo.');
  }
}

export async function api<T = any>(path: string, options: { method?: string; body?: unknown; auth?: boolean } = {}): Promise<T> {
  const { method = 'GET', body, auth = true } = options;
  const res = await authedFetch(
    path,
    { method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) },
    auth,
  );
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorMessage(data, res.status), data?.detail?.code);
  return data as T;
}

export type Profile = {
  id: number;
  name: string;
  first_name: string;
  rut: string;
  email: string;
  phone: string | null;
  birthdate: string;
  is_adult: boolean;
  super_cliente: boolean;
  super_cliente_discount: number; // % de la promoción Super Cliente en Odoo (0 si no hay)
  super_cliente_stores: { store_id: number; store_name: string; discount: number }[];
  preferred_store_id: number | null;
  push_offers_opt_in: boolean;
  email_marketing_opt_in: boolean;
};

export type Move = { id: number; date: string; type: string; points: number; amount: number; name: string; store: string | null };
export type Wallet = {
  points: number;
  balance: number;
  expires_on: string | null;
  moves: Move[];
  rules: { earn_text: string; expiry_text: string };
};
export type Offer = {
  id: number;
  name: string;
  store_id: number;
  store_name: string;
  price_label: string;
  detail_label: string | null;
  image_url: string | null;
  /** Imagen 1080×1350 hecha para la app: se muestra sola, sin texto. */
  art_url?: string | null;
  is_alcohol: boolean;
  warning: string | null;
};
export type Product = { id: number; name: string; price: number; image_url: string | null; is_alcohol: boolean; store_id: number | null };
export type Category = { slug: string; name: string; subtitle: string | null; adults_only: boolean; product_count: number };
export type CouponTemplate = { id: number; name: string; description: string | null; points_cost: number; stores: string; adults_only: boolean };
export type MyCoupon = { id: number; code: string; expires_on: string | null; name: string; template: CouponTemplate | null };
export type Store = { id: number; name: string; street: string | null; phone: string | null; hours: string | null; kind: 'super' | 'bomba' };
export type AppNotification = { id: number; title: string; body: string; deep_link: string | null; created_at: string; read: boolean };

// Historial de compras: contrato en docs/api-historial-compras.md
export type Purchase = {
  id: number; date: string; store: string | null; company_id: number | null; reference: string;
  total: number; items_count: number; points: number; is_refund: boolean;
};
export type PurchasePage = { items: Purchase[]; next_cursor: string | null; months: number };
export type PurchaseLine = { name: string; qty: number; unit_price: number; discount: number; total: number; is_reward: boolean };
/** Documento tributario de la compra (boleta, factura o nota de crédito de caja); null si no tiene. */
export type PurchaseDocument = { type: string; sii_code: number | null; folio: number; has_pdf: boolean };
export type PurchaseDetail = Omit<Purchase, 'items_count'> & {
  points_used: number; lines: PurchaseLine[]; payments: { method: string; amount: number }[]; change: number;
  document?: PurchaseDocument | null;
};
