import { router } from 'expo-router';
import { useEffect } from 'react';
import { Text, View } from 'react-native';

import { notificationsKey } from '@/components/account-drawer';
import { Card, ErrorBox, Header, Loading, Screen, T } from '@/components/ui';
import { api, type AppNotification } from '@/lib/api';
import { shortDate } from '@/lib/format';
import { queryClient } from '@/lib/query';
import { colors, fonts } from '@/lib/theme';
import { useApi } from '@/lib/use-api';

export default function NotificationsScreen() {
  const n = useApi<AppNotification[]>('/notifications');
  useEffect(() => {
    api('/notifications/read-all', { method: 'POST' })
      .then(() => queryClient.invalidateQueries({ queryKey: notificationsKey }))
      .catch(() => {});
  }, []);
  return (
    <Screen onRefresh={n.reload} refreshing={n.loading && Boolean(n.data)} header={<Header back title="Notificaciones" />}>
      {n.error ? <ErrorBox message={n.error} onRetry={n.reload} /> : null}
      {!n.data && !n.error ? <Loading /> : null}
      {n.data?.length === 0 ? <T style={{ color: colors.textMuted }}>No tienes notificaciones.</T> : null}
      {(n.data ?? []).map((item) => (
        <Card key={item.id} onPress={item.deep_link ? () => router.push(item.deep_link!.replace('supercharly://', '/') as never) : undefined}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8 }}>
            <Text style={{ fontFamily: fonts.heavy, fontSize: 15.5, color: colors.text, flex: 1 }}>{item.title}</Text>
            <T style={{ fontSize: 12, color: colors.textMuted }}>{shortDate(item.created_at)}</T>
          </View>
          <T style={{ color: colors.textMuted, marginTop: 4 }}>{item.body}</T>
        </Card>
      ))}
    </Screen>
  );
}
