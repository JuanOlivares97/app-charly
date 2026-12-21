import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';

import { BannerCarousel } from '@/components/banner-carousel';
import { MissionCards } from '@/components/mission-cards';
import { Card, Header, OfferCard, Screen, SectionTitle, T } from '@/components/ui';
import { type MyCoupon, type Offer, type Wallet } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { offersAsBanners, useBanners } from '@/lib/banners';
import { clp, superClienteDiscount } from '@/lib/format';
import { useMissions } from '@/lib/missions';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function HomeScreen() {
  const { profile, welcomePoints, clearWelcome } = useAuth();
  const superCliente = superClienteDiscount(profile);
  const wallet = useApi<Wallet>('/wallet');
  const offers = useApi<Offer[]>('/offers');
  const coupons = useApi<{ mine: MyCoupon[] }>('/coupons');
  const banners = useBanners();
  const missions = useMissions();
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (welcomePoints > 0) {
      Alert.alert('¡Bienvenido a Súper Charly!', `Te regalamos ${clp(welcomePoints)} de saldo para tu próxima compra.`);
      clearWelcome();
    }
  }, [welcomePoints, clearWelcome]);

  async function refresh() {
    setRefreshing(true);
    await Promise.all([wallet.reload(), offers.reload(), coupons.reload(), banners.refetch(), missions.reload()]);
    setRefreshing(false);
  }

  const firstCoupon = coupons.data?.mine?.[0];
  const slides = banners.data?.length ? banners.data : offersAsBanners(offers.data ?? []);
  const points = wallet.data ? wallet.data.points.toLocaleString('es-CL').replace(/,/g, '.') : wallet.error ? '—' : '…';

  return (
    <Screen
      refreshing={refreshing}
      onRefresh={refresh}
      header={
        <Header
          lead={
            <>
              <Text style={s.hello} numberOfLines={1}>Hola, {profile?.first_name}</Text>
              <Text style={s.points}>
                Tienes <Text style={s.pointsNum}>{points}</Text> Charly Points
              </Text>
            </>
          }
        />
      }>
      <BannerCarousel banners={slides} loading={banners.isLoading || (!offers.data && !offers.error)} />
      {missions.data?.length ? (
        <>
          <SectionTitle title="Tus misiones" />
          <MissionCards missions={missions.data} />
        </>
      ) : null}
      {superCliente ? (
        <View style={s.superCliente}>
          <View style={s.pct}>
            <Text style={s.pctText}>{String(profile?.super_cliente_discount).replace('.', ',')}%</Text>
          </View>
          <T style={s.superText}>
            <Text style={{ fontFamily: fonts.heavy }}>Eres Super Cliente. </Text>
            Tienes {superCliente} cada vez que te identificas en caja.
          </T>
        </View>
      ) : null}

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
  hello: { fontFamily: fonts.heavy, fontSize: 24, color: colors.white },
  points: { fontFamily: fonts.regular, fontSize: 16, color: 'rgba(255,255,255,0.95)', marginTop: 2 },
  pointsNum: { fontFamily: fonts.heavy, fontSize: 17.5, color: colors.accent },
  superCliente: { backgroundColor: colors.primaryDark, borderRadius: 22, padding: 16, flexDirection: 'row', alignItems: 'center', gap: 14 },
  pct: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.accent, alignItems: 'center', justifyContent: 'center' },
  pctText: { fontFamily: fonts.heavy, color: colors.primaryDark, fontSize: 15 },
  superText: { color: colors.white, flex: 1, fontSize: 14.5, lineHeight: 20 },
  couponCard: { backgroundColor: colors.primary },
  couponTitle: { fontFamily: fonts.title, color: colors.white, fontSize: 20 },
  couponSub: { color: 'rgba(255,255,255,0.85)', fontSize: 13.5, marginTop: 4 },
});
