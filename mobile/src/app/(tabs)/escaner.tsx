import { Redirect } from 'expo-router';

/**
 * El botón central del menú abre "Identifícate en caja" (tu QR) por encima de las pestañas.
 * Esta ruta solo existe para ocupar el lugar en la barra; si alguien llega acá, lo mandamos al QR.
 */
export default function ScannerTab() {
  return <Redirect href="/identificarme" />;
}
