import { MaterialCommunityIcons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Platform, Pressable, StyleSheet, View } from 'react-native';

import { colors } from '@/lib/theme';

/** Círculo central elevado: abre tu QR para identificarte en caja. Late suave y una línea lo "escanea". */
export function ScannerButton() {
  const halo = useState(() => new Animated.Value(0))[0];
  const scan = useState(() => new Animated.Value(0))[0];
  const [still, setStill] = useState(false);

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setStill).catch(() => {});
  }, []);

  useEffect(() => {
    if (still) return;
    const anims = [
      Animated.loop(Animated.sequence([
        Animated.timing(halo, { toValue: 1, duration: 1600, easing: Easing.out(Easing.quad), useNativeDriver: true }),
        Animated.timing(halo, { toValue: 0, duration: 0, useNativeDriver: true }),
        Animated.delay(900),
      ])),
      Animated.loop(Animated.sequence([
        Animated.timing(scan, { toValue: 1, duration: 1100, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
        Animated.timing(scan, { toValue: 0, duration: 1100, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
      ])),
    ];
    anims.forEach((a) => a.start());
    return () => anims.forEach((a) => a.stop());
  }, [still, halo, scan]);

  return (
    <View style={s.scanSlot} pointerEvents="box-none">
      <View style={s.fabWrap} pointerEvents="box-none">
        {!still ? (
          <Animated.View
            pointerEvents="none"
            style={[s.halo, {
              opacity: halo.interpolate({ inputRange: [0, 1], outputRange: [0.55, 0] }),
              transform: [{ scale: halo.interpolate({ inputRange: [0, 1], outputRange: [1, 1.6] }) }],
            }]}
          />
        ) : null}
        <Pressable
          onPress={() => router.push('/identificarme')}
          accessibilityRole="button"
          accessibilityLabel="Escáner: mostrar mi QR en caja"
          style={({ pressed }) => [s.fab, pressed && { transform: [{ scale: 0.95 }] }]}>
          <MaterialCommunityIcons name="qrcode-scan" size={30} color={colors.accent} />
          {!still ? (
            <Animated.View
              pointerEvents="none"
              style={[s.scanLine, {
                opacity: scan.interpolate({ inputRange: [0, 0.1, 0.9, 1], outputRange: [0.3, 1, 1, 0.3] }),
                transform: [{ translateY: scan.interpolate({ inputRange: [0, 1], outputRange: [-11, 11] }) }],
              }]}
            />
          ) : null}
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  scanSlot: { flex: 1, alignItems: 'center' },
  fabWrap: { marginTop: -30, width: 68, height: 68, alignItems: 'center', justifyContent: 'center' },
  halo: { position: 'absolute', width: 68, height: 68, borderRadius: 34, borderWidth: 3, borderColor: colors.accent },
  scanLine: {
    position: 'absolute', width: 26, height: 2.5, borderRadius: 2, backgroundColor: colors.white,
    ...Platform.select({
      web: { boxShadow: '0 0 6px rgba(238,184,11,0.9)' },
      default: { shadowColor: colors.accent, shadowOpacity: 0.9, shadowRadius: 4, shadowOffset: { width: 0, height: 0 } },
    }),
  },
  fab: {
    width: 68, height: 68, borderRadius: 34, backgroundColor: colors.primary,
    borderWidth: 5, borderColor: colors.white, alignItems: 'center', justifyContent: 'center',
    ...Platform.select({
      web: { boxShadow: '0 6px 16px rgba(14,28,151,0.35)' },
      default: { shadowColor: colors.primary, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 6 }, elevation: 8 },
    }),
  },
});
