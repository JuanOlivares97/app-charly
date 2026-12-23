import { Alert, Linking } from 'react-native';

/** WhatsApp de atención de la empresa: +56 9 3769 7413. */
export const SUPPORT_WHATSAPP_URL = 'https://wa.me/56937697413';

/** Abre el chat de soporte en WhatsApp (o en el navegador si no está instalado). */
export async function openSupport() {
  try {
    await Linking.openURL(SUPPORT_WHATSAPP_URL);
  } catch {
    Alert.alert('No pudimos abrir WhatsApp', 'Escríbenos al +56 9 3769 7413.');
  }
}
