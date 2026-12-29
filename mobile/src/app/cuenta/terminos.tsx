import { Button, Card, Header, Screen, T } from '@/components/ui';
import { MIN_AGE, PRIVACY_EMAIL, PRIVACY_URL, PRIVACY_VERSION, TERMS_URL, openLegal } from '@/lib/legal';
import { colors, fonts } from '@/lib/theme';

// Resumen de la política de privacidad y de los términos publicados (una sola para los locales, los sitios y la app).
// El texto que vale es el del sitio: si cambia allá, revisar este resumen.
// "Tus beneficios son personales" resume la sección 10 de los términos (docs/terminos-y-condiciones.md).
const SECTIONS = [
  ['Programa de beneficios', 'Sumas Charly Points en cada compra en Súper Charly y Bomba de Charly al identificarte en caja. El saldo se usa como descuento, no se canjea por dinero y vence tras 6 meses sin movimientos.'],
  ['Qué datos usamos', 'RUT, nombre, fecha de nacimiento, teléfono, correo, tus compras identificadas y el identificador de tu teléfono para las notificaciones. Los usamos para tu cuenta, tu saldo, tus cupones, el descuento Super Cliente y tus boletas. La app no usa tu ubicación ni tus contactos; la cámara solo sirve para escanear. Si nos envías un comentario, guardamos el texto y la imagen que elijas adjuntar.'],
  ['Tus beneficios son personales', 'Tu QR, tus puntos, tus cupones y el descuento Super Cliente son solo para tus compras o las de tus familiares directos por consanguinidad (padres, hijos, abuelos, nietos y hermanos). Compartirlos con otras personas puede suspender tus beneficios o cerrar tu cuenta. El detalle está en los términos y condiciones.'],
  ['Ofertas, solo si aceptas', 'Las notificaciones y los correos de ofertas se aceptan o rechazan por separado, cuando quieras, en Cuenta > Notificaciones. Rechazarlos no te quita ningún beneficio.'],
  ['Edad', `Para crear una cuenta debes tener al menos ${MIN_AGE} años. Los menores de 18 no ven alcohol en la app. El tabaco no aparece ni suma puntos.`],
  ['Eliminar tu cuenta', 'Puedes eliminarla en Cuenta > Mis datos. Pierdes tu saldo y el descuento Super Cliente, y borramos tus datos de la app. Las boletas de tus compras se guardan porque la ley lo exige.'],
  ['Tus derechos', `Puedes ver, corregir y pedir el borrado de tus datos desde la app o escribiendo a ${PRIVACY_EMAIL}.`],
];

export default function TermsScreen() {
  return (
    <Screen header={<Header back title="Términos y privacidad" />}>
      {SECTIONS.map(([title, body]) => (
        <Card key={title} style={{ gap: 6 }}>
          <T style={{ fontFamily: fonts.heavy, fontSize: 16 }}>{title}</T>
          <T style={{ color: colors.textMuted, lineHeight: 21 }}>{body}</T>
        </Card>
      ))}
      <Button title="Política de privacidad completa" icon="shield" variant="outline" onPress={() => openLegal(PRIVACY_URL)} />
      <Button title="Términos y condiciones" icon="file-text" variant="outline" onPress={() => openLegal(TERMS_URL)} />
      <T style={{ color: colors.textMuted, fontSize: 12 }}>Resumen de la política de privacidad, versión {PRIVACY_VERSION}.</T>
    </Screen>
  );
}
