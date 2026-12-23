import { Feather } from '@expo/vector-icons';
import Constants from 'expo-constants';
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { Button, Card, Chip, Field, Header, Screen, T } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { colors, fonts, radius } from '@/lib/theme';

type Kind = 'felicitacion' | 'reclamo' | 'sugerencia' | 'error_app';

const KINDS: { value: Kind; label: string; placeholder: string }[] = [
  { value: 'felicitacion', label: 'Felicitación', placeholder: '¿Qué te gustó? Si fue una persona, cuéntanos quién y en qué local.' },
  { value: 'reclamo', label: 'Reclamo', placeholder: 'Cuéntanos qué pasó, en qué local y cuándo.' },
  { value: 'sugerencia', label: 'Sugerencia', placeholder: '¿Qué te gustaría que mejoráramos o agregáramos?' },
  { value: 'error_app', label: 'Error de la app', placeholder: '¿Qué estabas haciendo y qué pasó?' },
];
const MAX = 2000;
const MIN = 5; // el backend también lo revisa

type Picked = { uri: string; base64: string };

export default function FeedbackScreen() {
  const { profile } = useAuth();
  const [kind, setKind] = useState<Kind | null>(null);
  const [message, setMessage] = useState('');
  const [image, setImage] = useState<Picked | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  if (!profile) return null;

  // El selector del sistema entrega solo la imagen elegida: no hace falta permiso para ver las fotos.
  async function pickImage() {
    setError(null);
    try {
      const res = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        quality: 0.7,
        base64: true,
        exif: false,
        preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
      });
      const asset = res.canceled ? null : res.assets[0];
      if (asset?.base64) setImage({ uri: asset.uri, base64: asset.base64 });
      else if (asset) setError('No pudimos leer esa imagen. Prueba con otra.');
    } catch {
      setError('No pudimos abrir tus fotos. Intenta de nuevo.');
    }
  }

  async function submit() {
    setSending(true);
    setError(null);
    try {
      await api('/feedback', {
        method: 'POST',
        body: {
          kind,
          message: message.trim(),
          image: kind === 'error_app' ? image?.base64 : undefined,
          platform: Platform.OS,
          app_version: Constants.expoConfig?.version,
        },
      });
      setSent(true);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSending(false);
    }
  }

  function onSend() {
    if (kind !== 'error_app' || image || Platform.OS === 'web') {
      submit();
      return;
    }
    Alert.alert('¿Tienes una captura?', 'Una imagen de la pantalla con el error nos ayuda a encontrarlo más rápido.', [
      { text: 'Enviar sin imagen', onPress: submit },
      { text: 'Agregar imagen', style: 'cancel', onPress: pickImage },
    ]);
  }

  if (sent) {
    return (
      <Screen header={<Header back title="Comentarios" />}>
        <Card style={s.done}>
          <Feather name="check-circle" size={44} color={colors.success} />
          <Text style={s.doneTitle}>¡Gracias por escribirnos!</Text>
          <T style={s.doneText}>Recibimos tu mensaje. Si necesitamos más datos, te escribiremos a {profile.email}.</T>
        </Card>
        <Button title="Listo" onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))} />
      </Screen>
    );
  }

  const selected = KINDS.find((k) => k.value === kind);
  return (
    <Screen header={<Header back title="Comentarios" subtitle="Felicitaciones, reclamos, sugerencias y errores de la app." />}>
      <Card>
        <Text style={s.label}>¿Qué nos quieres contar?</Text>
        <View style={s.kinds}>
          {KINDS.map((k) => (
            <Chip key={k.value} label={k.label} active={kind === k.value} onPress={() => setKind(k.value)} />
          ))}
        </View>
        {selected ? (
          <>
            <Field label="Tu mensaje" value={message} onChangeText={setMessage} placeholder={selected.placeholder}
              multiline maxLength={MAX} textAlignVertical="top" style={s.message} hint={`${message.length} de ${MAX}`} />
            {kind === 'error_app' ? (
              <View style={s.imageBox}>
                <Text style={s.label}>Captura de pantalla</Text>
                {image ? (
                  <View style={s.imageRow}>
                    <Image source={{ uri: image.uri }} style={s.preview} contentFit="cover" accessibilityLabel="Imagen elegida" />
                    <Pressable onPress={() => setImage(null)} hitSlop={10} accessibilityRole="button" style={s.remove}>
                      <Feather name="trash-2" size={17} color={colors.danger} />
                      <Text style={s.removeText}>Quitar</Text>
                    </Pressable>
                  </View>
                ) : (
                  <>
                    <Button title="Agregar imagen" icon="image" variant="ghost" onPress={pickImage} />
                    <T style={s.hint}>Muéstranos la pantalla con el error. Que no se vean claves ni datos de tarjetas.</T>
                  </>
                )}
              </View>
            ) : null}
          </>
        ) : null}
        {error ? <T style={s.error}>{error}</T> : null}
        <Button title="Enviar" onPress={onSend} loading={sending} disabled={!kind || message.trim().length < MIN} />
      </Card>
      <T style={s.hint}>Junto con tu mensaje recibimos tu nombre, tus datos de contacto y la versión de la app.</T>
    </Screen>
  );
}

const s = StyleSheet.create({
  label: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text, marginBottom: 8 },
  kinds: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 16 },
  message: {
    minHeight: 130, borderWidth: 1.5, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 16, paddingVertical: 12,
    fontFamily: fonts.regular, fontSize: 16, color: colors.text, backgroundColor: colors.white,
  },
  error: { color: colors.danger, fontSize: 14, marginBottom: 12 },
  imageBox: { marginBottom: 16, gap: 6 },
  imageRow: { flexDirection: 'row', alignItems: 'center', gap: 16 },
  preview: { width: 96, height: 140, borderRadius: radius.sm, backgroundColor: colors.placeholder },
  remove: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  removeText: { fontFamily: fonts.heavy, fontSize: 14, color: colors.danger },
  hint: { fontSize: 13, color: colors.textMuted },
  done: { alignItems: 'center', gap: 12, paddingVertical: 30 },
  doneTitle: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text },
  doneText: { textAlign: 'center', color: colors.textMuted, lineHeight: 21 },
});
