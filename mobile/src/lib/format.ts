export function clp(amount: number | null | undefined): string {
  const n = Math.round(amount ?? 0);
  return (n < 0 ? '−$' : '$') + Math.abs(n).toLocaleString('es-CL').replace(/,/g, '.');
}

/** "10% de descuento en Súper Charly" según la promoción Super Cliente de Odoo, o null si no hay. */
export function superClienteDiscount(p: { super_cliente: boolean; super_cliente_discount: number; super_cliente_stores?: { store_name: string }[] } | null): string | null {
  if (!p?.super_cliente || !p.super_cliente_discount) return null;
  const stores = p.super_cliente_stores ?? [];
  const where = stores.length === 1 ? ` en ${stores[0].store_name}` : '';
  return `${String(p.super_cliente_discount).replace('.', ',')}% de descuento${where}`;
}

export function signedClp(amount: number): string {
  return (amount >= 0 ? '+' : '') + clp(amount);
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sept', 'oct', 'nov', 'dic'];

/**
 * Fecha y hora en UTC, en hora local. Acepta la de Odoo ("2026-12-11 18:03:00") y la del backend, que ya trae
 * su zona ("2026-12-11T18:03:00.123456+00:00"): solo se agrega la Z si falta.
 */
function parseUtc(value: string): Date {
  const iso = value.replace(' ', 'T').replace(/(\.\d{3})\d+/, '$1');
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : iso + 'Z');
}

/** "2026-12-11 14:03:00" (UTC) o "2026-12-11" -> "11 dic" */
export function shortDate(value: string | null | undefined): string {
  if (!value) return '';
  const d = value.length > 10 ? parseUtc(value) : new Date(value + 'T12:00:00');
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

export function longDate(value: string | null | undefined): string {
  if (!value) return '';
  const d = new Date(value.slice(0, 10) + 'T12:00:00');
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

/** Formatea el RUT mientras se escribe: 123456785 -> 12.345.678-5 */
export function formatRut(raw: string): string {
  const clean = raw.replace(/[^0-9kK]/g, '').toUpperCase().slice(0, 9);
  if (clean.length < 2) return clean;
  const body = clean.slice(0, -1);
  const dv = clean.slice(-1);
  return body.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + '-' + dv;
}

export function validRut(rut: string): boolean {
  const clean = rut.replace(/[^0-9kK]/g, '').toUpperCase();
  if (clean.length < 2) return false;
  const body = clean.slice(0, -1);
  let sum = 0;
  let factor = 2;
  for (let i = body.length - 1; i >= 0; i--) {
    sum += Number(body[i]) * factor;
    factor = factor === 7 ? 2 : factor + 1;
  }
  const exp = 11 - (sum % 11);
  const dv = exp === 11 ? '0' : exp === 10 ? 'K' : String(exp);
  return dv === clean.slice(-1);
}

/** "dd/mm/aaaa" -> "aaaa-mm-dd" o null */
export function parseBirthdate(text: string): string | null {
  const m = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (!m) return null;
  const [, d, mo, y] = m;
  const date = new Date(Number(y), Number(mo) - 1, Number(d));
  if (date.getMonth() !== Number(mo) - 1 || date > new Date() || Number(y) < 1900) return null;
  return `${y}-${mo.padStart(2, '0')}-${d.padStart(2, '0')}`;
}

export function maskBirthdate(raw: string): string {
  const digits = raw.replace(/\D/g, '').slice(0, 8);
  if (digits.length <= 2) return digits;
  if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`;
  return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4)}`;
}

/** "2026-12-11 18:03:00" -> "diciembre 2026" (para agrupar por mes) */
export function monthLabel(value: string): string {
  const d = parseUtc(value);
  return `${MONTHS_LONG[d.getMonth()]} ${d.getFullYear()}`;
}

/** "2026-12-11 18:03:00" -> "11 dic 2026 · 15:03" */
export function dateTime(value: string | null | undefined): string {
  if (!value) return '';
  const d = parseUtc(value);
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()} · ${hh}:${mm}`;
}

const MONTHS_LONG = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

/** Cantidad con hasta 3 decimales (granel): 2 -> "2", 0.535 -> "0,535" */
export function qty(n: number): string {
  return String(Math.round(n * 1000) / 1000).replace('.', ',');
}
