import { Feather } from '@expo/vector-icons';
import { Tabs } from 'expo-router';
import { View } from 'react-native';

import { colors, fonts } from '@/lib/theme';

type IconName = keyof typeof Feather.glyphMap;

function icon(name: IconName) {
  function TabIcon({ color, focused }: { color: import("react-native").ColorValue; focused: boolean }) {
    return (
      <View style={{ alignItems: 'center' }}>
        <View style={{ position: 'absolute', top: -9, width: 34, height: 3, borderRadius: 2, backgroundColor: focused ? colors.accent : 'transparent' }} />
        <Feather name={name} size={22} color={color as string} />
      </View>
    );
  }
  return TabIcon;
}

export default function TabsLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.text,
        tabBarLabelStyle: { fontFamily: fonts.bold, fontSize: 12 },
        tabBarStyle: { backgroundColor: colors.white, borderTopColor: colors.border, height: 64, paddingTop: 8 },
      }}>
      <Tabs.Screen name="index" options={{ title: 'Inicio', tabBarIcon: icon('home') }} />
      <Tabs.Screen name="ofertas" options={{ title: 'Ofertas', tabBarIcon: icon('tag') }} />
      <Tabs.Screen name="catalogo" options={{ title: 'Catálogo', tabBarIcon: icon('grid') }} />
      <Tabs.Screen name="billetera" options={{ title: 'Billetera', tabBarIcon: icon('credit-card') }} />
      <Tabs.Screen name="cuenta" options={{ title: 'Cuenta', tabBarIcon: icon('user') }} />
    </Tabs>
  );
}
