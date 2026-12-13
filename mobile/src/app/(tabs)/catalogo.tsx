import { Feather, MaterialCommunityIcons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { ProductCard } from '@/components/product-card';
import { Badge18, Card, ErrorBox, Header, Loading, Screen, SectionTitle, T } from '@/components/ui';
import { api, type Category, type Product } from '@/lib/api';
import { colors, fonts, radius } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function CatalogScreen() {
  const cats = useApi<Category[]>('/catalog/categories');
  const [q, setQ] = useState('');
  const [results, setResults] = useState<Product[] | null>(null);
  const [featured, setFeatured] = useState<Product[]>([]);

  useEffect(() => {
    api<{ items: Product[] }>('/catalog/products?category=bebidas&page_size=6').then((r) => setFeatured(r.items)).catch(() => {});
  }, []);

  useEffect(() => {
    const term = q.trim();
    const t = setTimeout(() => {
      if (term.length < 2) return setResults(null);
      api<{ items: Product[] }>(`/catalog/products?q=${encodeURIComponent(term)}&page_size=40`)
        .then((r) => setResults(r.items))
        .catch(() => setResults([]));
    }, term.length < 2 ? 0 : 300);
    return () => clearTimeout(t);
  }, [q]);

  return (
    <Screen header={<Header title="Catálogo" />}>
      <View style={s.search}>
        <Feather name="search" size={18} color={colors.textMuted} />
        <TextInput value={q} onChangeText={setQ} placeholder="Busca un producto" placeholderTextColor="#8A8FA8"
          style={s.searchInput} returnKeyType="search" />
        {q ? <Feather name="x" size={18} color={colors.textMuted} onPress={() => setQ('')} /> : null}
        <Pressable onPress={() => router.push('/consultor')} hitSlop={8} accessibilityRole="button"
          accessibilityLabel="Consultor de precios: escanear un código de barras">
          <MaterialCommunityIcons name="barcode-scan" size={22} color={colors.primary} />
        </Pressable>
      </View>

      {!results ? (
        <Card style={s.checker} onPress={() => router.push('/consultor')}>
          <View style={s.checkerIcon}>
            <MaterialCommunityIcons name="barcode-scan" size={26} color={colors.accent} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={s.checkerTitle}>Consultor de precios</Text>
            <T style={s.catSub}>Escanea un producto y mira su precio y ofertas de hoy</T>
          </View>
          <Feather name="chevron-right" size={22} color={colors.textMuted} />
        </Card>
      ) : null}

      {results ? (
        <>
          <SectionTitle title={`Resultados (${results.length})`} />
          {results.length === 0 ? <T style={{ color: colors.textMuted }}>No encontramos productos con “{q}”.</T> : null}
          <View style={s.grid}>{results.map((p) => <View key={p.id} style={{ width: '48%' }}><ProductCard p={p} /></View>)}</View>
        </>
      ) : (
        <>
          <SectionTitle title="Categorías" />
          {cats.error ? <ErrorBox message={cats.error} onRetry={cats.reload} /> : null}
          {!cats.data && !cats.error ? <Loading /> : null}
          <View style={s.grid}>
            {(cats.data ?? []).map((c) => (
              <Card key={c.slug} style={s.cat} onPress={() => router.push({ pathname: '/catalogo/[slug]', params: { slug: c.slug } })}>
                <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 6 }}>
                  <Text style={s.catName}>{c.name}</Text>
                  {c.adults_only ? <Badge18 /> : null}
                </View>
                {c.subtitle ? <T style={s.catSub}>{c.subtitle}</T> : null}
              </Card>
            ))}
          </View>
          {featured.length ? (
            <>
              <SectionTitle title="Bebidas" action="Precios del local" />
              <View style={s.grid}>{featured.map((p) => <View key={p.id} style={{ width: '48%' }}><ProductCard p={p} /></View>)}</View>
            </>
          ) : null}
        </>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: colors.white, borderRadius: radius.pill, borderWidth: 1.5, borderColor: colors.border, paddingHorizontal: 16, height: 50 },
  searchInput: { flex: 1, fontFamily: fonts.regular, fontSize: 16, color: colors.text },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 12 },
  cat: { width: '48%', minHeight: 82, justifyContent: 'center' },
  catName: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text, flexShrink: 1 },
  catSub: { fontSize: 12.5, color: colors.textMuted, marginTop: 2 },
  checker: { flexDirection: 'row', alignItems: 'center', gap: 12, marginTop: 12 },
  checkerIcon: { width: 46, height: 46, borderRadius: 12, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  checkerTitle: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
});
