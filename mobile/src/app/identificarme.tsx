import { useEffect, useState } from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { Card, ErrorBox, Header, Loading, Screen, T } from '@/components/ui';
import { api, type Wallet } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clp, superClienteDiscount } from '@/lib/format';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

type Qr = { qr_value: string; display_code: string; rut: string };

export default function IdentifyScreen() {
  const qr = useApi<Qr>('/me/qr');
  const wallet = useApi<Wallet>('/wallet');
  const superCliente = superClienteDiscount(useAuth().profile);
  const [useBalance, setUseBalance] = useState(false);

  useEffect(() => {
    api('/events', { method: 'POST', body: { type: 'open_qr' } }).catch(() => {});
  }, []);

  return (
    <Screen header={<Header back title="Identifícate en caja" subtitle={superCliente ? `Así sumas saldo y se aplica tu ${superCliente}.` : 'Así sumas saldo en cada compra.'} />}>
      <Card style={s.qrCard}>
        {qr.error ? <ErrorBox message={qr.error} onRetry={qr.reload} /> : null}
        {!qr.data && !qr.error ? <Loading /> : null}
        {qr.data ? (
          <>
            <QRCode value={qr.data.qr_value} size={200} color={colors.primaryDark} backgroundColor="#FFFFFF" ecl="M" />
            <Text style={s.show}>Muestra este código al cajero</Text>
            <T style={s.code}>
              Código: <Text style={{ fontFamily: fonts.heavy }}>{qr.data.display_code}</Text>
            </T>
          </>
        ) : null}
      </Card>
      <Card style={s.balanceRow}>
        <View style={{ flex: 1 }}>
          <Text style={s.balanceTitle}>Usar mi saldo en esta compra</Text>
          <T style={s.balanceSub}>
            {useBalance
              ? 'Dile al cajero que quieres usar tu saldo: se descuenta al final, sobre el total.'
              : `Tienes ${wallet.data ? clp(wallet.data.balance) : '…'} de descuento disponible`}
          </T>
        </View>
        <Switch value={useBalance} onValueChange={setUseBalance} trackColor={{ true: colors.primary, false: colors.border }}
          thumbColor={colors.white} disabled={!wallet.data?.balance} />
      </Card>
      {qr.data ? (
        <T style={s.noSignal}>
          ¿Sin señal? Dile tu RUT al cajero: <Text style={{ fontFamily: fonts.heavy }}>{qr.data.rut}</Text>
        </T>
      ) : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  qrCard: { alignItems: 'center', paddingVertical: 28, gap: 12 },
  show: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text, marginTop: 10 },
  code: { fontSize: 14 },
  balanceRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  balanceTitle: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  balanceSub: { fontSize: 13.5, color: colors.textMuted, marginTop: 2 },
  noSignal: { textAlign: 'center', color: colors.textMuted, fontSize: 14 },
});
