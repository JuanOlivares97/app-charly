import { Card, Header, Screen, T } from '@/components/ui';
import { colors, fonts } from '@/lib/theme';

const FAQ = [
  ['¿Cómo sumo saldo?', 'Antes de pagar, toca "Identificarme en caja" y muestra tu QR al cajero. Sumas $1 por cada $1.000.'],
  ['¿Cómo uso mi saldo?', 'Dile al cajero que quieres usar tu saldo. Se descuenta al final, sobre el total de la compra.'],
  ['¿Y el 10% Super Cliente?', 'Se aplica solo al identificarte con tu QR. No se suma al descuento de Colaborador.'],
  ['No tengo señal en la caja', 'Dile tu RUT al cajero para que te busque.'],
  ['Mis puntos no aparecen', 'Pueden tardar unos minutos. Si no aparecen, pide ayuda en caja con tu boleta.'],
];

export default function HelpScreen() {
  return (
    <Screen header={<Header back bell={false} title="Ayuda" />}>
      {FAQ.map(([q, a]) => (
        <Card key={q} style={{ gap: 6 }}>
          <T style={{ fontFamily: fonts.heavy, fontSize: 16 }}>{q}</T>
          <T style={{ color: colors.textMuted, lineHeight: 21 }}>{a}</T>
        </Card>
      ))}
    </Screen>
  );
}
