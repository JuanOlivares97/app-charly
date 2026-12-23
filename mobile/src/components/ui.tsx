import { Feather } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { router, type Href } from 'expo-router';
import { useState, type ReactNode } from 'react';
import {
  ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput,
  View, type StyleProp, type TextInputProps, type TextStyle, type ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AccountActions } from '@/components/account-drawer';
import { OFFER_RATIO } from '@/lib/image-sizes';
import { colors, fonts, radius } from '@/lib/theme';

export const logoWhite = require('@/assets/brand/supercharly_logo_blanco.png');
export const logoColor = require('@/assets/brand/supercharly_logo.png');

export function T({ style, children, numberOfLines }: { style?: StyleProp<TextStyle>; children: ReactNode; numberOfLines?: number }) {
  return (
    <Text style={[styles.text, style]} numberOfLines={numberOfLines}>
      {children}
    </Text>
  );
}

/** Encabezado azul: logo (o `lead` en su lugar), círculo de la cuenta, título en cursiva y bajada. */
export function Header({
  title, subtitle, back, logo = true, lead, account = !back, children,
}: { title?: string; subtitle?: string; back?: boolean; logo?: boolean; lead?: ReactNode; account?: boolean; children?: ReactNode }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.header, { paddingTop: insets.top + 12 }]}>
      <View style={styles.headerRow}>
        {back ? (
          <Pressable onPress={() => (router.canGoBack() ? router.back() : router.replace('/' as Href))} hitSlop={12} accessibilityLabel="Volver">
            <Feather name="chevron-left" size={28} color={colors.white} />
          </Pressable>
        ) : lead ? (
          <View style={styles.headerLead}>{lead}</View>
        ) : logo ? (
          <Image source={logoWhite} style={styles.headerLogo} contentFit="contain" accessibilityLabel="Súper Charly" />
        ) : (
          <View />
        )}
        {account ? <AccountActions /> : null}
      </View>
      {title ? <Text style={styles.headerTitle}>{title}</Text> : null}
      {subtitle ? <Text style={styles.headerSubtitle}>{subtitle}</Text> : null}
      {children}
    </View>
  );
}

export function Screen({
  children, refreshing = false, onRefresh, header, contentStyle,
}: { children: ReactNode; refreshing?: boolean; onRefresh?: () => void; header?: ReactNode; contentStyle?: StyleProp<ViewStyle> }) {
  return (
    <View style={styles.screen}>
      {header}
      <ScrollView
        automaticallyAdjustKeyboardInsets
        contentContainerStyle={[styles.content, contentStyle]}
        refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.primary} /> : undefined}
        keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
    </View>
  );
}

export function Card({ children, style, onPress }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void }) {
  if (onPress) {
    return (
      <Pressable onPress={onPress} style={({ pressed }) => [styles.card, style, pressed && { opacity: 0.85 }]}>
        {children}
      </Pressable>
    );
  }
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Button({
  title, onPress, variant = 'primary', loading, disabled, icon, style,
}: {
  title: string; onPress?: () => void; variant?: 'primary' | 'outline' | 'accent' | 'ghost';
  loading?: boolean; disabled?: boolean; icon?: keyof typeof Feather.glyphMap; style?: StyleProp<ViewStyle>;
}) {
  const v = buttonVariants[variant];
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      accessibilityRole="button"
      style={({ pressed }) => [styles.button, v.box, (disabled || loading) && { opacity: 0.55 }, pressed && { opacity: 0.8 }, style]}>
      {loading ? (
        <ActivityIndicator color={v.text.color} />
      ) : (
        <View style={styles.buttonInner}>
          {icon ? <Feather name={icon} size={20} color={v.text.color} /> : null}
          <Text style={[styles.buttonText, v.text]}>{title}</Text>
        </View>
      )}
    </Pressable>
  );
}

