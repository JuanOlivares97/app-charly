import { StyleSheet, Switch, Text, View } from 'react-native';

import { Card, Header, Screen, T } from '@/components/ui';
import { api, type Profile } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { registerForPush } from '@/lib/push';
import { colors, fonts } from '@/lib/theme';

function Toggle({ title, sub, value, onChange }: { title: string; sub: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <View style={s.row}>
      <View style={{ flex: 1 }}>
        <Text style={s.title}>{title}</Text>
        <T style={s.sub}>{sub}</T>
      </View>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: colors.primary, false: colors.border }} thumbColor={colors.white} />
    </View>
  );
}

export default function NotificationPrefsScreen() {
  const { profile, setProfile } = useAuth();
  if (!profile) return null;
  async function update(body: Partial<Profile>) {
    setProfile({ ...profile!, ...body });
    setProfile(await api<Profile>('/me/preferences', { method: 'PATCH', body }));
    if (body.push_offers_opt_in) registerForPush().catch(() => {});
  }
  return (
    <Screen header={<Header back bell={false} title="Notificaciones" />}>
      <Card style={{ gap: 6 }}>
        <Toggle title="Ofertas y cupones" sub="Ofertas nuevas de tus locales. Las de alcohol solo si eres mayor de 18."
          value={profile.push_offers_opt_in} onChange={(v) => update({ push_offers_opt_in: v })} />
        <Toggle title="Ofertas por correo" sub={`A ${profile.email}. Puedes darte de baja cuando quieras.`}
          value={profile.email_marketing_opt_in} onChange={(v) => update({ email_marketing_opt_in: v })} />
      </Card>
      <T style={{ color: colors.textMuted, fontSize: 13 }}>
        Los avisos de tu saldo (lo que sumas o usas en caja) y de cupones por vencer siempre llegan, porque son parte de tu cuenta.
      </T>
    </Screen>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  title: { fontFamily: fonts.heavy, fontSize: 16, color: colors.text },
  sub: { fontSize: 13, color: colors.textMuted },
});
