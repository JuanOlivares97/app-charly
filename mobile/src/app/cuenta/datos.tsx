import { useState } from 'react';
import { Alert, Platform } from 'react-native';

import { Button, Card, Field, Header, Screen, T } from '@/components/ui';
import { api, type Profile } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { longDate } from '@/lib/format';
import { colors } from '@/lib/theme';

export default function MyDataScreen() {
  const { profile, setProfile, logout } = useAuth();
  const [name, setName] = useState(profile?.name ?? '');
  const [phone, setPhone] = useState(profile?.phone ?? '');
  const [msg, setMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  if (!profile) return null;

  async function save() {
    setLoading(true);
    setMsg(null);
    try {
      setProfile(await api<Profile>('/me', { method: 'PATCH', body: { name: name.trim(), phone: phone.trim() || null } }));
      setMsg('Datos guardados');
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function deleteAccount() {
    const doIt = async () => {
      try {
        await api('/me', { method: 'DELETE' });
      } catch (e: any) {
        const msg = e?.message ?? 'No pudimos eliminar tu cuenta. Intenta de nuevo.';
        if (Platform.OS === 'web') window.alert(msg);
        else Alert.alert('Eliminar mi cuenta', msg);
        return;
      }
      await logout();
    };
    const text =
      'Perderás tu saldo de Charly Points y el descuento Super Cliente, y tu QR dejará de funcionar. ' +
      'Borraremos tus datos de la app; las boletas de tus compras se guardan porque la ley lo exige.';
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(text)) await doIt();
      return;
    }
    Alert.alert('Eliminar mi cuenta', text, [
      { text: 'Cancelar', style: 'cancel' },
      { text: 'Eliminar', style: 'destructive', onPress: doIt },
    ]);
  }

  return (
    <Screen header={<Header back title="Mis datos" />}>
      <Card>
        <Field label="Nombre y apellido" value={name} onChangeText={setName} />
        <Field label="Teléfono" value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
        <T style={{ color: colors.textMuted, marginBottom: 4 }}>RUT: {profile.rut}</T>
        <T style={{ color: colors.textMuted, marginBottom: 4 }}>Correo: {profile.email}</T>
        <T style={{ color: colors.textMuted, marginBottom: 14 }}>Fecha de nacimiento: {longDate(profile.birthdate)}</T>
        {msg ? <T style={{ marginBottom: 10 }}>{msg}</T> : null}
        <Button title="Guardar" onPress={save} loading={loading} />
      </Card>
      <T style={{ color: colors.textMuted, fontSize: 13 }}>Para cambiar tu RUT, correo o fecha de nacimiento, pide ayuda en caja.</T>
      <Button title="Eliminar mi cuenta" variant="ghost" onPress={deleteAccount} />
    </Screen>
  );
}
