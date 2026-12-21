import {
  Nunito_400Regular, Nunito_600SemiBold, Nunito_700Bold, Nunito_800ExtraBold, Nunito_900Black_Italic, useFonts,
} from '@expo-google-fonts/nunito';
import { QueryClientProvider } from '@tanstack/react-query';
import * as Notifications from 'expo-notifications';
import { router, Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { Platform } from 'react-native';

import { AccountDrawerProvider } from '@/components/account-drawer';
import { AnimatedSplash } from '@/components/animated-splash';
import { api } from '@/lib/api';
import { AuthProvider, useAuth } from '@/lib/auth';
import { queryClient } from '@/lib/query';
import { colors } from '@/lib/theme';

SplashScreen.preventAutoHideAsync();

/** "supercharly://ofertas/12" -> "/ofertas/12" */
function linkToPath(url: unknown): string | null {
  if (typeof url !== 'string' || !url) return null;
  const path = url.replace(/^supercharly:\/\//, '/').replace(/^\/+/, '/');
  return path.startsWith('/') ? path : null;
}

function useNotificationTaps(enabled: boolean) {
  const last = Platform.OS === 'web' ? undefined : Notifications.useLastNotificationResponse(); // eslint-disable-line react-hooks/rules-of-hooks
  useEffect(() => {
    if (!enabled || !last || last.actionIdentifier !== Notifications.DEFAULT_ACTION_IDENTIFIER) return;
    const data = last.notification.request.content.data as { url?: string; notification_id?: number };
    if (data?.notification_id) api(`/notifications/${data.notification_id}/opened`, { method: 'POST' }).catch(() => {});
    const path = linkToPath(data?.url);
    if (path) router.push(path as never);
  }, [enabled, last]);
}

function RootNavigator() {
  const { ready, profile } = useAuth();
  const loggedIn = Boolean(profile);
  useNotificationTaps(loggedIn);

  // El splash nativo lo esconde <AnimatedSplash>, que sigue tapando la app hasta que la sesión esté lista.
  if (!ready) return null;
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }}>
      <Stack.Protected guard={!loggedIn}>
        <Stack.Screen name="(auth)" />
      </Stack.Protected>
      <Stack.Protected guard={loggedIn}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="identificarme" />
        <Stack.Screen name="cupones" />
        <Stack.Screen name="notificaciones" />
        <Stack.Screen name="misiones/[id]" />
        <Stack.Screen name="ofertas/[id]" />
        <Stack.Screen name="catalogo/[slug]" />
        <Stack.Screen name="cuenta" />
        <Stack.Screen name="compras/index" />
        <Stack.Screen name="compras/[id]" />
        <Stack.Screen name="consultor" />
      </Stack.Protected>
    </Stack>
  );
}

function SplashOverlay() {
  const { ready } = useAuth();
  return <AnimatedSplash ready={ready} />;
}

export default function RootLayout() {
  const [fontsLoaded] = useFonts({
    Nunito_400Regular, Nunito_600SemiBold, Nunito_700Bold, Nunito_800ExtraBold, Nunito_900Black_Italic,
  });
  if (!fontsLoaded) return null;
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <StatusBar style="light" />
        <AccountDrawerProvider>
          <RootNavigator />
        </AccountDrawerProvider>
        <SplashOverlay />
      </AuthProvider>
    </QueryClientProvider>
  );
}