const buttonVariants = {
  primary: { box: { backgroundColor: colors.primary }, text: { color: colors.white } },
  accent: { box: { backgroundColor: colors.accent }, text: { color: colors.primaryDark } },
  outline: { box: { borderWidth: 2, borderColor: colors.primary, backgroundColor: colors.white }, text: { color: colors.primary } },
  ghost: { box: { borderWidth: 1.5, borderColor: colors.border, backgroundColor: colors.white }, text: { color: colors.primary } },
};

/**
 * `uncontrolled`: `value` solo se usa como texto inicial. Úsalo en correo y contraseña: iOS redibuja la barra
 * "Contraseñas" del teclado (parpadeo) cuando React reescribe el texto en cada letra (facebook/react-native#39411).
 */
export function Field({ label, hint, error, uncontrolled, value, ...props }: TextInputProps & {
  label: string; hint?: string; error?: string | null; uncontrolled?: boolean;
}) {
  const [initialValue] = useState(value);
  return (
    <View style={{ marginBottom: 14 }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        placeholderTextColor="#8A8FA8"
        style={[styles.input, error ? { borderColor: colors.danger } : null]}
        {...(uncontrolled ? { defaultValue: initialValue } : { value })}
        {...props}
      />
      {error ? <Text style={styles.fieldError}>{error}</Text> : hint ? <Text style={styles.hint}>{hint}</Text> : null}
    </View>
  );
}

export function Chip({ label, active, onPress }: { label: string; active?: boolean; onPress?: () => void }) {
  return (
    <Pressable onPress={onPress} style={[styles.chip, active && styles.chipActive]} accessibilityState={{ selected: active }}>
      <Text style={[styles.chipText, active && { color: colors.white }]}>{label}</Text>
    </Pressable>
  );
}

export function PriceTag({ label }: { label: string }) {
  return (
    <View style={styles.priceTag}>
      <Text style={styles.priceTagText}>{label}</Text>
    </View>
  );
}

export function Photo({ uri, style }: { uri: string | null | undefined; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[styles.photo, style]}>
      {uri ? (
        <Image source={{ uri }} style={StyleSheet.absoluteFill} contentFit="contain" transition={150} />
      ) : (
        <Text style={styles.photoText}>Foto del producto</Text>
      )}
    </View>
  );
}

/** Con `art_url` (imagen 4:5 hecha para la app) la tarjeta es solo la imagen; si no, foto, nombre y precio. */
export function OfferCard({ offer, onPress, width }: {
  offer: { name: string; price_label: string; detail_label: string | null; image_url: string | null; art_url?: string | null; is_alcohol: boolean };
  onPress?: () => void; width?: number | `${number}%`;
}) {
  if (offer.art_url) {
    return (
      <Pressable
        onPress={onPress}
        accessibilityRole="button"
        accessibilityLabel={[offer.name, offer.price_label, offer.detail_label, offer.is_alcohol ? 'Solo mayores de 18' : null].filter(Boolean).join('. ')}
        style={({ pressed }) => [styles.offerArt, width ? { width } : null, pressed && { opacity: 0.85 }]}>
        <Image source={{ uri: offer.art_url }} style={StyleSheet.absoluteFill} contentFit="cover" transition={150} />
        {offer.is_alcohol ? <Text style={styles.offerArtAlcohol} numberOfLines={1}>+18 · Beber con moderación</Text> : null}
      </Pressable>
    );
  }
  return (
    <Card style={[styles.offerCard, width ? { width } : null]} onPress={onPress}>
      <Photo uri={offer.image_url} style={styles.offerPhoto} />
      <T style={styles.offerName} numberOfLines={2}>{offer.name}</T>
      <View style={styles.offerPriceRow}>
        <PriceTag label={offer.price_label} />
        {offer.detail_label ? <T style={styles.offerDetail} numberOfLines={2}>{offer.detail_label}</T> : null}
      </View>
      {offer.is_alcohol ? <T style={styles.alcohol}>+18 · Beber con moderación</T> : null}
    </Card>
  );
}

