import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { Card, ErrorBox, Header, Loading, Screen, T } from '@/components/ui';
import { api, type Wallet } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clp, superClienteDiscount } from '@/lib/format';
import { colors, fonts, radius } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

type Qr = { qr_value: string; display_code: string; rut: string };

export default function IdentifyScreen() {
  const qr = useApi<Qr>('/me/qr');
  const wallet = useApi<Wallet>('/wallet');
  const superCliente = superClienteDiscount(useAuth().profile);
  const [tab, setTab] = useState<'qr' | 'scan'>('qr');
  const [useBalance, setUseBalance] = useState(false);

  useEffect(() => {
    api('/events', { method: 'POST', body: { type: 'open_qr' } }).catch(() => {});
  }, []);

  return (
    <Screen header={<Header back title="Identifícate en caja" subtitle={superCliente ? `Así sumas saldo y se aplica tu ${superCliente}.` : 'Así sumas saldo en cada compra.'} />}>
      <View style={s.segment}>
        <Pressable style={[s.segBtn, tab === 'qr' && s.segActive]} onPress={() => setTab('qr')}>
          <Text style={s.segText}>Mostrar mi QR</Text>
        </Pressable>
        <Pressable style={[s.segBtn, tab === 'scan' && s.segActive]} onPress={() => setTab('scan')}>
          <Text style={s.segText}>Escanear la caja</Text>
        </Pressable>
      </View>

      {tab === 'qr' ? (
        <>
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
        </>
      ) : (
        <Card style={{ gap: 8 }}>
          <Text style={s.balanceTitle}>Muy pronto</Text>
          <T style={s.balanceSub}>
            Podrás escanear el código de la caja con tu cámara. Por ahora, muestra tu QR al cajero.
          </T>
        </Card>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  segment: { flexDirection: 'row', backgroundColor: '#E3E5F0', borderRadius: radius.pill, padding: 5 },
  segBtn: { flex: 1, paddingVertical: 12, borderRadius: radius.pill, alignItems: 'center' },
  segActive: { backgroundColor: colors.white },
  segText: { fontFamily: fonts.heavy, color: colors.primary, fontSize: 15 },
  qrCard: { alignItems: 'center', paddingVertical: 28, gap: 12 },
  show: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text, marginTop: 10 },
  code: { fontSize: 14 },
  balanceRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  balanceTitle: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  balanceSub: { fontSize: 13.5, color: colors.textMuted, marginTop: 2 },
  noSignal: { textAlign: 'center', color: colors.textMuted, fontSize: 14 },
});
