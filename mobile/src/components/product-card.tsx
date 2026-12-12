import { StyleSheet, Text } from 'react-native';

import { Card, Photo, T } from '@/components/ui';
import { type Product } from '@/lib/api';
import { clp } from '@/lib/format';
import { colors, fonts } from '@/lib/theme';

export function ProductCard({ p }: { p: Product }) {
  return (
    <Card style={s.product}>
      <Photo uri={p.image_url} />
      <T style={s.productName} numberOfLines={2}>{p.name}</T>
      <Text style={s.price}>{clp(p.price)}</Text>
    </Card>
  );
}

const s = StyleSheet.create({
  product: { padding: 10, gap: 6 },
  productName: { fontFamily: fonts.bold, fontSize: 13.5, minHeight: 36 },
  price: { fontFamily: fonts.heavy, fontSize: 17, color: colors.primary },
});
