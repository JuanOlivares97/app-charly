import * as WebBrowser from 'expo-web-browser';
import { Linking } from 'react-native';

/**
 * Textos legales publicados en el sitio. La política de privacidad 3.0 es una sola para
 * los dos locales, los dos sitios y la app; la app solo resume y enlaza.
 */
export const PRIVACY_URL = 'https://supercharly.cl/politica-de-privacidad';
export const TERMS_URL = 'https://supercharly.cl/terminos-y-condiciones';
export const PRIVACY_EMAIL = 'privacidad@supercharly.cl';
export const PRIVACY_VERSION = '3.0';

/** Edad mínima para crear una cuenta (política, sección 11). El backend también la revisa. */
export const MIN_AGE = 14;

/** Años cumplidos hoy para una fecha "aaaa-mm-dd". */
export function ageFrom(isoDate: string): number {
  const [y, m, d] = isoDate.split('-').map(Number);
  const today = new Date();
  const beforeBirthday = today.getMonth() + 1 < m || (today.getMonth() + 1 === m && today.getDate() < d);
  return today.getFullYear() - y - (beforeBirthday ? 1 : 0);
}

/** Abre un texto legal dentro de la app (o en el navegador si no se puede). */
export async function openLegal(url: string) {
  try {
    await WebBrowser.openBrowserAsync(url);
  } catch {
    await Linking.openURL(url);
  }
}
