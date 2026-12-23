import { router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AccountActions } from '@/components/account-drawer';
import { Card, ErrorBox, Loading, Screen, T } from '@/components/ui';
import { type Wallet } from '@/lib/api';
import { clp, longDate, shortDate, signedClp } from '@/lib/format';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function WalletScreen() {
  const insets = useSafeAreaInsets();
  const w = useApi<Wallet>('/wallet');
  const data = w.data;
  return (
    <Screen
      onRefresh={w.reload}
      refreshing={w.loading && Boolean(data)}
      header={
        <View style={[s.header, { paddingTop: insets.top + 18 }]}>
          <View style={s.titleRow}>
            <Text style={s.title}>Mi billetera</Text>
            <AccountActions />
          </View>
          <Text style={s.label}>Saldo disponible</Text>
          <Text style={s.balance}>{data ? clp(data.balance) : '…'}</Text>
          <Text style={s.sub}>Lo usas como descuento en Súper Charly y en Bomba de Charly.</Text>
        </View>
      }>
      {w.error ? <ErrorBox message={w.error} onRetry={w.reload} /> : null}
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <Card style={s.info}>
          <T style={s.infoLabel}>Cómo sumas</T>
          <Text style={s.infoValue}>{data?.rules.earn_text ?? '$1 por cada $1.000 de compra'}</Text>
        </Card>
        <Card style={s.info}>
          <T style={s.infoLabel}>Cuándo vence</T>
          <Text style={s.infoValue}>{data?.rules.expiry_text ?? 'Tras 6 meses sin usarlo'}</Text>
          {data?.expires_on ? <T style={s.infoSmall}>Si no lo usas: {longDate(data.expires_on)}</T> : null}
        </Card>
      </View>
      <Card>
        <View style={s.movesRow}>
          <Text style={s.movesTitle}>Movimientos</Text>
          <Pressable onPress={() => router.push('/compras')} hitSlop={8}>
            <Text style={s.link}>Ver mis compras</Text>
          </Pressable>
        </View>
        {!data && !w.error ? <Loading /> : null}
        {data && data.moves.length === 0 ? <T style={{ color: colors.textMuted, marginTop: 8 }}>Aún no tienes movimientos. Identifícate en caja para empezar a sumar.</T> : null}
        {(data?.moves ?? []).map((m, i) => (
          <View key={m.id} style={[s.move, i > 0 && s.moveBorder]}>
            <View style={{ flex: 1 }}>
              <Text style={s.moveName}>{m.name}</Text>
              <T style={s.moveSub}>{shortDate(m.date)}{m.store ? ` · ${m.store}` : ''}</T>
            </View>
            <Text style={[s.movePts, m.points < 0 && { color: colors.text }]}>{signedClp(m.points)}</Text>
          </View>
        ))}
      </Card>
      <T style={s.legal}>Las compras de tabaco no suman saldo. El saldo no se puede retirar en efectivo.</T>
    </Screen>
  );
}

const s = StyleSheet.create({
  titleRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  header: { backgroundColor: colors.primary, paddingHorizontal: 18, paddingBottom: 24 },
  title: { fontFamily: fonts.title, fontSize: 30, color: colors.white },
  label: { fontFamily: fonts.heavy, color: colors.white, marginTop: 12, fontSize: 14 },
  balance: { fontFamily: fonts.heavy, fontSize: 52, color: colors.white },
  sub: { fontFamily: fonts.regular, color: 'rgba(255,255,255,0.9)', fontSize: 14.5 },
  info: { flex: 1, gap: 4 },
  infoLabel: { fontSize: 12.5, color: colors.textMuted },
  infoValue: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  infoSmall: { fontSize: 11.5, color: colors.textMuted, marginTop: 4 },
  movesRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  link: { fontFamily: fonts.heavy, fontSize: 14, color: colors.primary, textDecorationLine: 'underline' },
  movesTitle: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text, marginBottom: 4 },
  move: { flexDirection: 'row', alignItems: 'center', paddingVertical: 12, gap: 10 },
  moveBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  moveName: { fontFamily: fonts.heavy, fontSize: 15.5, color: colors.text },
  moveSub: { fontSize: 12.5, color: colors.textMuted },
  movePts: { fontFamily: fonts.heavy, fontSize: 17, color: colors.primary },
  legal: { fontSize: 12.5, color: colors.textMuted, textAlign: 'center' },
});
