import { useQuery } from '@tanstack/react-query';

import { api, type Offer } from './api';

/**
 * Banner del carrusel del inicio. Se administra en Odoo (campañas de marketing) y llega por
 * GET /banners, ya filtrado a los vigentes y ordenado. Contrato en docs/api-banners.md.
 */
export type Banner = {
  id: number | string;
  /** Texto grande. Vacío si el banner es solo imagen (la pieza gráfica ya trae el texto). */
  title: string | null;
  subtitle: string | null;
  /** Etiqueta chica arriba, p. ej. "Solo esta semana". */
  badge: string | null;
  image_url: string | null;
  /** Fondo cuando no hay imagen a pantalla completa: "#RRGGBB". */
  background_color: string | null;
  /** "dark" = texto azul oscuro (para fondos claros), "light" = texto blanco. */
  text_style: 'dark' | 'light';
  /** Dónde lleva al tocarlo: supercharly://ofertas/12, supercharly://cupones, o https://… */
  deep_link: string | null;
};

// Solo para desarrollo: EXPO_PUBLIC_MOCK_BANNERS=1 muestra banners de ejemplo sin backend.
const MOCK = process.env.EXPO_PUBLIC_MOCK_BANNERS === '1';

const MOCK_BANNERS: Banner[] = [
  { id: 'm1', title: '2x1 en bebidas 1,5 L', subtitle: 'Súper Charly · hasta el domingo', badge: 'Solo esta semana', image_url: null, background_color: '#EEB80B', text_style: 'dark', deep_link: 'supercharly://ofertas' },
  { id: 'm2', title: 'Duplica tus Charly Points', subtitle: 'Cargando bencina en Bomba de Charly', badge: 'Bomba de Charly', image_url: null, background_color: '#070F52', text_style: 'light', deep_link: 'supercharly://billetera' },
  { id: 'm3', title: 'Canjea tus puntos por cupones', subtitle: 'Descuentos y productos gratis', badge: 'Nuevo', image_url: null, background_color: '#0E1C97', text_style: 'light', deep_link: 'supercharly://cupones' },
];

/** Mientras Odoo no tenga banners cargados, el carrusel muestra las ofertas vigentes. */
export function offersAsBanners(offers: Offer[]): Banner[] {
  return offers.slice(0, 5).map((o, i) => ({
    id: `o${o.id}`,
    title: o.name,
    subtitle: [o.price_label, o.detail_label].filter(Boolean).join(' · '),
    badge: o.store_name || 'Oferta',
    image_url: o.image_url,
    background_color: i % 2 ? '#0E1C97' : '#EEB80B',
    text_style: i % 2 ? 'light' : 'dark',
    deep_link: `supercharly://ofertas/${o.id}`,
  }));
}

export function useBanners() {
  return useQuery({
    queryKey: ['banners'],
    queryFn: async () => {
      if (MOCK) return MOCK_BANNERS;
      try {
        return await api<Banner[]>('/banners');
      } catch {
        // El backend aún no expone /banners (o falló): el inicio cae a las ofertas.
        return [] as Banner[];
      }
    },
    staleTime: 5 * 60_000,
  });
}

/** "supercharly://ofertas/12" -> "/ofertas/12"; https se abre afuera. */
export function bannerTarget(link: string | null): { path?: string; url?: string } {
  if (!link) return {};
  if (/^https?:\/\//.test(link)) return { url: link };
  const path = link.replace(/^supercharly:\/\//, '/').replace(/^\/+/, '/');
  return path.startsWith('/') ? { path } : {};
}
