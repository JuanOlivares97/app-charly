import { Feather, MaterialCommunityIcons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ScannerButton } from '@/components/scanner-button';
import { colors, fonts } from '@/lib/theme';

type IconName = keyof typeof Feather.glyphMap | 'barcode-scan';

function icon(name: IconName) {
  function TabIcon({ color, focused }: { color: import('react-native').ColorValue; focused: boolean }) {
    return (
      <View style={{ alignItems: 'center' }}>
        <View style={{ position: 'absolute', top: -9, width: 30, height: 3, borderRadius: 2, backgroundColor: focused ? colors.accent : 'transparent' }} />
        {name === 'barcode-scan'
          ? <MaterialCommunityIcons name={name} size={22} color={color as string} />
          : <Feather name={name} size={22} color={color as string} />}
      </View>
    );
  }
  return TabIcon;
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
      <Tabs.Screen name="consultor" options={{ title: 'Precios', tabBarIcon: icon('barcode-scan') }} />
    </Tabs>
  );
}
