import { useState } from 'react';
import { Text, View } from 'react-native';

import { Button, Field, Header, Screen, T } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, fonts } from '@/lib/theme';

export default function RecoverScreen() {
  const [step, setStep] = useState<'email' | 'code' | 'done'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function run(fn: () => Promise<void>) {
    setError(null);
    setLoading(true);
    try {
      await fn();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen header={<Header back title="Recuperar contraseña" subtitle="Te enviamos un código a tu correo." />}>
      {step === 'email' && (
        <View>
          <Field label="Correo" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" placeholder="camila@correo.cl" />
          <Button title="Enviar código" loading={loading} onPress={() => run(async () => {
            await api('/auth/password/forgot', { method: 'POST', body: { email: email.trim() }, auth: false });
            setStep('code');
          })} />
        </View>
      )}
      {step === 'code' && (
        <View>
          <T style={{ marginBottom: 14, color: colors.textMuted }}>Si {email} tiene cuenta, te llegó un código de 6 dígitos. Vence en 15 minutos.</T>
          <Field label="Código" value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} autoComplete="one-time-code" placeholder="123456" />
          <Field label="Nueva contraseña" value={password} onChangeText={setPassword} secureTextEntry autoComplete="new-password" uncontrolled placeholder="Mínimo 8 caracteres" />
          <Button title="Cambiar contraseña" loading={loading} onPress={() => run(async () => {
            await api('/auth/password/reset', { method: 'POST', body: { email: email.trim(), code, new_password: password }, auth: false });
            setStep('done');
          })} />
        </View>
      )}
      {step === 'done' && (
        <Text style={{ fontFamily: fonts.bold, fontSize: 16, color: colors.success }}>Listo. Vuelve atrás e ingresa con tu nueva contraseña.</Text>
      )}
      {error ? <T style={{ color: colors.danger }}>{error}</T> : null}
    </Screen>
  );
}
