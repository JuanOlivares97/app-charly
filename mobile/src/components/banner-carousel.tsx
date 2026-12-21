import { Image } from 'expo-image';
import { router, type Href } from 'expo-router';
import { useEffect, useRef, useState, type ComponentRef } from 'react';
import {
  Linking, Pressable, ScrollView, StyleSheet, Text, View, type NativeScrollEvent, type NativeSyntheticEvent,
} from 'react-native';

import { bannerTarget, type Banner } from '@/lib/banners';
import { WIDE_RATIO } from '@/lib/image-sizes';
import { colors, fonts, radius } from '@/lib/theme';

const AUTOPLAY_MS = 5000;

function open(link: string | null) {
  const t = bannerTarget(link);
  if (t.url) Linking.openURL(t.url);
  else if (t.path) router.push(t.path as Href);
}

function Slide({ b, width }: { b: Banner; width: number }) {
  const dark = b.text_style === 'dark';
  const fg = dark ? colors.primaryDark : colors.white;
  const imageOnly = Boolean(b.image_url) && !b.title;
  return (
    <Pressable
      onPress={() => open(b.deep_link)}
      disabled={!b.deep_link}
      accessibilityRole={b.deep_link ? 'link' : undefined}
      accessibilityLabel={[b.badge, b.title, b.subtitle].filter(Boolean).join('. ') || 'Promoción'}
      style={[s.slide, { width, backgroundColor: b.background_color ?? colors.primary }]}>
      {imageOnly ? (
        <Image source={{ uri: b.image_url! }} style={StyleSheet.absoluteFill} contentFit="cover" transition={150} />
      ) : (
        <>
          {b.image_url ? (
            <View style={s.imgWrap}>
              <Image source={{ uri: b.image_url }} style={s.img} contentFit="contain" transition={150} />
            </View>
          ) : null}
          <View style={{ width: b.image_url ? '62%' : '88%' }}>
            {b.badge ? (
              <View style={[s.badge, { backgroundColor: dark ? colors.primaryDark : colors.accent }]}>
                <Text style={[s.badgeText, { color: dark ? colors.white : colors.primaryDark }]} numberOfLines={1}>{b.badge}</Text>
              </View>
            ) : null}
            {b.title ? <Text style={[s.title, { color: fg }]} numberOfLines={2}>{b.title}</Text> : null}
            {b.subtitle ? <Text style={[s.subtitle, { color: fg }]} numberOfLines={2}>{b.subtitle}</Text> : null}
          </View>
        </>
      )}
    </Pressable>
  );
}

/** Carrusel publicitario del inicio: pasa solo cada 5 s y se puede deslizar. */
export function BannerCarousel({ banners, loading }: { banners: Banner[]; loading?: boolean }) {
  const [width, setWidth] = useState(0);
  const [index, setIndex] = useState(0);
  const ref = useRef<ComponentRef<typeof ScrollView>>(null);
  const indexRef = useRef(0);
  const touching = useRef(false);

  useEffect(() => {
    if (banners.length < 2 || !width) return;
    const t = setInterval(() => {
      if (touching.current) return;
      const next = (indexRef.current + 1) % banners.length;
      indexRef.current = next;
      ref.current?.scrollTo({ x: next * width, animated: true });
      setIndex(next);
    }, AUTOPLAY_MS);
    return () => clearInterval(t);
  }, [banners.length, width]);

  function onEnd(e: NativeSyntheticEvent<NativeScrollEvent>) {
    touching.current = false;
    if (!width) return;
    indexRef.current = Math.round(e.nativeEvent.contentOffset.x / width);
    setIndex(indexRef.current);
  }

  if (!banners.length) {
    return loading ? <View style={[s.slide, s.skeleton]} /> : null;
  }

  return (
    <View>
      <View style={s.frame} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
        {width ? (
          <ScrollView
            ref={ref}
            horizontal
            pagingEnabled
            showsHorizontalScrollIndicator={false}
            onScrollBeginDrag={() => (touching.current = true)}
            onMomentumScrollEnd={onEnd}
            onScrollEndDrag={(e) => !e.nativeEvent.velocity?.x && onEnd(e)}
            scrollEventThrottle={16}>
            {banners.map((b) => <Slide key={b.id} b={b} width={width} />)}
          </ScrollView>
        ) : null}
      </View>
      {banners.length > 1 ? (
        <View style={s.dots} accessibilityElementsHidden>
          {banners.map((b, i) => <View key={b.id} style={[s.dot, i === index % banners.length && s.dotOn]} />)}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  frame: { aspectRatio: WIDE_RATIO, borderRadius: radius.lg, overflow: 'hidden' },
  slide: { aspectRatio: WIDE_RATIO, padding: 16, justifyContent: 'center', overflow: 'hidden', borderRadius: radius.lg },
  skeleton: { backgroundColor: colors.placeholder },
  imgWrap: {
    position: 'absolute', right: -14, bottom: -16, width: 140, height: 140, borderRadius: 70,
    backgroundColor: 'rgba(255,255,255,0.55)', alignItems: 'center', justifyContent: 'center',
  },
  img: { width: 100, height: 100 },
  badge: { alignSelf: 'flex-start', borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 2, marginBottom: 6 },
  badgeText: { fontFamily: fonts.heavy, fontSize: 11.5 },
  title: { fontFamily: fonts.title, fontSize: 23, lineHeight: 26 },
  subtitle: { fontFamily: fonts.bold, fontSize: 13, marginTop: 4 },
  dots: { flexDirection: 'row', gap: 6, justifyContent: 'center', marginTop: 10 },
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: colors.border },
  dotOn: { width: 20, backgroundColor: colors.primary },
});
