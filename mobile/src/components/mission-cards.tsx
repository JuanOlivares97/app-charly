import { Feather } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import {
  Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View,
  type NativeScrollEvent, type NativeSyntheticEvent,
} from 'react-native';

import { thousands, type Mission } from '@/lib/missions';
import { colors, fonts, radius } from '@/lib/theme';

const PER_CARD = 3;
const GAP = 12;
const EDGE = 18; // margen lateral de Screen
const PEEK = 35; // cuánto se asoma la tarjeta siguiente
const MAX_SEGMENTS = 8;

const GREEN = '#14632D';
const GREEN_BG = '#E3F3E8';

export function PointsPill({ mission }: { mission: Mission }) {
  if (mission.completed && !mission.points) return null; // llegó al tope del mes: no hubo puntos
  return (
    <View style={[s.pill, mission.completed && { backgroundColor: GREEN_BG }]}>
      <Text style={[s.pillText, mission.completed && { color: GREEN }]}>+{thousands(mission.points)} pts</Text>
    </View>
  );
}

/** Avance: tramos para "N compras", barra con marcas para escalones y barra continua para montos. */
export function MissionBar({ mission, height = 8 }: { mission: Mission; height?: number }) {
  const { goal, target, prizes, completed } = mission;
  const color = completed ? colors.success : mission.color;
  const value = completed ? target : Math.min(mission.value, target);
  const a11y = {
    accessible: true,
    accessibilityRole: 'progressbar' as const,
    accessibilityValue: { min: 0, max: target, now: Math.round(value) },
  };
  const shape = { height, borderRadius: height / 2 };
  if (goal === 'orders' && prizes.length === 1 && target <= MAX_SEGMENTS) {
    return (
      <View style={{ flexDirection: 'row', gap: 4 }} {...a11y}>
        {Array.from({ length: target }, (_, i) => (
          <View key={i} style={[s.track, shape, { flex: 1 }, i < value && { backgroundColor: color }]} />
        ))}
      </View>
    );
  }
  return (
    <View style={{ justifyContent: 'center' }} {...a11y}>
      <View style={[s.track, shape]}>
        <View style={{ height, width: `${(value / target) * 100}%`, backgroundColor: color }} />
      </View>
      {prizes.length > 1
        ? prizes.map((p) => (
            <View
              key={p.target}
              style={[s.mark, { left: `${(p.target / target) * 100}%` }, p.reached && { backgroundColor: colors.success, borderColor: colors.success }]}>
              {p.reached ? <Feather name="check" size={10} color={colors.white} /> : null}
            </View>
          ))
        : null}
    </View>
  );
}

function Row({ mission, first }: { mission: Mission; first: boolean }) {
  return (
    <Pressable
      onPress={() => router.push({ pathname: '/misiones/[id]', params: { id: String(mission.id) } })}
      accessibilityRole="button"
      accessibilityLabel={[mission.title, `${thousands(mission.points)} puntos`, mission.hint, mission.note].filter(Boolean).join('. ')}
      style={({ pressed }) => [s.row, !first && s.divider, pressed && { opacity: 0.6 }]}>
      <View style={s.top}>
        <Text style={s.title} numberOfLines={1}>{mission.title}</Text>
        <PointsPill mission={mission} />
      </View>
      <MissionBar mission={mission} />
      <View style={s.foot}>
        {mission.completed ? <Feather name="check-circle" size={14} color={GREEN} /> : null}
        <Text style={[s.hint, mission.completed && { color: GREEN }]} numberOfLines={1}>{mission.hint}</Text>
        {mission.note ? <Text style={s.note} numberOfLines={1}>{mission.note}</Text> : null}
      </View>
    </Pressable>
  );
}

/** Misiones del inicio: hasta 3 por tarjeta; con más, se desliza de lado. */
export function MissionCards({ missions }: { missions: Mission[] }) {
  const { width: screen } = useWindowDimensions();
  const [index, setIndex] = useState(0);
  const pages = Array.from({ length: Math.ceil(missions.length / PER_CARD) }, (_, i) =>
    missions.slice(i * PER_CARD, (i + 1) * PER_CARD));

  if (pages.length < 2) {
    return <View style={s.card}>{missions.map((m, i) => <Row key={m.id} mission={m} first={i === 0} />)}</View>;
  }
  const width = Math.min(screen - EDGE * 2 - PEEK, 420);
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    const { contentOffset, contentSize, layoutMeasurement } = e.nativeEvent;
    // La última tarjeta no alcanza a llegar al borde izquierdo: cuenta al tocar el final
    const end = contentOffset.x + layoutMeasurement.width >= contentSize.width - 4;
    setIndex(end ? pages.length - 1 : Math.round(contentOffset.x / (width + GAP)));
  };
  return (
    <View>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        snapToInterval={width + GAP}
        decelerationRate="fast"
        onScroll={onScroll}
        scrollEventThrottle={32}
        style={{ marginHorizontal: -EDGE }}
        contentContainerStyle={{ gap: GAP, paddingHorizontal: EDGE }}>
        {pages.map((page) => (
          <View key={page[0].id} style={[s.card, { width }]}>
            {page.map((m, i) => <Row key={m.id} mission={m} first={i === 0} />)}
          </View>
        ))}
      </ScrollView>
      <View style={s.dots} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
        {pages.map((page, i) => <View key={page[0].id} style={[s.dot, i === index && s.dotOn]} />)}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderRadius: radius.lg, paddingHorizontal: 16, paddingVertical: 4 },
  row: { paddingVertical: 13, gap: 9 },
  divider: { borderTopWidth: 1, borderTopColor: '#E9EBF4' },
  top: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  title: { flex: 1, fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  pill: { backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 2 },
  pillText: { fontFamily: fonts.heavy, fontSize: 12.5, color: colors.primaryDark },
  track: { backgroundColor: colors.placeholder, overflow: 'hidden' },
  mark: {
    position: 'absolute', width: 16, height: 16, marginLeft: -16, borderRadius: 8, borderWidth: 2,
    borderColor: '#B9BED6', backgroundColor: colors.white, alignItems: 'center', justifyContent: 'center',
  },
  foot: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  hint: { flex: 1, fontFamily: fonts.bold, fontSize: 13, color: colors.text },
  note: { fontFamily: fonts.regular, fontSize: 13, color: colors.textMuted },
  dots: { flexDirection: 'row', gap: 6, justifyContent: 'center', marginTop: 10 },
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: '#C3C8DC' },
  dotOn: { width: 20, backgroundColor: colors.primary },
});
