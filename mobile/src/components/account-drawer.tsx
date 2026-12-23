import { Feather, MaterialCommunityIcons } from '@expo/vector-icons';
import { useQuery } from '@tanstack/react-query';
import Constants from 'expo-constants';
import { router, type Href } from 'expo-router';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Animated, Easing, Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, type AppNotification } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { openSupport } from '@/lib/support';
import { colors, fonts, radius } from '@/lib/theme';

export const notificationsKey = ['notifications'] as const;

/** Notificaciones del cliente, compartidas entre el avatar (punto rojo) y el menú. */
export function useNotifications(enabled = true) {
  return useQuery({
    queryKey: notificationsKey,
    queryFn: () => api<AppNotification[]>('/notifications'),
    enabled,
    staleTime: 60_000,
  });
}

type Ctx = { open: () => void; close: () => void };
const DrawerContext = createContext<Ctx>({ open: () => {}, close: () => {} });
export const useAccountDrawer = () => useContext(DrawerContext);

const APP_VERSION = Constants.expoConfig?.version ?? '—';

type IconName = keyof typeof Feather.glyphMap;

function Item({ icon, label, onPress, count }: { icon: IconName; label: string; onPress: () => void; count?: number }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [s.item, pressed && { backgroundColor: colors.bg }]} accessibilityRole="button">
      <View style={s.itemIcon}>
        <Feather name={icon} size={18} color={colors.primary} />
      </View>
      <Text style={s.itemLabel}>{label}</Text>
      {count ? (
        <View style={s.count}>
          <Text style={s.countText}>{count > 99 ? '99+' : count}</Text>
        </View>
      ) : (
        <Feather name="chevron-right" size={20} color={colors.textMuted} />
      )}
    </Pressable>
  );
}

/**
 * Menú de la cuenta que entra desde la derecha. Se abre con el círculo del encabezado
 * (`AccountActions`) desde cualquier pestaña.
 */
export function AccountDrawerProvider({ children }: { children: ReactNode }) {
  const { profile, logout } = useAuth();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const panelWidth = Math.min(width * 0.84, 380);
  const [visible, setVisible] = useState(false);
  const [progress] = useState(() => new Animated.Value(0));
  const notifications = useNotifications(Boolean(profile));
  const unread = (notifications.data ?? []).filter((n) => !n.read).length;

  const open = useCallback(() => {
    setVisible(true);
    notifications.refetch();
  }, [notifications]);

  const close = useCallback(
    (after?: () => void) => {
      Animated.timing(progress, { toValue: 0, duration: 180, easing: Easing.in(Easing.cubic), useNativeDriver: true }).start(() => {
        setVisible(false);
        after?.();
      });
    },
    [progress],
  );

  useEffect(() => {
    if (visible) {
      progress.setValue(0);
      Animated.timing(progress, { toValue: 1, duration: 240, easing: Easing.out(Easing.cubic), useNativeDriver: true }).start();
    }
  }, [visible, progress]);

  const go = (path: string) => close(() => router.push(path as Href));
  const ctx = useMemo<Ctx>(() => ({ open, close: () => close() }), [open, close]);

  return (
    <DrawerContext.Provider value={ctx}>
      {children}
      <Modal visible={visible} transparent animationType="none" onRequestClose={() => close()} statusBarTranslucent>
        <Animated.View style={[StyleSheet.absoluteFill, s.dim, { opacity: progress }]}>
          <Pressable style={StyleSheet.absoluteFill} onPress={() => close()} accessibilityLabel="Cerrar menú" />
        </Animated.View>
        <Animated.View
          style={[
            s.panel,
            { width: panelWidth, transform: [{ translateX: progress.interpolate({ inputRange: [0, 1], outputRange: [panelWidth, 0] }) }] },
          ]}>
          {profile ? (
            <>
              <View style={[s.head, { paddingTop: insets.top + 18 }]}>
                <View style={s.bigAvatar}>
                  <Text style={s.bigAvatarText}>{profile.first_name.charAt(0).toUpperCase()}</Text>
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={s.name} numberOfLines={2}>{profile.name}</Text>
                  <Text style={s.rut}>RUT {profile.rut}</Text>
                  {profile.super_cliente ? (
                    <View style={s.badge}>
                      <Text style={s.badgeText}>Super Cliente · {profile.super_cliente_discount}%</Text>
                    </View>
                  ) : null}
                </View>
                <Pressable onPress={() => close()} hitSlop={12} style={[s.x, { top: insets.top + 14 }]} accessibilityLabel="Cerrar menú">
                  <Feather name="x" size={24} color={colors.white} />
                </Pressable>
              </View>
              <ScrollView contentContainerStyle={{ paddingBottom: 8 }}>
                <Item icon="bell" label="Notificaciones" count={unread} onPress={() => go('/notificaciones')} />
                <Item icon="shopping-bag" label="Mis compras" onPress={() => go('/compras')} />
                <Item icon="user" label="Mis datos" onPress={() => go('/cuenta/datos')} />
                <Item icon="sliders" label="Preferencias de avisos" onPress={() => go('/cuenta/notificaciones')} />
                <Item icon="map-pin" label="Locales" onPress={() => go('/cuenta/locales')} />
                <Item icon="file-text" label="Términos y privacidad" onPress={() => go('/cuenta/terminos')} />
                <Item icon="message-square" label="Comentarios y reclamos" onPress={() => go('/cuenta/comentarios')} />
                <Item icon="help-circle" label="Ayuda" onPress={() => go('/cuenta/ayuda')} />
                <Pressable onPress={() => close(() => logout())} style={s.logout} accessibilityRole="button">
                  <Feather name="log-out" size={18} color={colors.danger} />
                  <Text style={s.logoutText}>Cerrar sesión</Text>
                </Pressable>
              </ScrollView>
              <Text style={[s.version, { paddingBottom: insets.bottom + 14 }]}>Versión {APP_VERSION}</Text>
            </>
          ) : null}
        </Animated.View>
      </Modal>
    </DrawerContext.Provider>
  );
}

