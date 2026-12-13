import * as SplashScreen from 'expo-splash-screen';
import { useEffect, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Image, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Defs, Polygon, RadialGradient, Rect, Stop } from 'react-native-svg';

import { colors, fonts } from '@/lib/theme';

const LOGO = require('../../assets/brand/supercharly_logo_blanco.png');
const BOMBA = require('../../assets/brand/bomba_logo_blanco.png');
const LOGO_RATIO = 452 / 810;
const NATIVE_LOGO_W = 220; // igual que "imageWidth" del splash nativo en app.json
const LOGO_W = 290;
const MIN_MS = 1700; // la animación se ve completa aunque la sesión cargue antes

// Posiciones del diseño aprobado, en fracciones de la pantalla (ancho, alto, tamaño en px).
const SPARKS: { x: number; y: number; s: number; o: number }[] = [
  { x: 0.17, y: 0.15, s: 26, o: 1 },
  { x: 0.84, y: 0.22, s: 16, o: 0.8 },
  { x: 0.81, y: 0.57, s: 12, o: 0.6 },
  { x: 0.12, y: 0.66, s: 20, o: 0.7 },
  { x: 0.34, y: 0.08, s: 10, o: 0.5 },
  { x: 0.62, y: 0.84, s: 12, o: 0.5 },
];
const DOTS: { x: number; y: number; s: number; o: number }[] = [
  { x: 0.72, y: 0.12, s: 7, o: 0.5 },
  { x: 0.1, y: 0.4, s: 5, o: 0.5 },
  { x: 0.89, y: 0.44, s: 8, o: 0.35 },
  { x: 0.27, y: 0.79, s: 6, o: 0.4 },
  { x: 0.84, y: 0.74, s: 6, o: 0.4 },
  { x: 0.5, y: 0.93, s: 5, o: 0.3 },
];
// Destellos que giran despacio alrededor del logo (ángulo inicial, radio relativo al ancho).
const ORBIT: { a: number; r: number; s: number }[] = [
  { a: 20, r: 0.42, s: 14 },
  { a: 150, r: 0.58, s: 11 },
  { a: 260, r: 0.42, s: 9 },
];

/** Estrella de 4 puntas (la chispa del logo de La Bomba de Charly). */
function Spark({ size, color = colors.accent }: { size: number; color?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 10 10">
      <Polygon points="5,0 6,4 10,5 6,6 5,10 4,6 0,5 4,4" fill={color} />
    </Svg>
  );
}

function loop(anim: Animated.CompositeAnimation) {
  return Animated.loop(anim);
}

function timing(v: Animated.Value, toValue: number, duration: number, easing = Easing.inOut(Easing.sin), delay = 0) {
  return Animated.timing(v, { toValue, duration, easing, delay, useNativeDriver: true });
}

/**
 * Splash animado que tapa la app al abrirla. Empieza igual que el splash nativo (azul + logo al centro)
 * y se desvanece cuando la sesión está lista y pasó el tiempo mínimo.
 */