export function SectionTitle({ title, action, onAction }: { title: string; action?: string; onAction?: () => void }) {
  return (
    <View style={styles.sectionRow}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {action ? (
        <Pressable onPress={onAction} hitSlop={8}>
          <Text style={styles.link}>{action}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card style={{ alignItems: 'center', gap: 10 }}>
      <Feather name="wifi-off" size={22} color={colors.textMuted} />
      <T style={{ textAlign: 'center', color: colors.textMuted }}>{message}</T>
      {onRetry ? <Button title="Reintentar" variant="ghost" onPress={onRetry} style={{ alignSelf: 'stretch' }} /> : null}
    </Card>
  );
}

export function Loading() {
  return <ActivityIndicator color={colors.primary} style={{ marginVertical: 30 }} />;
}

export const styles = StyleSheet.create({
  text: { fontFamily: fonts.regular, color: colors.text, fontSize: 15 },
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: 18, paddingBottom: 40, gap: 14 },
  header: { backgroundColor: colors.primary, paddingHorizontal: 18, paddingBottom: 20 },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', minHeight: 44 },
  headerLogo: { width: 112, height: 58 },
  headerLead: { flex: 1, paddingRight: 12 },
  headerTitle: { fontFamily: fonts.title, fontSize: 30, color: colors.white, marginTop: 8 },
  headerSubtitle: { fontFamily: fonts.regular, fontSize: 15, color: 'rgba(255,255,255,0.88)', marginTop: 4 },
  card: { backgroundColor: colors.card, borderRadius: radius.lg, padding: 16 },
  button: { minHeight: 52, borderRadius: radius.pill, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 20 },
  buttonInner: { flexDirection: 'row', gap: 10, alignItems: 'center' },
  buttonText: { fontFamily: fonts.heavy, fontSize: 17 },
  label: { fontFamily: fonts.heavy, fontSize: 15, color: colors.text, marginBottom: 6 },
  input: {
    borderWidth: 1.5, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 18, height: 50,
    fontFamily: fonts.regular, fontSize: 16, color: colors.text, backgroundColor: colors.white,
  },
  hint: { fontFamily: fonts.regular, fontSize: 12.5, color: colors.textMuted, marginTop: 5, marginLeft: 4 },
  fieldError: { fontFamily: fonts.semibold, fontSize: 12.5, color: colors.danger, marginTop: 5, marginLeft: 4 },
  chip: { borderWidth: 1.5, borderColor: colors.border, backgroundColor: colors.white, borderRadius: radius.pill, paddingHorizontal: 16, paddingVertical: 9 },
  chipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontFamily: fonts.heavy, color: colors.primary, fontSize: 14 },
  priceTag: { backgroundColor: colors.primary, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 3 },
  priceTagText: { fontFamily: fonts.heavy, color: colors.white, fontSize: 15 },
  photo: { aspectRatio: 1.2, backgroundColor: colors.placeholder, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' },
  photoText: { fontFamily: fonts.regular, fontSize: 12, color: colors.textMuted },
  offerCard: { padding: 10, gap: 8 },
  offerPhoto: { aspectRatio: 1.6, flexGrow: 1 },
  offerArt: { aspectRatio: OFFER_RATIO, borderRadius: radius.lg, overflow: 'hidden', backgroundColor: colors.placeholder, alignSelf: 'flex-start' },
  offerArtAlcohol: {
    position: 'absolute', left: 0, right: 0, bottom: 0, paddingVertical: 4, textAlign: 'center',
    fontFamily: fonts.bold, fontSize: 11, color: colors.white, backgroundColor: 'rgba(7,15,82,0.82)',
  },
  offerName: { fontFamily: fonts.heavy, fontSize: 14.5 },
  offerPriceRow: { flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' },
  offerDetail: { fontSize: 12.5, color: colors.textMuted, flexShrink: 1 },
  alcohol: { fontSize: 11, color: colors.textMuted },
  sectionRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 14 },
  sectionTitle: { fontFamily: fonts.heavy, fontSize: 19, color: colors.text },
  link: { fontFamily: fonts.heavy, fontSize: 14, color: colors.primary, textDecorationLine: 'underline' },
});
