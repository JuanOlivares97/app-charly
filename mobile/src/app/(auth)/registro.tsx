import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, Field, T, logoColor } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { formatRut, maskBirthdate, parseBirthdate, validRut } from '@/lib/format';
import { MIN_AGE, PRIVACY_URL, TERMS_URL, ageFrom, openLegal } from '@/lib/legal';
import { colors, fonts } from '@/lib/theme';

function Check({ value, onChange, children }: { value: boolean; onChange: (v: boolean) => void; children: React.ReactNode }) {
  return (
    <Pressable style={s.checkRow} onPress={() => onChange(!value)} accessibilityRole="checkbox" accessibilityState={{ checked: value }}>
      <View style={[s.checkBox, value && s.checkBoxOn]}>{value ? <Feather name="check" size={16} color={colors.white} /> : null}</View>
      <T style={s.checkText}>{children}</T>
    </Pressable>
  );
}

export default function RegisterScreen() {
  const { register } = useAuth();
  const insets = useSafeAreaInsets();
  const [f, setF] = useState({ rut: '', name: '', birth: '', phone: '', email: '', password: '' });
  const [terms, setTerms] = useState(false);
  const [pushOffers, setPushOffers] = useState(true);
  const [emailMkt, setEmailMkt] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF((p) => ({ ...p, [k]: v }));

  async function submit() {
    const e: Record<string, string> = {};
    if (!validRut(f.rut)) e.rut = 'RUT inválido';
    if (f.name.trim().split(' ').length < 2) e.name = 'Escribe tu nombre y apellido';
    const birthdate = parseBirthdate(f.birth);
    if (!birthdate) e.birth = 'Usa el formato dd/mm/aaaa';
    else if (ageFrom(birthdate) < MIN_AGE) e.birth = `Debes tener al menos ${MIN_AGE} años para crear una cuenta`;
    if (!/^\S+@\S+\.\S+$/.test(f.email.trim())) e.email = 'Correo inválido';
    if (f.password.length < 8) e.password = 'Mínimo 8 caracteres';
    setErrors(e);
    setError(null);
    if (Object.keys(e).length) return;
    if (!terms) return setError('Debes aceptar los términos y la política de privacidad');
    setLoading(true);
    try {
      await register({
        rut: f.rut, name: f.name.trim(), birthdate, phone: f.phone.trim() || null, email: f.email.trim(),
        password: f.password, accept_terms: true, push_offers_opt_in: pushOffers, email_marketing_opt_in: emailMkt,
      });
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={[s.content, { paddingTop: insets.top + 24, paddingBottom: insets.bottom + 30 }]} keyboardShouldPersistTaps="handled">
        <Image source={logoColor} style={s.logo} contentFit="contain" accessibilityLabel="Súper Charly" />
        <Text style={s.title}>Crea tu cuenta</Text>
        <T style={s.subtitle}>Suma saldo en cada compra y queda como Super Cliente con descuento al identificarte en caja.</T>
        <Field label="RUT" placeholder="12.345.678-5" value={f.rut} onChangeText={(v) => set('rut')(formatRut(v))}
          autoCapitalize="characters" error={errors.rut} />
        <Field label="Nombre y apellido" placeholder="Camila Rojas" value={f.name} onChangeText={set('name')}
          autoComplete="name" error={errors.name} />
        <Field label="Fecha de nacimiento" placeholder="dd/mm/aaaa" value={f.birth} keyboardType="number-pad"
          onChangeText={(v) => set('birth')(maskBirthdate(v))} error={errors.birth}
          hint={`Obligatoria. Debes tener al menos ${MIN_AGE} años; los menores de 18 no ven alcohol.`} />
        <Field label="Teléfono" placeholder="+56 9 1234 5678" value={f.phone} onChangeText={set('phone')}
          keyboardType="phone-pad" autoComplete="tel" />
        <Field label="Correo" placeholder="camila@correo.cl" value={f.email} onChangeText={set('email')}
          keyboardType="email-address" autoCapitalize="none" autoComplete="email" error={errors.email} />
        <Field label="Contraseña" placeholder="Mínimo 8 caracteres" value={f.password} onChangeText={set('password')}
          secureTextEntry autoComplete="new-password" error={errors.password} />
        <Check value={terms} onChange={setTerms}>
          Acepto los{' '}
          <Text style={s.link} onPress={() => openLegal(TERMS_URL)}>términos y condiciones</Text>
          {' '}y la{' '}
          <Text style={s.link} onPress={() => openLegal(PRIVACY_URL)}>política de privacidad</Text>.
        </Check>
        <Check value={pushOffers} onChange={setPushOffers}>Quiero recibir notificaciones de ofertas (opcional).</Check>
        <Check value={emailMkt} onChange={setEmailMkt}>Quiero recibir ofertas por correo (opcional).</Check>
        {error ? <T style={s.error}>{error}</T> : null}
        <Button title="Crear cuenta" onPress={submit} loading={loading} style={{ marginTop: 6 }} />
        <Pressable onPress={() => router.back()} style={{ marginTop: 18 }}>
          <T style={{ textAlign: 'center' }}>
            ¿Ya tienes cuenta? <Text style={s.link}>Ingresa</Text>
          </T>
        </Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  content: { paddingHorizontal: 24 },
  logo: { width: 150, height: 84, alignSelf: 'center', marginBottom: 18 },
  title: { fontFamily: fonts.title, fontSize: 28, color: colors.primary },
  subtitle: { color: colors.textMuted, marginTop: 4, marginBottom: 18, lineHeight: 21 },
  checkRow: { flexDirection: 'row', gap: 12, alignItems: 'flex-start', marginBottom: 12 },
  checkBox: { width: 24, height: 24, borderRadius: 6, borderWidth: 1.5, borderColor: colors.textMuted, alignItems: 'center', justifyContent: 'center', marginTop: 1 },
  checkBoxOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  checkText: { flex: 1, fontSize: 14, lineHeight: 20 },
  error: { color: colors.danger, marginVertical: 8, fontFamily: fonts.semibold },
  link: { fontFamily: fonts.heavy, color: colors.primary, textDecorationLine: 'underline' },
});
