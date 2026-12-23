import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, Field, T, logoColor } from '@/components/ui';
import { api } from '@/lib/api';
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
  const [pushOffers, setPushOffers] = useState(false);
  const [emailMkt, setEmailMkt] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  // Paso 2: el código de 6 dígitos que llega al correo
  const [step, setStep] = useState<'form' | 'code'>('form');
  const [code, setCode] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (v: string) => setF((p) => ({ ...p, [k]: v }));

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const body = () => ({
    rut: f.rut, name: f.name.trim(), birthdate: parseBirthdate(f.birth), phone: f.phone.trim() || null,
    email: f.email.trim(), password: f.password, accept_terms: true,
    push_offers_opt_in: pushOffers, email_marketing_opt_in: emailMkt,
  });

  async function sendCode() {
    const r = await api<{ resend_seconds: number }>('/auth/register/code', { method: 'POST', body: body(), auth: false });
    setCode('');
    setCooldown(r.resend_seconds ?? 60);
    setStep('code');
  }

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
      await sendCode();
      setNotice(null);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function confirm() {
    setError(null);
    setNotice(null);
    if (!/^\d{6}$/.test(code.trim())) return setError('El código tiene 6 números');
    setLoading(true);
    try {
      await register({ ...body(), email_code: code.trim() });
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function resend() {
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      await sendCode();
      setNotice('Te enviamos un código nuevo.');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <ScrollView automaticallyAdjustKeyboardInsets
        contentContainerStyle={[s.content, { paddingTop: insets.top + 24, paddingBottom: insets.bottom + 30 }]} keyboardShouldPersistTaps="handled">
        <Image source={logoColor} style={s.logo} contentFit="contain" accessibilityLabel="Súper Charly" />
        <Text style={s.title}>Crea tu cuenta</Text>
        {step === 'code' ? (
          <>
            <T style={s.subtitle}>
              Te enviamos un código de 6 números a <Text style={s.strong}>{f.email.trim().toLowerCase()}</Text>. Escríbelo para
              crear tu cuenta. Si no lo ves, revisa la carpeta de spam.
            </T>
            <Field label="Código" placeholder="123456" value={code} onChangeText={(v) => setCode(v.replace(/\D/g, '').slice(0, 6))}
              keyboardType="number-pad" maxLength={6} autoComplete="one-time-code" textContentType="oneTimeCode"
              autoFocus style={s.codeInput} />
            {error ? <T style={s.error}>{error}</T> : null}
            {notice ? <T style={s.notice}>{notice}</T> : null}
            <Button title="Confirmar y crear cuenta" onPress={confirm} loading={loading} style={{ marginTop: 6 }} />
            <Button title={cooldown > 0 ? `Reenviar código en ${cooldown} s` : 'Reenviar código'} variant="ghost"
              onPress={resend} disabled={cooldown > 0 || loading} style={{ marginTop: 10 }} />
            <Pressable onPress={() => { setStep('form'); setError(null); setNotice(null); }} style={{ marginTop: 14 }}>
              <T style={{ textAlign: 'center' }}>¿Te equivocaste de correo? <Text style={s.link}>Corregir mis datos</Text></T>
            </Pressable>
          </>
        ) : (
          <>
            <T style={s.subtitle}>Suma saldo en cada compra y queda como Super Cliente con descuento al identificarte en caja.</T>
            <Field label="RUT" placeholder="12.345.678-5" value={f.rut} onChangeText={(v) => set('rut')(formatRut(v))}
              autoCapitalize="characters" error={errors.rut} />
            <Field label="Nombre y apellido" placeholder="Camila Rojas" value={f.name} onChangeText={set('name')}
              autoComplete="name" error={errors.name} />
            <Field label="Fecha de nacimiento" placeholder="dd/mm/aaaa" value={f.birth} keyboardType="number-pad"
              onChangeText={(v) => set('birth')(maskBirthdate(v))} error={errors.birth}
              hint={`Obligatoria. Debes tener al menos ${MIN_AGE} años; los menores de 18 no ven alcohol.`} />
            <Field label="Teléfono (opcional)" placeholder="+56 9 1234 5678" value={f.phone} onChangeText={set('phone')}
              keyboardType="phone-pad" autoComplete="tel" />
            <Field label="Correo" placeholder="camila@correo.cl" value={f.email} onChangeText={set('email')}
              keyboardType="email-address" autoCapitalize="none" autoCorrect={false} autoComplete="email"
              textContentType="username" uncontrolled error={errors.email} />
            <Field label="Contraseña" placeholder="Mínimo 8 caracteres" value={f.password} onChangeText={set('password')}
              secureTextEntry autoComplete="new-password" uncontrolled error={errors.password} />
            <Check value={terms} onChange={setTerms}>
              Acepto los{' '}
              <Text style={s.link} onPress={() => openLegal(TERMS_URL)}>términos y condiciones</Text>
              {' '}y la{' '}
              <Text style={s.link} onPress={() => openLegal(PRIVACY_URL)}>política de privacidad</Text>.
            </Check>
            <Check value={pushOffers} onChange={setPushOffers}>Quiero recibir notificaciones de ofertas (opcional).</Check>
            <Check value={emailMkt} onChange={setEmailMkt}>Quiero recibir ofertas por correo (opcional).</Check>
            {error ? <T style={s.error}>{error}</T> : null}
            <Button title="Continuar" onPress={submit} loading={loading} style={{ marginTop: 6 }} />
            <T style={s.hint}>Te enviaremos un código a tu correo para confirmarlo.</T>
            <Pressable onPress={() => router.back()} style={{ marginTop: 18 }}>
              <T style={{ textAlign: 'center' }}>
                ¿Ya tienes cuenta? <Text style={s.link}>Ingresa</Text>
              </T>
            </Pressable>
          </>
        )}
      </ScrollView>
    </View>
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
  strong: { fontFamily: fonts.heavy, color: colors.text },
  notice: { color: colors.success, marginVertical: 8, fontFamily: fonts.semibold },
  hint: { color: colors.textMuted, fontSize: 13, textAlign: 'center', marginTop: 10 },
  codeInput: { fontSize: 26, letterSpacing: 8, textAlign: 'center', fontFamily: fonts.heavy },
  link: { fontFamily: fonts.heavy, color: colors.primary, textDecorationLine: 'underline' },
});
