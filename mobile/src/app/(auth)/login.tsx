import { Image } from 'expo-image';
import { Link, router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, Field, T, logoWhite } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { colors, fonts } from '@/lib/theme';

export default function LoginScreen() {
  const { login } = useAuth();
  const insets = useSafeAreaInsets();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setError(null);
    if (!email.trim() || !password) return setError('Ingresa tu correo y contraseña');
    setLoading(true);
    try {
      await login(email.trim(), password);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.primary }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={{ flexGrow: 1 }} keyboardShouldPersistTaps="handled">
        <View style={[s.top, { paddingTop: insets.top + 40 }]}>
          <Image source={logoWhite} style={s.logo} contentFit="contain" accessibilityLabel="Súper Charly" />
          <Text style={s.tagline}>Tu saldo y tus ofertas en Súper Charly y Bomba de Charly</Text>
        </View>
        <View style={[s.sheet, { paddingBottom: insets.bottom + 24 }]}>
          <Text style={s.title}>Ingresa a tu cuenta</Text>
          <Field label="Correo" placeholder="camila@correo.cl" keyboardType="email-address" autoCapitalize="none"
            autoComplete="email" value={email} onChangeText={setEmail} />
          <Field label="Contraseña" placeholder="Tu contraseña" secureTextEntry autoComplete="password"
            value={password} onChangeText={setPassword} onSubmitEditing={submit} />
          <Link href="/recuperar" asChild>
            <Pressable style={{ alignSelf: 'flex-end', marginBottom: 16 }}>
              <Text style={s.link}>¿Olvidaste tu contraseña?</Text>
            </Pressable>
          </Link>
          {error ? <T style={s.error}>{error}</T> : null}
          <Button title="Ingresar" onPress={submit} loading={loading} />
          <View style={s.dividerRow}>
            <View style={s.divider} />
            <T style={s.dividerText}>¿Primera vez?</T>
            <View style={s.divider} />
          </View>
          <Button title="Crear mi cuenta" variant="outline" onPress={() => router.push('/registro')} />
          <T style={s.help}>¿Necesitas ayuda? En caja te ayudan a crear tu cuenta.</T>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  top: { alignItems: 'center', paddingHorizontal: 24, paddingBottom: 40 },
  logo: { width: 190, height: 106 },
  tagline: { fontFamily: fonts.regular, color: colors.white, fontSize: 16, textAlign: 'center', marginTop: 28, lineHeight: 22 },
  sheet: { flex: 1, backgroundColor: colors.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 24 },
  title: { fontFamily: fonts.title, fontSize: 27, color: colors.primary, marginBottom: 18 },
  link: { fontFamily: fonts.heavy, color: colors.primary, textDecorationLine: 'underline' },
  error: { color: colors.danger, marginBottom: 10, fontFamily: fonts.semibold },
  dividerRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginVertical: 16 },
  divider: { flex: 1, height: 1, backgroundColor: colors.border },
  dividerText: { color: colors.textMuted, fontSize: 14 },
  help: { textAlign: 'center', color: colors.textMuted, fontSize: 14, marginTop: 18 },
});
