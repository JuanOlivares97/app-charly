import { Feather, MaterialCommunityIcons } from '@expo/vector-icons';
import { router, Tabs } from 'expo-router';
import { Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { colors, fonts } from '@/lib/theme';

type IconName = keyof typeof Feather.glyphMap;

function icon(name: IconName) {
  function TabIcon({ color, focused }: { color: import('react-native').ColorValue; focused: boolean }) {
    return (
      <View style={{ alignItems: 'center' }}>
        <View style={{ position: 'absolute', top: -9, width: 30, height: 3, borderRadius: 2, backgroundColor: focused ? colors.accent : 'transparent' }} />
        <Feather name={name} size={22} color={color as string} />
      </View>
    );
  }
  return TabIcon;
}

/** Círculo central elevado: abre tu QR para identificarte en caja. */
function ScannerButton() {
  return (
    <View style={s.scanSlot} pointerEvents="box-none">
      <Pressable
        onPress={() => router.push('/identificarme')}
        accessibilityRole="button"
        accessibilityLabel="Escáner: mostrar mi QR en caja"
        style={({ pressed }) => [s.fab, pressed && { transform: [{ scale: 0.95 }] }]}>
        <MaterialCommunityIcons name="qrcode-scan" size={30} color={colors.accent} />
      </Pressable>
    </View>
  );
}

export default function TabsLayout() {
  const insets = useSafeAreaInsets();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.text,
        tabBarLabelStyle: { fontFamily: fonts.bold, fontSize: 11.5 },
        tabBarStyle: { backgroundColor: colors.white, borderTopColor: colors.border, height: 64 + insets.bottom, paddingTop: 8 },
      }}>
      <Tabs.Screen name="index" options={{ title: 'Inicio', tabBarIcon: icon('home') }} />
      <Tabs.Screen name="ofertas" options={{ title: 'Ofertas', tabBarIcon: icon('tag') }} />
      <Tabs.Screen
        name="escaner"
        options={{ title: 'Escáner', tabBarButton: () => <ScannerButton /> }}
        listeners={{ tabPress: (e) => e.preventDefault() }}
      />
      <Tabs.Screen name="billetera" options={{ title: 'Billetera', tabBarIcon: icon('credit-card') }} />
      <Tabs.Screen name="catalogo" options={{ title: 'Catálogo', tabBarIcon: icon('grid') }} />
    </Tabs>
  );
}

const s = StyleSheet.create({
  scanSlot: { flex: 1, alignItems: 'center' },
  fab: {
    marginTop: -30, width: 68, height: 68, borderRadius: 34, backgroundColor: colors.primary,
    borderWidth: 5, borderColor: colors.white, alignItems: 'center', justifyContent: 'center',
    ...Platform.select({
      web: { boxShadow: '0 6px 16px rgba(14,28,151,0.35)' },
      default: { shadowColor: colors.primary, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 6 }, elevation: 8 },
    }),
  },
});
