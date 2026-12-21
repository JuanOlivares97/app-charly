import { Image } from 'expo-image';
import { useLocalSearchParams } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';

import { ProductCard } from '@/components/product-card';
import { Card, ErrorBox, Header, Loading, Photo, PriceTag, Screen, SectionTitle, T } from '@/components/ui';
import { type Offer, type Product } from '@/lib/api';
import { OFFER_RATIO } from '@/lib/image-sizes';
import { colors, fonts, radius } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function OfferDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const o = useApi<Offer & { products: Product[] }>(`/offers/${id}`);
  return (
    <Screen header={<Header back title={o.data?.store_name ?? 'Oferta'} />}>
      {o.error ? <ErrorBox message={o.error} onRetry={o.reload} /> : null}
      {!o.data && !o.error ? <Loading /> : null}
      {o.data ? (
        <>
          <Card style={{ gap: 10 }}>
            {o.data.art_url ? (
              <Image source={{ uri: o.data.art_url }} style={s.art} contentFit="cover" transition={150} accessible={false} />
            ) : (
              <Photo uri={o.data.image_url} style={{ aspectRatio: 1.6 }} />
            )}
            <Text style={s.name}>{o.data.name}</Text>
            <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
              <PriceTag label={o.data.price_label} />
              {o.data.detail_label ? <T style={{ color: colors.textMuted }}>{o.data.detail_label}</T> : null}
            </View>
            <T style={{ color: colors.textMuted, fontSize: 13.5 }}>Se aplica sola en caja en {o.data.store_name}.</T>
            {o.data.warning ? <T style={s.warning}>{o.data.warning}</T> : null}
          </Card>
          {o.data.products.length ? <SectionTitle title="Productos de la oferta" /> : null}
          <View style={s.grid}>
            {o.data.products.map((p) => (
              <View key={p.id} style={{ width: '48%' }}><ProductCard p={p} /></View>
            ))}
          </View>
        </>
      ) : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  art: { width: '100%', aspectRatio: OFFER_RATIO, borderRadius: radius.md, backgroundColor: colors.placeholder },
  name: { fontFamily: fonts.title, fontSize: 24, color: colors.text },
  warning: { fontFamily: fonts.bold, fontSize: 12.5, color: colors.text, backgroundColor: '#FFF6D6', padding: 10, borderRadius: 10 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 12 },
});