export function AnimatedSplash({ ready }: { ready: boolean }) {
  const { width: W, height: H } = useWindowDimensions();
  const [gone, setGone] = useState(false);
  const [minDone, setMinDone] = useState(false);
  const [still, setStill] = useState(false);

  const intro = useState(() => new Animated.Value(0))[0]; // 0 → 1: logo sube, aparecen anillos y destellos
  const text = useState(() => new Animated.Value(0))[0]; // texto, carga y pie
  const out = useState(() => new Animated.Value(1))[0]; // salida
  const pulse = useState(() => new Animated.Value(0))[0]; // anillos respiran
  const orbit = useState(() => new Animated.Value(0))[0]; // giro de los destellos
  const twinkle = useState(() => SPARKS.map(() => new Animated.Value(0)))[0];
  const drift = useState(() => DOTS.map(() => new Animated.Value(0)))[0];
  const loader = useState(() => [0, 1, 2].map(() => new Animated.Value(0)))[0];

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setStill).catch(() => {});
    const t = setTimeout(() => setMinDone(true), MIN_MS);
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    Animated.sequence([
      Animated.delay(150),
      timing(intro, 1, 750, Easing.out(Easing.cubic)),
    ]).start();
    timing(text, 1, 450, Easing.out(Easing.cubic), 750).start();
    if (still) return;
    const anims = [
      loop(Animated.sequence([timing(pulse, 1, 1600), timing(pulse, 0, 1600)])),
      loop(timing(orbit, 1, 14000, Easing.linear)),
      ...twinkle.map((v, i) =>
        loop(Animated.sequence([Animated.delay(i * 220), timing(v, 1, 700), timing(v, 0, 700), Animated.delay((SPARKS.length - i) * 120)])),
      ),
      ...drift.map((v, i) => loop(Animated.sequence([timing(v, 1, 1800 + i * 250), timing(v, 0, 1800 + i * 250)]))),
      loop(Animated.stagger(180, loader.map((v) => Animated.sequence([timing(v, 1, 300), timing(v, 0, 300)])))),
    ];
    anims.forEach((a) => a.start());
    return () => anims.forEach((a) => a.stop());
  }, [still, intro, text, pulse, orbit, twinkle, drift, loader]);

  useEffect(() => {
    if (!ready || !minDone) return;
    timing(out, 0, 320, Easing.out(Easing.quad)).start(() => setGone(true));
  }, [ready, minDone, out]);

  if (gone) return null;

  const cy = H * 0.4; // centro del logo una vez arriba
  const logoH = LOGO_W * LOGO_RATIO;
  const startScale = NATIVE_LOGO_W / LOGO_W;
  const rings = [
    { d: W * 1.55, o: 0.08, delay: 0.3 },
    { d: W * 1.17, o: 0.16, delay: 0.15 },
    { d: W * 0.84, o: 0.26, delay: 0 },
  ];

  return (
    <Animated.View
      style={[StyleSheet.absoluteFill, s.root, { opacity: out }]}
      pointerEvents={ready && minDone ? 'none' : 'auto'}
      onLayout={() => SplashScreen.hideAsync().catch(() => {})}
      accessibilityLabel="Súper Charly, cargando">
      {/* Fondo: degradado radial que aparece sobre el azul plano del splash nativo */}
      <Animated.View style={[StyleSheet.absoluteFill, { opacity: intro }]}>
        <Svg width={W} height={H}>
          <Defs>
            <RadialGradient id="bg" cx="50%" cy="38%" rx="80%" ry="62%" fx="50%" fy="38%">
              <Stop offset="0" stopColor="#1E30C4" />
              <Stop offset="0.45" stopColor={colors.primary} />
              <Stop offset="1" stopColor={colors.primaryDark} />
            </RadialGradient>
            <RadialGradient id="glow" cx="50%" cy="50%" r="50%">
              <Stop offset="0" stopColor={colors.accent} stopOpacity="0.28" />
              <Stop offset="1" stopColor={colors.accent} stopOpacity="0" />
            </RadialGradient>
          </Defs>
          <Rect width={W} height={H} fill="url(#bg)" />
          <Circle cx={W / 2} cy={cy} r={W * 0.45} fill="url(#glow)" />
        </Svg>
      </Animated.View>

      {/* Anillos que se abren y luego respiran */}
      {rings.map((r, i) => (
        <Animated.View
          key={i}
          style={[
            s.ring,
            {
              width: r.d, height: r.d, borderRadius: r.d / 2, left: W / 2 - r.d / 2, top: cy - r.d / 2,
              borderColor: `rgba(238,184,11,${r.o})`,
              opacity: intro.interpolate({ inputRange: [r.delay, 1], outputRange: [0, 1], extrapolate: 'clamp' }),
              transform: [
                { scale: intro.interpolate({ inputRange: [0, 1], outputRange: [0.6, 1] }) },
                { scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1 + 0.03 * (i + 1)] }) },
              ],
            },
          ]}
        />
      ))}

      {/* Puntitos que flotan */}
      {DOTS.map((d, i) => (
        <Animated.View
          key={`d${i}`}
          style={{
            position: 'absolute', left: d.x * W, top: d.y * H, width: d.s, height: d.s, borderRadius: d.s,
            backgroundColor: colors.accent,
            opacity: Animated.multiply(intro, d.o),
            transform: [{ translateY: drift[i].interpolate({ inputRange: [0, 1], outputRange: [0, i % 2 ? -10 : 10] }) }],
          }}
        />
      ))}

      {/* Destellos que titilan y se mueven */}
      {SPARKS.map((p, i) => (
        <Animated.View
          key={`s${i}`}
          style={{
            position: 'absolute', left: p.x * W - p.s / 2, top: p.y * H - p.s / 2,
            opacity: Animated.multiply(intro, twinkle[i].interpolate({ inputRange: [0, 1], outputRange: [p.o * 0.45, p.o] })),
            transform: [
              { scale: twinkle[i].interpolate({ inputRange: [0, 1], outputRange: [0.7, 1.15] }) },
              { rotate: twinkle[i].interpolate({ inputRange: [0, 1], outputRange: ['0deg', i % 2 ? '45deg' : '-45deg'] }) },
              { translateY: twinkle[i].interpolate({ inputRange: [0, 1], outputRange: [0, -6] }) },
            ],
          }}>
          <Spark size={p.s} />
        </Animated.View>
      ))}

      {/* Destellos en órbita alrededor del logo */}
      <Animated.View
        style={{
          position: 'absolute', left: 0, top: cy - W / 2, width: W, height: W, opacity: intro,
          transform: [{ rotate: orbit.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] }) }],
        }}>
        {ORBIT.map((o, i) => {
          const rad = (o.a * Math.PI) / 180;
          return (
            <View
              key={`o${i}`}
              style={{ position: 'absolute', left: W / 2 + Math.cos(rad) * o.r * W - o.s / 2, top: W / 2 + Math.sin(rad) * o.r * W - o.s / 2, opacity: 0.75 }}>
              <Spark size={o.s} />
            </View>
          );
        })}
      </Animated.View>

      {/* Logo: arranca como el nativo (centro, 220 px) y sube a su lugar */}
      <Animated.Image
        source={LOGO}
        resizeMode="contain"
        style={{
          position: 'absolute', width: LOGO_W, height: logoH, left: W / 2 - LOGO_W / 2, top: H / 2 - logoH / 2,
          transform: [
            { translateY: intro.interpolate({ inputRange: [0, 1], outputRange: [0, cy - H / 2] }) },
            { scale: intro.interpolate({ inputRange: [0, 1], outputRange: [startScale, 1] }) },
          ],
        }}
      />

      <Animated.View
        style={[s.tagWrap, { top: H * 0.57, opacity: text, transform: [{ translateY: text.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] }]}>
        <Text style={s.tag}>
          Acumula <Text style={s.points}>Charly Points</Text>
          {'\n'}en cada compra
        </Text>
        <View style={s.loader}>
          {loader.map((v, i) => (
            <Animated.View
              key={i}
              style={[s.loaderDot, {
                opacity: v.interpolate({ inputRange: [0, 1], outputRange: [0.35, 1] }),
                transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.85, 1.25] }) }],
              }]}
            />
          ))}
        </View>
      </Animated.View>

      <Animated.View style={[s.foot, { opacity: text }]}>
        <Text style={s.footText}>TAMBIÉN EN</Text>
        <Image source={BOMBA} style={s.bomba} resizeMode="contain" />
      </Animated.View>
    </Animated.View>
  );
}

const s = StyleSheet.create({
  root: { backgroundColor: colors.primary, zIndex: 1000, elevation: 1000, overflow: 'hidden' },
  ring: { position: 'absolute', borderWidth: 2 },
  tagWrap: { position: 'absolute', left: 0, right: 0, alignItems: 'center' },
  tag: { color: colors.white, fontFamily: fonts.heavy, fontSize: 20, lineHeight: 27, textAlign: 'center' },
  points: { color: colors.accent, fontFamily: fonts.title },
  loader: { flexDirection: 'row', gap: 9, marginTop: 24 },
  loaderDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: colors.accent },
  foot: { position: 'absolute', left: 0, right: 0, bottom: 38, alignItems: 'center' },
  footText: { color: 'rgba(255,255,255,0.7)', fontFamily: fonts.bold, fontSize: 13, letterSpacing: 0.5 },
  bomba: { width: 118, height: 60, marginTop: 2 },
});
