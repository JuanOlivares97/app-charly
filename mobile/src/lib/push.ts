import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

import { api } from './api';

let currentToken: string | null = null;

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldPlaySound: true,
    shouldSetBadge: false,
    shouldShowBanner: true,
    shouldShowList: true,
  }),
});

/**
 * Pide permiso, obtiene el token de Expo Push y lo registra en el backend.
 * Necesita un development build (en Expo Go para Android no hay push remoto desde el SDK 53)
 * y el projectId de EAS en app.json (`npx eas-cli@latest init`).
 */
export async function registerForPush(): Promise<string | null> {
  if (Platform.OS === 'web' || !Device.isDevice) return null;
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('default', {
      name: 'Ofertas y saldo',
      importance: 4, // AndroidImportance.HIGH
      lightColor: '#EEB80B',
    });
  }
  let { status } = await Notifications.getPermissionsAsync();
  if (status !== 'granted') {
    status = (await Notifications.requestPermissionsAsync()).status;
  }
  if (status !== 'granted') return null;
  const projectId = Constants?.expoConfig?.extra?.eas?.projectId ?? Constants?.easConfig?.projectId;
  if (!projectId) {
    console.warn('Push: falta extra.eas.projectId en app.json (corre `npx eas-cli@latest init`).');
    return null;
  }
  const token = (await Notifications.getExpoPushTokenAsync({ projectId })).data;
  currentToken = token;
  await api('/devices', {
    method: 'POST',
    body: { expo_token: token, platform: Platform.OS, app_version: Constants.expoConfig?.version },
  });
  return token;
}

export async function unregisterPush() {
  if (currentToken) {
    await api(`/devices/${encodeURIComponent(currentToken)}`, { method: 'DELETE' });
    currentToken = null;
  }
}
