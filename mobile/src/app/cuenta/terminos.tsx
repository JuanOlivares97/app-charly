import { Card, Header, Screen, T } from '@/components/ui';
import { colors, fonts } from '@/lib/theme';

// Borrador: el texto final lo revisa un abogado antes de publicar (Ley 19.628 y sus cambios).
const SECTIONS = [
  ['Programa de beneficios', 'Sumas $1 de saldo por cada $1.000 pagados en Súper Charly y Bomba de Charly, identificándote en caja. El saldo se usa como descuento, no se canjea por dinero y vence tras 6 meses sin movimientos.'],
  ['Qué datos usamos', 'RUT, nombre, fecha de nacimiento, teléfono, correo y tus compras identificadas. Los usamos para tu saldo, tus cupones, el descuento Super Cliente y, si lo aceptas, para avisarte ofertas.'],
  ['Menores de edad', 'Pedimos tu fecha de nacimiento para no mostrar alcohol a menores de 18. El tabaco no está en la app ni suma saldo.'],
  ['Tus derechos', 'Puedes ver y corregir tus datos, cambiar tus permisos de notificaciones y eliminar tu cuenta desde la app, o pedirlo en caja.'],
];

export default function TermsScreen() {
  return (
    <Screen header={<Header back bell={false} title="Términos y uso de datos" />}>
      {SECTIONS.map(([title, body]) => (
        <Card key={title} style={{ gap: 6 }}>
          <T style={{ fontFamily: fonts.heavy, fontSize: 16 }}>{title}</T>
          <T style={{ color: colors.textMuted, lineHeight: 21 }}>{body}</T>
        </Card>
      ))}
      <T style={{ color: colors.textMuted, fontSize: 12 }}>Versión 2026-12 (borrador).</T>
    </Screen>
  );
}
