import { api } from './api';
import { queryClient } from './query';

// Consultor de precios: contrato en docs/api-consultor-precios.md
export type PriceCheckPromotion = { id: number; name: string; text: string; offer_id: number | null };
export type PriceCheckStore = {
  store_id: number;
  store_name: string;
  kind: 'super' | 'bomba';
  product_id: number;
  price: number;
  regular_price: number;
  has_offer: boolean;
  offer_name: string | null;
  discount_pct: number;
  unit_price_label: string | null;
  promotions: PriceCheckPromotion[];
};
export type PriceCheck = {
  code: string;
  matched_barcode: string;
  product: { name: string; image_url: string | null; is_alcohol: boolean; warning: string | null };
  stores: PriceCheckStore[];
  checked_at: string;
};

/** Tipos que el backend entiende. La cámara de iOS puede mandar "org.gs1.EAN-13" y Android "ean13". */
const TYPES = ['ean13', 'ean8', 'upc_a', 'upc_e', 'code128', 'code39', 'code93', 'itf14', 'codabar', 'qr', 'datamatrix'];

export function barcodeType(raw: string | undefined): string | undefined {
  const t = (raw ?? '').toLowerCase().replace(/^org\.(gs1|iso)\./, '').replace(/[^a-z0-9]/g, '');
  return TYPES.find((k) => k.replace('_', '') === t);
}

/**
 * Consulta un código. Lo ya consultado en el último minuto no se vuelve a pedir
 * (leer el mismo código dos veces seguidas es lo normal con la cámara).
 */
export function checkPrice(code: string, type?: string): Promise<PriceCheck> {
  const clean = code.trim();
  return queryClient.fetchQuery({
    queryKey: ['price-check', clean],
    queryFn: () => {
      const qs = `code=${encodeURIComponent(clean)}` + (type ? `&type=${encodeURIComponent(type)}` : '');
      return api<PriceCheck>(`/price-check?${qs}`);
    },
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: false,
  });
}
