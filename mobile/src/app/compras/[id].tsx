import { Image } from 'expo-image';
import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { Button, Card, ErrorBox, Header, Loading, Screen, T } from '@/components/ui';
import { shareBoletaPdf, useBoletaImage } from '@/lib/boleta';
import { clp, dateTime, qty, signedClp } from '@/lib/format';
import { usePurchase } from '@/lib/purchases';
import { colors, fonts, radius } from '@/lib/theme';

export default function PurchaseScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const q = usePurchase(Number(id));
  const p = q.data;
  // Mientras llega el detalle se muestra la cabecera que ya estaba en la lista.
  const partial = q.isPlaceholderData || !p;
  const products = p?.lines.filter((l) => !l.is_reward) ?? [];
  const rewards = p?.lines.filter((l) => l.is_reward) ?? [];
  // Con boleta electrónica se muestra la boleta tal cual (formato SII); el detalle queda en la otra pestaña.
  const doc = !partial && p.document?.has_pdf ? p.document : null;
  const [tab, setTab] = useState<'boleta' | 'detalle'>('boleta');
  const showBoleta = Boolean(doc) && tab === 'boleta';
  const img = useBoletaImage(Number(id), showBoleta);
  const [sharing, setSharing] = useState(false);

  async function share() {
    if (!doc) return;
    setSharing(true);
    try {
      await shareBoletaPdf(Number(id), `${doc.type} ${doc.folio}.pdf`);
    } catch (e: any) {
      const msg = e?.message ?? 'No pudimos descargar la boleta.';
      if (Platform.OS === 'web') window.alert(msg);
      else Alert.alert('Boleta', msg);
    } finally {
      setSharing(false);
    }
  }

  return (
    <Screen
      header={
        <Header back title={p ? `${p.is_refund ? 'Devolución' : 'Compra'} de ${clp(Math.abs(p.total))}` : 'Compra'}>
          {p ? (
            <Text style={s.headerSub}>
              {dateTime(p.date)}{p.store ? ` · ${p.store}` : ''}
            </Text>
          ) : null}
        </Header>
      }>
      {q.isError ? <ErrorBox message={q.error.message} onRetry={() => q.refetch()} /> : null}

      {p && (p.points || p.points_used) ? (
        <View style={{ flexDirection: 'row', gap: 12 }}>
          {p.points ? (
            <Card style={s.info}>
              <T style={s.infoLabel}>{p.points > 0 ? 'Sumaste' : 'Se descontó'}</T>
              <Text style={[s.infoValue, { color: p.points > 0 ? colors.primary : colors.text }]}>{signedClp(p.points)}</Text>
            </Card>
          ) : null}
          {!partial && p.points_used ? (
            <Card style={s.info}>
              <T style={s.infoLabel}>Usaste de tu saldo</T>
              <Text style={s.infoValue}>{clp(p.points_used)}</Text>
            </Card>
          ) : null}
        </View>
      ) : null}

      {doc ? (
        <View style={s.tabs} accessibilityRole="tablist">
          {(['boleta', 'detalle'] as const).map((t) => (
            <Pressable
              key={t}
              onPress={() => setTab(t)}
              accessibilityRole="tab"
              accessibilityState={{ selected: tab === t }}
              style={[s.tab, tab === t && s.tabOn]}>
              <Text style={[s.tabText, tab === t && s.tabTextOn]}>{t === 'boleta' ? doc.type : 'Detalle'}</Text>
            </Pressable>
          ))}
        </View>
      ) : null}

      {showBoleta && doc ? (
        <>
          <View style={s.paper}>
            {img.data ? (
              <Image
                source={{ uri: img.data.uri }}
                style={{ width: '100%', aspectRatio: img.data.ratio }}
                contentFit="contain"
                accessibilityLabel={`${doc.type} N° ${doc.folio}`}
              />
            ) : img.isError ? (
              <ErrorBox message={img.error.message} onRetry={() => img.refetch()} />
            ) : (
              <View style={{ paddingVertical: 60 }}><Loading /></View>
            )}
          </View>
          <Button title="Descargar o compartir PDF" icon="download" onPress={share} loading={sharing} />
          <T style={s.ref}>{doc.type} N° {doc.folio}. Puedes verificarla en www.sii.cl</T>
        </>
      ) : null}

      {showBoleta ? null : (
      <Card>
        <Text style={s.title}>Productos</Text>
        {partial && !q.isError ? <Loading /> : null}
        {products.map((l, i) => (
          <View key={i} style={[s.line, i > 0 && s.border]}>
            <View style={{ flex: 1 }}>
              <Text style={s.lineName}>{l.name}</Text>
              <T style={s.lineSub}>
                {qty(l.qty)} × {clp(l.unit_price)}{l.discount ? ` · ${Math.round(l.discount * 10) / 10}% dcto.`.replace('.', ',') : ''}
              </T>
            </View>
            <Text style={s.lineTotal}>{clp(l.total)}</Text>
          </View>
        ))}
        {rewards.map((l, i) => (
          <View key={`r${i}`} style={[s.line, s.border]}>
            <View style={s.rewardTag}><Text style={s.rewardTagText}>Descuento</Text></View>
            <Text style={[s.lineName, { flex: 1, color: colors.success }]}>{l.name}</Text>
            <Text style={[s.lineTotal, { color: colors.success }]}>{clp(l.total)}</Text>
          </View>
        ))}
        {p && !partial ? (
          <View style={[s.line, s.totalRow]}>
            <Text style={s.totalLabel}>Total</Text>
            <Text style={s.totalValue}>{clp(p.total)}</Text>
          </View>
        ) : null}
      </Card>

)}

      {!showBoleta && p && !partial && p.payments.length > 0 ? (
        <Card>
          <Text style={s.title}>Cómo pagaste</Text>
          {p.payments.map((pay, i) => (
            <View key={i} style={[s.line, i > 0 && s.border]}>
              <Text style={[s.lineName, { flex: 1 }]}>{pay.method}</Text>
              <Text style={s.lineTotal}>{clp(pay.amount)}</Text>
            </View>
          ))}
          {p.change ? (
            <View style={[s.line, s.border]}>
              <T style={{ flex: 1, color: colors.textMuted }}>Vuelto</T>
              <T style={{ color: colors.textMuted }}>{clp(p.change)}</T>
            </View>
          ) : null}
        </Card>
      ) : null}

      {!partial && p.document === null ? <T style={s.ref}>Esta compra no tiene boleta electrónica.</T> : null}
      {p && !showBoleta ? <T style={s.ref}>{p.reference}</T> : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  headerSub: { fontFamily: fonts.regular, fontSize: 15, color: 'rgba(255,255,255,0.88)', marginTop: 4 },
  info: { flex: 1, gap: 4 },
  infoLabel: { fontSize: 12.5, color: colors.textMuted },
  infoValue: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text },
  title: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text, marginBottom: 4 },
  line: { flexDirection: 'row', alignItems: 'center', paddingVertical: 11, gap: 10 },
  border: { borderTopWidth: 1, borderTopColor: colors.border },
  lineName: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  lineSub: { fontSize: 12.5, color: colors.textMuted },
  lineTotal: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  rewardTag: { backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 },
  rewardTagText: { fontFamily: fonts.heavy, fontSize: 11, color: colors.primaryDark },
  totalRow: { borderTopWidth: 2, borderTopColor: colors.text, marginTop: 4 },
  totalLabel: { fontFamily: fonts.heavy, fontSize: 17, color: colors.text, flex: 1 },
  totalValue: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text },
  ref: { fontSize: 12.5, color: colors.textMuted, textAlign: 'center' },
  tabs: { flexDirection: 'row', backgroundColor: colors.placeholder, borderRadius: radius.pill, padding: 4 },
  tab: { flex: 1, paddingVertical: 9, borderRadius: radius.pill, alignItems: 'center' },
  tabOn: { backgroundColor: colors.white },
  tabText: { fontFamily: fonts.heavy, fontSize: 14, color: colors.textMuted },
  tabTextOn: { color: colors.primary },
  paper: {
    backgroundColor: colors.white, borderRadius: radius.sm, paddingVertical: 14, paddingHorizontal: 10,
    borderWidth: 1, borderColor: colors.border, minHeight: 200,
    shadowColor: '#000', shadowOpacity: 0.08, shadowRadius: 8, shadowOffset: { width: 0, height: 2 }, elevation: 2,
  },
});
