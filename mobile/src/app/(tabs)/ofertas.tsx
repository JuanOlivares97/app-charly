import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Chip, ErrorBox, Header, Loading, OfferCard, Screen, T } from '@/components/ui';
import { type Offer, type Store } from '@/lib/api';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

const ICONS = {
  super: require('@/assets/brand/supercharly_icono.png'),
  bomba: require('@/assets/brand/bomba_icono.png'),
};

export default function OffersScreen() {
  const offers = useApi<Offer[]>('/offers');
  const stores = useApi<Store[]>('/stores');
  const [filter, setFilter] = useState<number | null>(null);

  const groups = useMemo(() => {
    const list = (stores.data ?? []).filter((st) => filter === null || st.id === filter);
    return list
      .map((st) => ({ store: st, items: (offers.data ?? []).filter((o) => o.store_id === st.id) }))
      .filter((g) => g.items.length > 0 || filter !== null);
  }, [offers.data, stores.data, filter]);

  return (
    <Screen
      onRefresh={offers.reload}
      refreshing={offers.loading && Boolean(offers.data)}
      header={<Header title="Ofertas" subtitle="Promociones vigentes en tus locales." />}>
      <View style={s.chips}>
        <Chip label="Todos" active={filter === null} onPress={() => setFilter(null)} />
        {(stores.data ?? []).map((st) => (
          <Chip key={st.id} label={st.kind === 'bomba' ? 'Bomba' : st.name} active={filter === st.id} onPress={() => setFilter(st.id)} />
        ))}
      </View>
      {offers.error ? <ErrorBox message={offers.error} onRetry={offers.reload} /> : null}
      {!offers.data && !offers.error ? <Loading /> : null}
      {offers.data && groups.length === 0 ? <T style={{ color: colors.textMuted }}>No hay ofertas vigentes por ahora.</T> : null}
      {groups.map(({ store, items }) => (
        <View key={store.id} style={{ gap: 12 }}>
          <View style={s.storeRow}>
            {store.kind === 'bomba' ? (
              <View style={s.storeIcon}><Image source={ICONS.bomba} style={{ width: 20, height: 20 }} /></View>
            ) : null}
            <Text style={s.storeTitle}>{store.name}</Text>
          </View>
          {items.length === 0 ? <T style={{ color: colors.textMuted }}>Sin ofertas en este local por ahora.</T> : null}
          <View style={s.grid}>
            {items.map((o) => (
              <OfferCard key={o.id} offer={o} width="48%" onPress={() => router.push({ pathname: '/ofertas/[id]', params: { id: String(o.id) } })} />
            ))}
          </View>
        </View>
      ))}
      {(offers.data ?? []).some((o) => o.is_alcohol) ? (
        <T style={s.legal}>Advertencia: el consumo excesivo de alcohol es dañino para la salud (Ley 21.363). Venta solo a mayores de 18 años.</T>
      ) : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  chips: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  storeRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 },
  storeIcon: { width: 28, height: 28, borderRadius: 6, backgroundColor: colors.primaryDark, alignItems: 'center', justifyContent: 'center' },
  storeTitle: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 12 },
  legal: { fontSize: 12, color: colors.textMuted, marginTop: 8 },
});
