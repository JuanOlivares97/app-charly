import { Feather } from '@expo/vector-icons';
import { useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { Card, ErrorBox, Header, Loading, Screen, SectionTitle, T } from '@/components/ui';
import { api, type CouponTemplate, type MyCoupon } from '@/lib/api';
import { clp, longDate } from '@/lib/format';
import { colors, fonts, radius } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

type CouponsData = { available: CouponTemplate[]; mine: MyCoupon[]; points: number };

function confirm(title: string, message: string): Promise<boolean> {
  if (Platform.OS === 'web') return Promise.resolve(globalThis.confirm?.(`${title}\n\n${message}`) ?? true);
  return new Promise((resolve) =>
    Alert.alert(title, message, [
      { text: 'Cancelar', style: 'cancel', onPress: () => resolve(false) },
      { text: 'Canjear', onPress: () => resolve(true) },
    ]),
  );
}

export default function CouponsScreen() {
  const c = useApi<CouponsData>('/coupons');
  const [busy, setBusy] = useState<number | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function redeem(t: CouponTemplate) {
    const ok = await confirm('Canjear cupón', `${t.name} por ${clp(t.points_cost)} de tu saldo.`);
    if (!ok) return;
    setBusy(t.id);
    setError(null);
    try {
      const r = await api<{ id: number }>(`/coupons/${t.id}/redeem`, { method: 'POST' });
      await c.reload();
      setOpen(r.id);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Screen
      onRefresh={c.reload}
      refreshing={c.loading && Boolean(c.data)}
      header={<Header back title="Cupones" subtitle="Canjea tu saldo por cupones. Muestra su código en caja al pagar." />}>
      {c.error ? <ErrorBox message={c.error} onRetry={c.reload} /> : null}
      {!c.data && !c.error ? <Loading /> : null}
      {c.data ? (
        <>
          <SectionTitle title="Mis cupones" />
          {c.data.mine.length === 0 ? <T style={{ color: colors.textMuted }}>Todavía no tienes cupones activos.</T> : null}
          {c.data.mine.map((m) => (
            <Pressable key={m.id} onPress={() => setOpen(open === m.id ? null : m.id)}>
              <View style={s.mine}>
                <View style={s.activeTag}><Text style={s.activeText}>ACTIVO</Text></View>
                <Text style={s.mineTitle}>{m.name}</Text>
                <T style={s.mineSub}>
                  {m.template?.description ? `${m.template.description} · ` : ''}Vence {longDate(m.expires_on)}
                </T>
                <Text style={s.mineStores}>{m.template?.stores ?? 'Súper Charly y Bomba de Charly'}</Text>
                {open === m.id ? (
                  <View style={s.qrBox}>
                    <QRCode value={m.code} size={170} color={colors.primaryDark} backgroundColor="#FFFFFF" />
                    <T style={{ marginTop: 8, fontFamily: fonts.heavy }}>{m.code}</T>
                    <T style={{ fontSize: 12.5, color: colors.textMuted }}>Muéstralo al cajero junto con tu QR</T>
                  </View>
                ) : (
                  <Text style={s.tapHint}>Toca para ver el código</Text>
                )}
              </View>
            </Pressable>
          ))}

          <SectionTitle title="Canjea tu saldo" />
          {error ? <T style={{ color: colors.danger }}>{error}</T> : null}
          {c.data.available.length === 0 ? <T style={{ color: colors.textMuted }}>No hay cupones para canjear por ahora.</T> : null}
          {c.data.available.map((t) => {
            const enough = c.data!.points >= t.points_cost;
            return (
              <Card key={t.id} style={s.tmpl}>
                <View style={s.tmplIcon}><Feather name="tag" size={20} color={colors.primary} /></View>
                <View style={{ flex: 1 }}>
                  <Text style={s.tmplTitle}>{t.name}</Text>
                  {t.description ? <T style={s.tmplSub}>{t.description}</T> : null}
                  <Text style={s.tmplCost}>Cuesta {clp(t.points_cost)} de tu saldo</Text>
                </View>
                <Pressable
                  style={[s.redeemBtn, !enough && { opacity: 0.4 }]}
                  disabled={!enough || busy !== null}
                  onPress={() => redeem(t)}>
                  <Text style={s.redeemText}>{busy === t.id ? '…' : 'Canjear'}</Text>
                </Pressable>
              </Card>
            );
          })}
          <T style={s.legal}>Tienes {clp(c.data.points)} de saldo. Los cupones no aplican a tabaco.</T>
        </>
      ) : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  mine: { backgroundColor: colors.primary, borderRadius: radius.lg, padding: 18, gap: 6 },
  activeTag: { alignSelf: 'flex-start', backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 2 },
  activeText: { fontFamily: fonts.heavy, fontSize: 11.5, color: colors.primaryDark },
  mineTitle: { fontFamily: fonts.title, fontSize: 23, color: colors.white },
  mineSub: { color: 'rgba(255,255,255,0.88)', fontSize: 13.5 },
  mineStores: { fontFamily: fonts.heavy, color: colors.white, fontSize: 13.5 },
  tapHint: { color: colors.accent, fontFamily: fonts.bold, fontSize: 13, marginTop: 4 },
  qrBox: { backgroundColor: colors.white, borderRadius: radius.md, alignItems: 'center', padding: 16, marginTop: 8 },
  tmpl: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  tmplIcon: { width: 44, height: 44, borderRadius: 12, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  tmplTitle: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  tmplSub: { fontSize: 12.5, color: colors.textMuted },
  tmplCost: { fontFamily: fonts.heavy, fontSize: 12.5, color: colors.text, marginTop: 2 },
  redeemBtn: { borderWidth: 2, borderColor: colors.primary, borderRadius: radius.pill, paddingHorizontal: 16, paddingVertical: 9 },
  redeemText: { fontFamily: fonts.heavy, color: colors.primary, fontSize: 15 },
  legal: { fontSize: 13, color: colors.textMuted, textAlign: 'center' },
});
