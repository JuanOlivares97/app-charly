import { Image } from 'expo-image';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { Card, ErrorBox, Header, Loading, Screen, T } from '@/components/ui';
import { type Store } from '@/lib/api';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

const ICONS = {
  super: require('@/assets/brand/supercharly_icono.png'),
  bomba: require('@/assets/brand/bomba_icono.png'),
};

export default function StoresScreen() {
  const stores = useApi<Store[]>('/stores');
  return (
    <Screen onRefresh={stores.reload} refreshing={stores.loading && Boolean(stores.data)} header={<Header back title="Locales" />}>
      {stores.error ? <ErrorBox message={stores.error} onRetry={stores.reload} /> : null}
      {!stores.data && !stores.error ? <Loading /> : null}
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
    </Screen>
  );
}

const s = StyleSheet.create({
  store: { flexDirection: 'row', gap: 14, alignItems: 'center' },
  storeIcon: { width: 48, height: 48, borderRadius: 12, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  storeName: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  storeLine: { fontSize: 13.5, color: colors.textMuted },
  phone: { fontFamily: fonts.bold, color: colors.primary, fontSize: 13.5, marginTop: 2 },
});
