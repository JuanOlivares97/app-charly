import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, Card, Screen, SectionTitle, T } from '@/components/ui';
import { type Store } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { colors, fonts, radius } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

const ICONS = {
  super: require('@/assets/brand/supercharly_icono.png'),
  bomba: require('@/assets/brand/bomba_icono.png'),
};

function Row({ label, value, onPress, last }: { label: string; value?: string; onPress: () => void; last?: boolean }) {
  return (
    <Pressable onPress={onPress} style={[s.row, !last && s.rowBorder]}>
      <Text style={s.rowLabel}>{label}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
        {value ? <T style={s.rowValue}>{value}</T> : null}
        <Feather name="chevron-right" size={20} color={colors.text} />
      </View>
    </Pressable>
  );
}

export default function AccountScreen() {
  const { profile, logout } = useAuth();
  const stores = useApi<Store[]>('/stores');
  const insets = useSafeAreaInsets();
  if (!profile) return null;
  return (
    <Screen
      header={
        <View style={[s.header, { paddingTop: insets.top + 18 }]}>
          <View style={s.avatar}><Text style={s.avatarText}>{profile.first_name.charAt(0).toUpperCase()}</Text></View>
          <View style={{ flex: 1 }}>
            <Text style={s.name}>{profile.name}</Text>
            <Text style={s.rut}>RUT {profile.rut}</Text>
            <View style={s.badge}><Text style={s.badgeText}>Super Cliente · {profile.super_cliente_discount}%</Text></View>
          </View>
        </View>
      }>
      <Card style={{ paddingVertical: 4 }}>
        <Row label="Mis compras" onPress={() => router.push('/compras')} />
        <Row label="Mis datos" onPress={() => router.push('/cuenta/datos')} />
        <Row label="Notificaciones" value={profile.push_offers_opt_in ? 'Ofertas y cupones' : 'Solo saldo'} onPress={() => router.push('/cuenta/notificaciones')} />
        <Row label="Términos y uso de datos" onPress={() => router.push('/cuenta/terminos')} />
        <Row label="Ayuda" onPress={() => router.push('/cuenta/ayuda')} last />
      </Card>

      <SectionTitle title="Locales" />
      {(stores.data ?? []).map((st) => (
        <Card key={st.id} style={s.store}>
          <View style={[s.storeIcon, st.kind === 'bomba' && { backgroundColor: colors.primaryDark }]}>
            <Image source={ICONS[st.kind] ?? ICONS.super} style={{ width: 30, height: 30 }} contentFit="contain" />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={s.storeName}>{st.name}</Text>
            <T style={s.storeLine}>{st.street ?? 'Dirección por confirmar'}</T>
            <T style={s.storeLine}>{st.hours ?? 'Horario por confirmar'}</T>
            {st.phone ? (
              <Pressable onPress={() => Linking.openURL(`tel:${st.phone!.replace(/\s/g, '')}`)}>
                <Text style={s.phone}>{st.phone}</Text>
              </Pressable>
            ) : null}
          </View>
        </Card>
      ))}
      <Button title="Cerrar sesión" variant="ghost" onPress={logout} />
    </Screen>
  );
}

const s = StyleSheet.create({
  header: { backgroundColor: colors.primary, padding: 18, paddingBottom: 22, flexDirection: 'row', gap: 14, alignItems: 'center' },
  avatar: { width: 60, height: 60, borderRadius: 30, backgroundColor: colors.accent, alignItems: 'center', justifyContent: 'center' },
  avatarText: { fontFamily: fonts.heavy, fontSize: 26, color: colors.primaryDark },
  name: { fontFamily: fonts.title, fontSize: 23, color: colors.white },
  rut: { fontFamily: fonts.regular, color: 'rgba(255,255,255,0.9)', fontSize: 14 },
  badge: { alignSelf: 'flex-start', backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 2, marginTop: 4 },
  badgeText: { fontFamily: fonts.heavy, fontSize: 12, color: colors.primaryDark },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 15 },
  rowBorder: { borderBottomWidth: 1, borderBottomColor: colors.border },
  rowLabel: { fontFamily: fonts.heavy, fontSize: 15.5, color: colors.text },
  rowValue: { fontSize: 14, color: colors.textMuted },
  store: { flexDirection: 'row', gap: 14, alignItems: 'center' },
  storeIcon: { width: 48, height: 48, borderRadius: 12, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  storeName: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  storeLine: { fontSize: 13.5, color: colors.textMuted },
  phone: { fontFamily: fonts.bold, color: colors.primary, fontSize: 13.5, marginTop: 2 },
});
