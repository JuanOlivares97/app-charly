import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { MissionBar, PointsPill } from '@/components/mission-cards';
import { Button, Card, ErrorBox, Header, Loading, Screen, SectionTitle, T } from '@/components/ui';
import { clp, dateTime } from '@/lib/format';
import { WIDE_RATIO } from '@/lib/image-sizes';
import { thousands, useMission, type MissionDetail, type MissionPrize } from '@/lib/missions';
import { colors, fonts, radius } from '@/lib/theme';

function prizeLabel(m: MissionDetail, p: MissionPrize): string {
  if (m.goal === 'orders') return `${p.target} compra${p.target === 1 ? '' : 's'}`;
  if (m.goal === 'product_qty') return `${p.target} unidad${p.target === 1 ? '' : 'es'}`;
  return clp(p.target);
}

function Line({ icon, children }: { icon: keyof typeof Feather.glyphMap; children: string }) {
  return (
    <View style={s.line}>
      <Feather name={icon} size={17} color={colors.primary} style={{ marginTop: 2 }} />
      <T style={s.lineText}>{children}</T>
    </View>
  );
}

export default function MissionScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const q = useMission(id);
  const m = q.data;
  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <Screen
        header={<Header back title={m?.title ?? 'Misión'} />}
        onRefresh={q.reload}
        refreshing={q.loading && Boolean(m)}>
        {q.error ? <ErrorBox message={q.error} onRetry={q.reload} /> : null}
        {!m && !q.error ? <Loading /> : null}
        {m ? (
          <>
            {m.image_url ? <Image source={{ uri: m.image_url }} style={s.image} contentFit="cover" accessible={false} /> : null}
            <Card style={{ gap: 12 }}>
              <View style={s.top}>
                <Text style={s.progress}>{m.completed ? 'Completada' : m.progress_label}</Text>
                <PointsPill mission={m} />
              </View>
              <MissionBar mission={m} height={12} />
              <T style={[s.hint, m.completed && { color: colors.success }]}>{m.hint}</T>
              {m.description ? <T style={s.muted}>{m.description}</T> : null}
            </Card>

            {m.prizes.length > 1 ? (
              <Card style={{ paddingVertical: 6 }}>
                {m.prizes.map((p, i) => (
                  <View key={p.target} style={[s.tier, i > 0 && s.divider]}>
                    <Feather name={p.reached ? 'check-circle' : 'circle'} size={20} color={p.reached ? colors.success : '#B9BED6'} />
                    <Text style={s.tierText}>{prizeLabel(m, p)}</Text>
                    <Text style={[s.tierPoints, p.reached && { color: colors.success }]}>+{thousands(p.given ?? p.points)} pts</Text>
                  </View>
                ))}
              </Card>
            ) : null}

            <SectionTitle title="Cómo se cumple" />
            <Card style={{ gap: 12 }}>
              {m.rules.map((rule) => <Line key={rule} icon="check">{rule}</Line>)}
              {m.products.length ? <Line icon="shopping-bag">{`Productos: ${m.products.join(', ')}.`}</Line> : null}
              <Line icon="calendar">{m.dates}</Line>
              <Line icon="map-pin">{m.stores.length ? `En ${m.stores.join(' y ')}.` : 'En todos los locales.'}</Line>
              <Line icon="gift">El premio llega solo a tu saldo, no tienes que pedirlo.</Line>
            </Card>

            {m.entries.length ? (
              <>
                <SectionTitle title="Compras que ya cuentan" />
                <Card style={{ paddingVertical: 6 }}>
                  {m.entries.map((e, i) => (
                    <View key={`${e.date}-${i}`} style={[s.tier, i > 0 && s.divider]}>
                      <View style={{ flex: 1 }}>
                        <Text style={s.tierText}>{e.store}</Text>
                        <T style={s.muted}>{dateTime(e.date)}</T>
                      </View>
                      <Text style={s.tierPoints}>{clp(e.total)}</Text>
                    </View>
                  ))}
                </Card>
              </>
            ) : null}
          </>
        ) : null}
      </Screen>
      {m && !m.completed ? (
        <View style={[s.footer, { paddingBottom: insets.bottom + 12 }]}>
          <Button title="Mostrar mi QR en caja" icon="maximize" onPress={() => router.push('/identificarme')} />
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  image: { width: '100%', aspectRatio: WIDE_RATIO, borderRadius: radius.lg, backgroundColor: colors.placeholder },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 10 },
  progress: { flex: 1, fontFamily: fonts.heavy, fontSize: 18, color: colors.text },
  hint: { fontFamily: fonts.bold, fontSize: 15 },
  muted: { color: colors.textMuted, fontSize: 14, lineHeight: 20 },
  tier: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12 },
  divider: { borderTopWidth: 1, borderTopColor: '#E9EBF4' },
  tierText: { flex: 1, fontFamily: fonts.bold, fontSize: 15, color: colors.text },
  tierPoints: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  line: { flexDirection: 'row', gap: 10 },
  lineText: { flex: 1, fontSize: 14.5, lineHeight: 21 },
  footer: { paddingHorizontal: 18, paddingTop: 12, backgroundColor: colors.white, borderTopWidth: 1, borderTopColor: colors.border },
});
