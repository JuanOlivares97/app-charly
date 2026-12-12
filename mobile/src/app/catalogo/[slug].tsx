import { useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, View } from 'react-native';

import { ProductCard } from '@/components/product-card';
import { ErrorBox, Header, T } from '@/components/ui';
import { api, type Category, type Product } from '@/lib/api';
import { colors } from '@/lib/theme';

export default function CategoryScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async (p: number) => {
    setLoading(true);
    try {
      const r = await api<{ items: Product[]; total: number }>(`/catalog/products?category=${slug}&page=${p}&page_size=30`);
      setItems((prev) => (p === 1 ? r.items : [...prev, ...r.items]));
      setTotal(r.total);
      setPage(p);
      setError(null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [slug]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- carga inicial
    load(1);
    api<Category[]>('/catalog/categories').then((cs) => setName(cs.find((c) => c.slug === slug)?.name ?? '')).catch(() => {});
  }, [load, slug]);

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <Header back title={name || 'Catálogo'} subtitle={total ? `${total} productos · precios del local` : undefined} />
      {error ? <View style={{ padding: 18 }}><ErrorBox message={error} onRetry={() => load(1)} /></View> : null}
      <FlatList
        data={items}
        keyExtractor={(p) => String(p.id)}
        numColumns={2}
        columnWrapperStyle={s.row}
        contentContainerStyle={s.list}
        renderItem={({ item }) => <View style={{ width: '48%' }}><ProductCard p={item} /></View>}
        onEndReachedThreshold={0.4}
        onEndReached={() => !loading && items.length < total && load(page + 1)}
        ListEmptyComponent={!loading && !error ? <T style={{ color: colors.textMuted }}>Aún no hay productos en esta categoría.</T> : undefined}
        ListFooterComponent={loading ? <ActivityIndicator color={colors.primary} style={{ margin: 20 }} /> : undefined}
      />
    </View>
  );
}

const s = StyleSheet.create({
  list: { padding: 18, gap: 12 },
  row: { justifyContent: 'space-between' },
});
