import { Feather, MaterialCommunityIcons } from '@expo/vector-icons';
import { CameraView, useCameraPermissions, type BarcodeScanningResult, type BarcodeType } from 'expo-camera';
import { Image } from 'expo-image';
import { Redirect, router, useIsFocused } from 'expo-router';
import { useRef, useState } from 'react';
import { ActivityIndicator, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { Button, Card, Header, Photo, Screen, T } from '@/components/ui';
import { ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clp } from '@/lib/format';
import { barcodeType, checkPrice, type PriceCheck, type PriceCheckStore } from '@/lib/price-check';
import { colors, fonts, radius } from '@/lib/theme';

const BARCODES: BarcodeType[] = ['ean13', 'ean8', 'upc_a', 'upc_e', 'code128', 'code39', 'code93', 'itf14', 'codabar'];

const STORE_ICONS = {
  super: require('@/assets/brand/supercharly_icono.png'),
  bomba: require('@/assets/brand/bomba_icono.png'),
};

type Failure = { code?: string; message: string; scanned: string };

const FAILURE_ICON: Record<string, keyof typeof Feather.glyphMap> = {
  not_found: 'search',
  not_available: 'slash',
  adults_only: 'lock',
  invalid_code: 'alert-circle',
  too_many: 'clock',
};

/**
 * Consultor de precios: el cliente escanea (o escribe) el código de barras de un
 * producto y ve el precio con IVA y las promociones de hoy en cada local.
 */
export default function PriceCheckerScreen() {
  const { profile } = useAuth();
  const focused = useIsFocused();
  const [permission, requestPermission] = useCameraPermissions();
  const [torch, setTorch] = useState(false);
  const [manual, setManual] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PriceCheck | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  // La cámara entrega el mismo código muchas veces por segundo: se toma la primera lectura y
  // se deja de escanear hasta que el cliente toque "Escanear otro producto".
  const [scanning, setScanning] = useState(true);
  const busy = useRef(false);
  const locked = useRef(false);

  if (!profile) return <Redirect href="/login" />;

  async function lookup(code: string, type?: string) {
    const clean = code.trim();
    if (!clean || busy.current) return;
    busy.current = true;
    setLoading(true);
    setFailure(null);
    try {
      setResult(await checkPrice(clean, type));
    } catch (e) {
      setResult(null);
      setFailure(e instanceof ApiError
        ? { code: e.code, message: e.message, scanned: clean }
        : { message: 'Algo salió mal. Intenta de nuevo.', scanned: clean });
    } finally {
      busy.current = false;
      setLoading(false);
    }
  }

  function onScanned({ data, type }: BarcodeScanningResult) {
    const code = (data ?? '').trim();
    if (!code || locked.current || busy.current) return;
    locked.current = true;
    setScanning(false);
    lookup(code, barcodeType(type));
  }

  function scanAgain() {
    locked.current = false;
    setResult(null);
    setFailure(null);
    setScanning(true);
  }

  function submitManual() {
    const code = manual.trim();
    if (code) lookup(code, 'manual');
  }

  const granted = permission?.granted;
  return (
    <Screen header={<Header back title="Consultor de precios" subtitle="Escanea el código de barras de un producto" />}>
      <View style={s.cameraBox}>
        {granted ? (
          <>
            <CameraView
              style={StyleSheet.absoluteFill}
              facing="back"
              active={focused && scanning}
              enableTorch={torch && scanning}
              barcodeScannerSettings={{ barcodeTypes: BARCODES }}
              onBarcodeScanned={focused && scanning ? onScanned : undefined}
            />
            <View style={s.frame} pointerEvents="none">
              <View style={s.scanLine} />
            </View>
            {Platform.OS !== 'web' ? (
              <Pressable onPress={() => setTorch((t) => !t)} style={s.torch} hitSlop={10}
                accessibilityRole="button" accessibilityLabel={torch ? 'Apagar linterna' : 'Encender linterna'}>
                <MaterialCommunityIcons name={torch ? 'flashlight-off' : 'flashlight'} size={22} color={colors.white} />
              </Pressable>
            ) : null}
            {scanning ? (
              <Text style={s.cameraHint}>Apunta al código de barras</Text>
            ) : (
              <View style={s.paused}>
                <Button title="Escanear otro producto" variant="accent" icon="maximize" onPress={scanAgain}
                  loading={loading} style={{ alignSelf: 'stretch' }} />
              </View>
            )}
          </>
        ) : (
          <View style={s.noCamera}>
            <MaterialCommunityIcons name="barcode-scan" size={44} color={colors.accent} />
            {!permission ? (
              <ActivityIndicator color={colors.white} />
            ) : (
              <>
                <Text style={s.noCameraText}>
                  {permission.canAskAgain
                    ? 'Para escanear necesitamos usar la cámara. Solo la usamos mientras estás en esta pantalla.'
                    : 'La cámara está desactivada para la app. Actívala en Ajustes o escribe el código abajo.'}
                </Text>
                <Button
                  title={permission.canAskAgain ? 'Usar la cámara' : 'Abrir Ajustes'}
                  variant="accent"
                  icon="camera"
                  onPress={() => (permission.canAskAgain ? requestPermission() : Linking.openSettings())}
                  style={{ alignSelf: 'stretch' }}
                />
              </>
            )}
          </View>
        )}
      </View>

      {loading ? (
        <Card style={s.center}>
          <ActivityIndicator color={colors.primary} />
          <T style={{ color: colors.textMuted }}>Buscando el precio…</T>
        </Card>
      ) : failure ? (
        <Card style={s.center}>
          <Feather name={FAILURE_ICON[failure.code ?? ''] ?? 'wifi-off'} size={24} color={colors.textMuted} />
          <T style={s.failure}>{failure.message}</T>
          <T style={s.codeText}>Código {failure.scanned}</T>
        </Card>
      ) : result ? (
        <Result data={result} />
      ) : null}

      <Card style={{ gap: 10 }}>
        <Text style={s.manualTitle}>¿No se lee? Escribe el código</Text>
        <View style={s.manualRow}>
          <TextInput
            value={manual}
            onChangeText={setManual}
            placeholder="Ej. 7801234567890"
            placeholderTextColor="#8A8FA8"
            keyboardType={Platform.OS === 'ios' ? 'numbers-and-punctuation' : 'default'}
            autoCapitalize="characters"
            autoCorrect={false}
            returnKeyType="search"
            maxLength={64}
            onSubmitEditing={submitManual}
            style={s.manualInput}
            accessibilityLabel="Código de barras"
          />
          <Pressable onPress={submitManual} disabled={!manual.trim() || loading} style={({ pressed }) => [
            s.manualGo, (!manual.trim() || loading) && { opacity: 0.5 }, pressed && { opacity: 0.8 },
          ]} accessibilityRole="button" accessibilityLabel="Consultar precio">
            <Feather name="arrow-right" size={22} color={colors.white} />
          </Pressable>
        </View>
        <T style={s.note}>Los precios son de hoy, con IVA. Las promociones se aplican solas en caja.</T>
      </Card>
    </Screen>
  );
}

function Result({ data }: { data: PriceCheck }) {
  const { product } = data;
  return (
    <Card style={{ gap: 12 }}>
      <View style={s.productRow}>
        <Photo uri={product.image_url} style={s.productPhoto} />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.productName}>{product.name}</Text>
          <T style={s.codeText}>Código {data.matched_barcode}</T>
          {product.is_alcohol ? <View style={s.badge18}><Text style={s.badge18Text}>+18</Text></View> : null}
        </View>
      </View>
      {data.stores.map((st) => <StorePrice key={st.store_id} st={st} />)}
      {product.warning ? <T style={s.warning}>{product.warning}</T> : null}
    </Card>
  );
}

