import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { memo, useCallback, useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { Button, ErrorBox, Header, Loading, T } from '@/components/ui';
import { type Purchase } from '@/lib/api';
import { clp, monthLabel, shortDate, signedClp } from '@/lib/format';
import { isBomba, refreshPurchases, refreshPurchasesIfStale, usePurchases } from '@/lib/purchases';
import { colors, fonts, radius } from '@/lib/theme';

const ICONS = {
  super: require('@/assets/brand/supercharly_icono.png'),
  bomba: require('@/assets/brand/bomba_icono.png'),
};

type Row = { purchase: Purchase; month: string | null; first: boolean; last: boolean };

const PurchaseRow = memo(function PurchaseRow({ purchase: p, month, first, last }: Row) {
  const bomba = isBomba(p);
  return (
    <View>
      {month ? <Text style={s.month}>{month}</Text> : null}
      <Pressable
        onPress={() => router.push(`/compras/${p.id}`)}
        style={({ pressed }) => [s.row, first && s.rowFirst, last && s.rowLast, !first && s.rowBorder, pressed && { opacity: 0.7 }]}
        accessibilityRole="button"
        accessibilityLabel={`${p.is_refund ? 'Devolución' : 'Compra'} de ${clp(Math.abs(p.total))}, ${shortDate(p.date)}, ${p.store ?? ''}`}>
        <View style={[s.icon, bomba && { backgroundColor: colors.primaryDark }]}>
          <Image source={bomba ? ICONS.bomba : ICONS.super} style={{ width: 24, height: 24 }} contentFit="contain" />
        </View>
        <View style={{ flex: 1 }}>
          <Text style={s.name}>{p.is_refund ? 'Devolución' : 'Compra'} de {clp(Math.abs(p.total))}</Text>
          <T style={s.sub} numberOfLines={1}>
            {shortDate(p.date)}{p.store ? ` · ${p.store}` : ''} · {p.items_count} {p.items_count === 1 ? 'producto' : 'productos'}
          </T>
        </View>
        {p.points ? <Text style={[s.points, p.points < 0 && { color: colors.text }]}>{signedClp(p.points)}</Text> : null}
        <Feather name="chevron-right" size={18} color={colors.textMuted} />
      </Pressable>
    </View>
  );
});

export default function PurchasesScreen() {
  const q = usePurchases();
  const [pulling, setPulling] = useState(false);

  // Al volver a entrar, si lo guardado tiene más de un minuto, se pide solo la primera página.
  useEffect(() => {
    refreshPurchasesIfStale();
  }, []);

  const months = q.data?.pages[0]?.months ?? 12;

  // Aplana las páginas y marca el primer elemento de cada mes para poner su título.
  const rows = useMemo<Row[]>(() => {
    const items = q.data?.pages.flatMap((pg) => pg.items) ?? [];
    return items.map((purchase, i) => {
      const month = monthLabel(purchase.date);
      const prev = i > 0 ? monthLabel(items[i - 1].date) : null;
      const next = i < items.length - 1 ? monthLabel(items[i + 1].date) : null;
      return { purchase, month: month !== prev ? month : null, first: month !== prev, last: month !== next };
    });
  }, [q.data]);

  const onEnd = useCallback(() => {
    // Solo una página a la vez, y nunca si la última falló (evita reintentos en bucle al hacer scroll).
    if (q.hasNextPage && !q.isFetchingNextPage && !q.isFetchNextPageError) q.fetchNextPage();
  }, [q]);

  const onRefresh = useCallback(async () => {
    setPulling(true);
    try {
      await refreshPurchases();
    } finally {
      setPulling(false);
    }
  }, []);

  return (
    <View style={s.screen}>
      <Header back bell={false} title="Mis compras" subtitle={`Tus compras de los últimos ${months} meses en Súper Charly y Bomba de Charly.`} />
      <FlatList
        data={rows}
        keyExtractor={(r) => String(r.purchase.id)}
        renderItem={({ item }) => <PurchaseRow {...item} />}
        contentContainerStyle={s.content}
        onEndReached={onEnd}
        onEndReachedThreshold={0.5}
        initialNumToRender={12}
        maxToRenderPerBatch={10}
        windowSize={7}
        removeClippedSubviews
        refreshControl={<RefreshControl refreshing={pulling} onRefresh={onRefresh} tintColor={colors.primary} />}
        ListEmptyComponent={
          q.isPending ? (
            <Loading />
          ) : q.isError ? (
            <ErrorBox message={q.error.message} onRetry={() => q.refetch()} />
          ) : (
            <View style={s.empty}>
              <Feather name="shopping-bag" size={28} color={colors.textMuted} />
              <T style={s.emptyText}>Aún no tienes compras en los últimos {months} meses. Identifícate en caja para que queden aquí.</T>
              <Button title="Identificarme en caja" onPress={() => router.push('/identificarme')} style={{ alignSelf: 'stretch' }} />
            </View>
          )
        }
        ListFooterComponent={
          q.isFetchingNextPage ? (
            <ActivityIndicator color={colors.primary} style={{ marginVertical: 18 }} />
          ) : q.isFetchNextPageError ? (
            <Button title="No pudimos cargar más. Reintentar" variant="ghost" onPress={() => q.fetchNextPage()} style={{ marginTop: 12 }} />
          ) : rows.length > 0 && !q.hasNextPage ? (
            <T style={s.end}>Eso es todo de los últimos {months} meses.</T>
          ) : undefined
        }
      />
    </View>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 18, paddingBottom: 40 },
  month: { fontFamily: fonts.heavy, fontSize: 15, color: colors.textMuted, marginTop: 14, marginBottom: 8, marginLeft: 4, textTransform: 'capitalize' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: colors.card, paddingHorizontal: 14, paddingVertical: 12 },
  rowFirst: { borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg, paddingTop: 14 },
  rowLast: { borderBottomLeftRadius: radius.lg, borderBottomRightRadius: radius.lg, paddingBottom: 14 },
  rowBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  icon: { width: 40, height: 40, borderRadius: 11, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  name: { fontFamily: fonts.heavy, fontSize: 15.5, color: colors.text },
  sub: { fontSize: 12.5, color: colors.textMuted },
  points: { fontFamily: fonts.heavy, fontSize: 15, color: colors.primary },
  empty: { backgroundColor: colors.card, borderRadius: radius.lg, padding: 20, alignItems: 'center', gap: 12 },
  emptyText: { textAlign: 'center', color: colors.textMuted },
  end: { textAlign: 'center', color: colors.textMuted, fontSize: 12.5, marginTop: 18 },
});