/** Círculo con la inicial del cliente, arriba a la derecha. Punto rojo si hay notificaciones sin leer. */
function AccountAvatar() {
  const { profile } = useAuth();
  const { open } = useAccountDrawer();
  const notifications = useNotifications(Boolean(profile));
  const unread = (notifications.data ?? []).some((n) => !n.read);
  if (!profile) return null;
  return (
    <Pressable onPress={open} hitSlop={8} accessibilityRole="button" accessibilityLabel={unread ? 'Mi cuenta, tienes notificaciones sin leer' : 'Mi cuenta'}>
      <View style={s.avatar}>
        <Text style={s.avatarText}>{profile.first_name.charAt(0).toUpperCase()}</Text>
      </View>
      {unread ? <View style={s.dot} /> : null}
    </Pressable>
  );
}

/** Acciones del encabezado: soporte por WhatsApp y, a su derecha, el círculo de la cuenta. */
export function AccountActions() {
  const { profile } = useAuth();
  if (!profile) return null;
  return (
    <View style={s.actions}>
      <Pressable
        onPress={openSupport}
        hitSlop={{ top: 8, bottom: 8, left: 8, right: 4 }}
        accessibilityRole="button"
        accessibilityLabel="Soporte por WhatsApp"
        style={({ pressed }) => [s.support, pressed && { opacity: 0.8 }]}>
        <MaterialCommunityIcons name="whatsapp" size={25} color={colors.white} />
      </Pressable>
      <AccountAvatar />
    </View>
  );
}

const s = StyleSheet.create({
  dim: { backgroundColor: 'rgba(7,15,82,0.45)' },
  panel: {
    position: 'absolute', top: 0, right: 0, bottom: 0, backgroundColor: colors.white,
    borderTopLeftRadius: 26, borderBottomLeftRadius: 26, overflow: 'hidden',
  },
  head: { backgroundColor: colors.primary, paddingHorizontal: 18, paddingBottom: 18, flexDirection: 'row', gap: 12, alignItems: 'center' },
  bigAvatar: {
    width: 56, height: 56, borderRadius: 28, backgroundColor: colors.accent, borderWidth: 2, borderColor: colors.white,
    alignItems: 'center', justifyContent: 'center',
  },
  bigAvatarText: { fontFamily: fonts.heavy, fontSize: 23, color: colors.primaryDark },
  name: { fontFamily: fonts.title, fontSize: 19, color: colors.white, paddingRight: 26 },
  rut: { fontFamily: fonts.regular, fontSize: 13, color: 'rgba(255,255,255,0.9)' },
  badge: { alignSelf: 'flex-start', backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 1, marginTop: 4 },
  badgeText: { fontFamily: fonts.heavy, fontSize: 11.5, color: colors.primaryDark },
  x: { position: 'absolute', right: 14 },
  item: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 18, paddingVertical: 13, borderBottomWidth: 1, borderBottomColor: colors.border },
  itemIcon: { width: 34, height: 34, borderRadius: 10, backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
  itemLabel: { flex: 1, fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  count: { minWidth: 22, height: 22, borderRadius: 11, paddingHorizontal: 6, backgroundColor: colors.danger, alignItems: 'center', justifyContent: 'center' },
  countText: { fontFamily: fonts.heavy, fontSize: 11.5, color: colors.white },
  logout: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 18, paddingVertical: 16 },
  logoutText: { fontFamily: fonts.heavy, fontSize: 15, color: colors.danger },
  version: { textAlign: 'center', fontFamily: fonts.regular, fontSize: 12.5, color: colors.textMuted, paddingTop: 10 },
  actions: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  support: {
    width: 42, height: 42, borderRadius: 21, backgroundColor: colors.success, borderWidth: 2, borderColor: colors.white,
    alignItems: 'center', justifyContent: 'center',
  },
  avatar: {
    width: 42, height: 42, borderRadius: 21, backgroundColor: colors.accent, borderWidth: 2, borderColor: colors.white,
    alignItems: 'center', justifyContent: 'center',
  },
  avatarText: { fontFamily: fonts.heavy, fontSize: 18, color: colors.primaryDark },
  dot: {
    position: 'absolute', top: -1, right: -1, width: 13, height: 13, borderRadius: 7,
    backgroundColor: '#E53935', borderWidth: 2, borderColor: colors.primary,
  },
});