function StorePrice({ st }: { st: PriceCheckStore }) {
  return (
    <View style={s.store}>
      <View style={s.storeHead}>
        <View style={[s.storeIcon, st.kind === 'bomba' && { backgroundColor: colors.primaryDark }]}>
          <Image source={STORE_ICONS[st.kind] ?? STORE_ICONS.super} style={{ width: 20, height: 20 }} contentFit="contain" />
        </View>
        <Text style={s.storeName}>{st.store_name}</Text>
        {st.has_offer ? <View style={s.offerBadge}><Text style={s.offerBadgeText}>-{st.discount_pct}%</Text></View> : null}
      </View>
      <View style={s.priceRow}>
        <Text style={[s.price, st.has_offer && { color: colors.danger }]}>{clp(st.price)}</Text>
        {st.has_offer ? <Text style={s.oldPrice}>{clp(st.regular_price)}</Text> : null}
      </View>
      {st.has_offer && st.offer_name ? <T style={s.offerName}>{st.offer_name}</T> : null}
      {st.unit_price_label ? <T style={s.unit}>{st.unit_price_label}</T> : null}
      {st.promotions.map((p) => (
        <Pressable
          key={p.id}
          disabled={!p.offer_id}
          onPress={() => p.offer_id && router.push({ pathname: '/ofertas/[id]', params: { id: String(p.offer_id) } })}
          style={({ pressed }) => [s.promo, pressed && { opacity: 0.8 }]}>
          <Feather name="tag" size={15} color={colors.primary} />
          <View style={{ flex: 1 }}>
            <Text style={s.promoText}>{p.text}</Text>
            <T style={s.promoName} numberOfLines={1}>{p.name}</T>
          </View>
          {p.offer_id ? <Feather name="chevron-right" size={18} color={colors.textMuted} /> : null}
        </Pressable>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  cameraBox: { height: 260, borderRadius: radius.lg, overflow: 'hidden', backgroundColor: colors.primaryDark },
  frame: {
    position: 'absolute', left: '10%', right: '10%', top: '28%', bottom: '28%',
    borderWidth: 3, borderColor: colors.accent, borderRadius: 14, justifyContent: 'center',
  },
  scanLine: { height: 2, marginHorizontal: 10, backgroundColor: 'rgba(238,184,11,0.8)' },
  torch: {
    position: 'absolute', top: 12, right: 12, width: 42, height: 42, borderRadius: 21,
    backgroundColor: 'rgba(7,15,82,0.65)', alignItems: 'center', justifyContent: 'center',
  },
  cameraHint: {
    position: 'absolute', bottom: 12, alignSelf: 'center', color: colors.white, fontFamily: fonts.bold, fontSize: 13,
    backgroundColor: 'rgba(7,15,82,0.65)', paddingHorizontal: 12, paddingVertical: 5, borderRadius: radius.pill, overflow: 'hidden',
  },
  paused: { ...StyleSheet.absoluteFill, backgroundColor: 'rgba(7,15,82,0.82)', justifyContent: 'center', padding: 28 },
  noCamera: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14, padding: 22 },
  noCameraText: { color: colors.white, fontFamily: fonts.semibold, fontSize: 14.5, textAlign: 'center' },
  center: { alignItems: 'center', gap: 8 },
  failure: { textAlign: 'center', fontFamily: fonts.bold, color: colors.text },
  codeText: { fontSize: 12.5, color: colors.textMuted },
  productRow: { flexDirection: 'row', gap: 12, alignItems: 'center' },
  productPhoto: { width: 84, height: 84, aspectRatio: undefined },
  productName: { fontFamily: fonts.heavy, fontSize: 17, color: colors.text },
  badge18: { alignSelf: 'flex-start', backgroundColor: colors.text, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 1 },
  badge18Text: { color: colors.white, fontFamily: fonts.heavy, fontSize: 11 },
  store: { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 12, gap: 4 },
  storeHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  storeIcon: { width: 30, height: 30, borderRadius: 8, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  storeName: { flex: 1, fontFamily: fonts.bold, fontSize: 14.5, color: colors.text },
  offerBadge: { backgroundColor: colors.accent, borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 2 },
  offerBadgeText: { fontFamily: fonts.heavy, fontSize: 13, color: colors.primaryDark },
  priceRow: { flexDirection: 'row', alignItems: 'baseline', gap: 10 },
  price: { fontFamily: fonts.heavy, fontSize: 32, color: colors.primary },
  oldPrice: { fontFamily: fonts.bold, fontSize: 16, color: colors.textMuted, textDecorationLine: 'line-through' },
  offerName: { fontFamily: fonts.bold, fontSize: 13, color: colors.danger },
  unit: { fontSize: 13, color: colors.textMuted },
  promo: {
    flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: colors.bg,
    borderRadius: radius.sm, paddingHorizontal: 12, paddingVertical: 9, marginTop: 4,
  },
  promoText: { fontFamily: fonts.bold, fontSize: 14, color: colors.text },
  promoName: { fontSize: 12, color: colors.textMuted },
  warning: { fontFamily: fonts.bold, fontSize: 12.5, color: colors.text, backgroundColor: '#FFF6D6', padding: 10, borderRadius: 10 },
  manualTitle: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text },
  manualRow: { flexDirection: 'row', gap: 10 },
  manualInput: {
    flex: 1, height: 48, borderRadius: radius.pill, borderWidth: 1.5, borderColor: colors.border, paddingHorizontal: 16,
    fontFamily: fonts.semibold, fontSize: 16, color: colors.text, backgroundColor: colors.white,
  },
  manualGo: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.primary, alignItems: 'center', justifyContent: 'center' },
  note: { fontSize: 12.5, color: colors.textMuted },
});
