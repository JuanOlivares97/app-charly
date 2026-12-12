import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Button, Card, ErrorBox, Header, OfferCard, Screen, SectionTitle, T } from '@/components/ui';
import { type MyCoupon, type Offer, type Wallet } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clp } from '@/lib/format';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function HomeScreen() {
  const { profile, welcomePoints, clearWelcome } = useAuth();
  const wallet = useApi<Wallet>('/wallet');
  const offers = useApi<Offer[]>('/offers');
  const coupons = useApi<{ mine: MyCoupon[] }>('/coupons');
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (welcomePoints > 0) {
      Alert.alert('¡Bienvenido a Súper Charly!', `Te regalamos ${clp(welcomePoints)} de saldo para tu próxima compra.`);
      clearWelcome();
    }
  }, [welcomePoints, clearWelcome]);

  async function refresh() {
    setRefreshing(true);
    await Promise.all([wallet.reload(), offers.reload(), coupons.reload()]);
    setRefreshing(false);
  }

  const firstCoupon = coupons.data?.mine?.[0];

  return (
    <Screen
      refreshing={refreshing}
      onRefresh={refresh}
      contentStyle={{ paddingTop: 0 }}
      header={
        <Header>
          <Text style={s.hello}>Hola, {profile?.first_name}</Text>
          <Card style={s.walletCard}>
            <View style={s.walletRow}>
              <View>
                <T style={s.walletLabel}>Tu saldo en la billetera</T>
                <Text style={s.balance}>{wallet.data ? clp(wallet.data.balance) : wallet.error ? '—' : '…'}</Text>
              </View>
              <Pressable onPress={() => router.push('/billetera')} hitSlop={8}>
                <Text style={s.link}>Ver movimientos</Text>
              </Pressable>
            </View>
            <Button title="Identificarme en caja" variant="accent" icon="maximize" onPress={() => router.push('/identificarme')} />
          </Card>
        </Header>
      }>
      {wallet.error ? <ErrorBox message={wallet.error} onRetry={wallet.reload} /> : null}
      <View style={s.superCliente}>
        <View style={s.pct}>
          <Text style={s.pctText}>{profile?.super_cliente_discount ?? 10}%</Text>
        </View>
        <T style={s.superText}>
          <Text style={{ fontFamily: fonts.heavy }}>Eres Super Cliente. </Text>
          Tienes {profile?.super_cliente_discount ?? 10}% de descuento cada vez que te identificas en caja.
        </T>
      </View>

      <SectionTitle title="Ofertas de la semana" action="Ver todas" onAction={() => router.push('/ofertas')} />
      {offers.data && offers.data.length === 0 ? <T style={{ color: colors.textMuted }}>No hay ofertas vigentes por ahora.</T> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 12, paddingRight: 8 }}>
        {(offers.data ?? []).slice(0, 8).map((o) => (
          <OfferCard key={o.id} offer={o} width={168} onPress={() => router.push({ pathname: '/ofertas/[id]', params: { id: String(o.id) } })} />
        ))}
      </ScrollView>

      <SectionTitle title="Tus cupones" action="Ver cupones" onAction={() => router.push('/cupones')} />
      <Card onPress={() => router.push('/cupones')} style={s.couponCard}>
        {firstCoupon ? (
          <>
            <Text style={s.couponTitle}>{firstCoupon.name}</Text>
            <T style={s.couponSub}>Activo · se aplica al identificarte en caja</T>
          </>
        ) : (
          <>
            <Text style={s.couponTitle}>Canjea tu saldo por cupones</Text>
            <T style={s.couponSub}>Descuentos y productos gratis en tus locales</T>
          </>
        )}
      </Card>
    </Screen>
  );
}

const s = StyleSheet.create({
  hello: { fontFamily: fonts.heavy, fontSize: 22, color: colors.white, marginTop: 12, marginBottom: 14 },
  walletCard: { gap: 14, marginBottom: -8 },
  walletRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end' },
  walletLabel: { fontSize: 13.5, color: colors.textMuted },
  balance: { fontFamily: fonts.heavy, fontSize: 36, color: colors.text },
  link: { fontFamily: fonts.heavy, color: colors.primary, textDecorationLine: 'underline', marginBottom: 8 },
  superCliente: { backgroundColor: colors.primaryDark, borderRadius: 22, padding: 16, flexDirection: 'row', alignItems: 'center', gap: 14, marginTop: 18 },
  pct: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.accent, alignItems: 'center', justifyContent: 'center' },
  pctText: { fontFamily: fonts.heavy, color: colors.primaryDark, fontSize: 15 },
  superText: { color: colors.white, flex: 1, fontSize: 14.5, lineHeight: 20 },
  couponCard: { backgroundColor: colors.primary },
  couponTitle: { fontFamily: fonts.title, color: colors.white, fontSize: 20 },
  couponSub: { color: 'rgba(255,255,255,0.85)', fontSize: 13.5, marginTop: 4 },
});
