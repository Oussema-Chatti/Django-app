import { router } from 'expo-router';
import { ReactNode } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { languages, useI18n } from '../lib/i18n';
import { Key } from '../lib/translations';
import { colors, fonts, ui } from '../lib/ui';
import { Icon, IconName } from './Icon';
import { Text } from './Text';

type Tab = 'home' | 'stats' | 'budgets' | 'profile';
const tabs: { id: Tab; title: Key; href: '/dashboard' | '/statistics' | '/budgets' | '/profile' }[] = [
  { id: 'home', title: 'tab.home', href: '/dashboard' },
  { id: 'stats', title: 'tab.stats', href: '/statistics' },
  { id: 'budgets', title: 'tab.budgets', href: '/budgets' },
  { id: 'profile', title: 'tab.profile', href: '/profile' },
];
const BAR_HEIGHT = 64;

/** Bottom padding that keeps scrolled content clear of the tab bar. */
export function useTabBarSpace() { return useSafeAreaInsets().bottom + BAR_HEIGHT + 40; }

export function TabBar({ active, period }: { active: Tab; period?: { month: number; year: number } }) {
  const insets = useSafeAreaInsets(); const { t } = useI18n();
  function open(tab: (typeof tabs)[number]) {
    if (tab.id === active) return;
    // Home stays at the bottom of the stack, so Back always returns to it.
    if (tab.id === 'home') router.dismissTo(tab.href);
    else if (active === 'home') router.push(tab.href);
    else router.replace(tab.href);
  }
  const link = (tab: (typeof tabs)[number]) => {
    const color = tab.id === active ? colors.primary : colors.muted;
    return <Pressable key={tab.id} accessibilityRole="tab" accessibilityState={{ selected: tab.id === active }} onPress={() => open(tab)} style={{ alignItems: 'center', width: 68, paddingVertical: 6, gap: 2 }}>
      <Icon name={tab.id} size={24} color={color} /><Text style={{ color, fontFamily: fonts.medium, fontSize: 12 }} numberOfLines={1}>{t(tab.title)}</Text>
    </Pressable>;
  };
  return <View style={{ position: 'absolute', bottom: 0, left: 0, right: 0, minHeight: BAR_HEIGHT + insets.bottom, paddingBottom: insets.bottom, backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.line, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around' }}>
    {tabs.slice(0, 2).map(link)}
    <Pressable accessibilityRole="button" accessibilityLabel={t('add.transaction')} onPress={() => router.push({ pathname: '/transaction', params: period })} style={({ pressed }) => ({ width: 56, height: 56, borderRadius: 28, marginTop: -32, alignItems: 'center', justifyContent: 'center', backgroundColor: pressed ? colors.brand : colors.primary, boxShadow: '0px 6px 12px rgba(6, 101, 96, 0.3)' })}>
      <Icon name="add" size={28} color="#FFFFFF" />
    </Pressable>
    {tabs.slice(2).map(link)}
  </View>;
}

/** Teal header with the ring decoration, rounded at the bottom. */
export function Canopy({ children, paddingBottom = 24 }: { children: ReactNode; paddingBottom?: number }) {
  const insets = useSafeAreaInsets();
  const ring = (size: number, top: number, left: number) => <View style={{ pointerEvents: 'none', position: 'absolute', width: size, height: size, top, left, borderRadius: size / 2, borderWidth: 1, borderColor: 'rgba(255,255,255,0.12)' }} />;
  return <View style={{ backgroundColor: colors.brand, paddingTop: insets.top + 20, paddingHorizontal: 20, paddingBottom, borderBottomLeftRadius: 20, borderBottomRightRadius: 20, overflow: 'hidden' }}>
    {ring(224, -64, -48)}{ring(160, -32, -16)}
    {children}
  </View>;
}

export function ScreenHeader({ title, subtitle, back = false }: { title: string; subtitle: string; back?: boolean }) {
  const { t } = useI18n();
  return <Canopy>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      {back ? <Pressable accessibilityRole="button" accessibilityLabel={t('go.back')} hitSlop={8} onPress={() => (router.canGoBack() ? router.back() : router.replace('/dashboard'))} style={{ width: 40, height: 40, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.primary }}><Icon name="back" size={24} color="#FFFFFF" /></Pressable> : null}
      <View style={{ flex: 1 }}>
        <Text accessibilityRole="header" style={[ui.title, { color: '#FFFFFF' }]}>{title}</Text>
        <Text style={[ui.body, { color: colors.brandSoft }]}>{subtitle}</Text>
      </View>
    </View>
  </Canopy>;
}

/** One choice in a list, with a check mark when selected. */
export function OptionRow({ title, code, selected, first, busy = false, disabled = false, onPress }: {
  title: string; code?: string; selected: boolean; first: boolean; busy?: boolean; disabled?: boolean; onPress: () => void;
}) {
  return <Pressable accessibilityRole="radio" accessibilityState={{ checked: selected }} disabled={disabled} onPress={onPress} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 52, opacity: pressed ? 0.6 : 1, borderTopWidth: first ? 0 : 1, borderTopColor: colors.track })}>
    {code ? <Text style={{ width: 44, color: colors.primary, fontFamily: fonts.semibold, fontSize: 14 }}>{code}</Text> : null}
    <Text style={[ui.body, { flex: 1, color: colors.ink, fontSize: 15 }]}>{title}</Text>
    {busy ? <ActivityIndicator size="small" color={colors.primary} /> : selected ? <Icon name="check" color={colors.primary} /> : null}
  </Pressable>;
}

/** A pushed screen with a back button and a short form. */
export function FormScreen({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  const insets = useSafeAreaInsets();
  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: insets.bottom + 24 }}>
      <ScreenHeader title={title} subtitle={subtitle} back />
      <View style={{ padding: 20, gap: 16 }}>{children}</View>
    </ScrollView>
  </KeyboardAvoidingView>;
}

/** Shared layout for the sign-in, sign-up and verification screens. */
export function AuthScreen({ icon = 'savings', title, subtitle, children, footer }: {
  icon?: IconName; title: string; subtitle: string; children: ReactNode; footer: ReactNode;
}) {
  const insets = useSafeAreaInsets(); const { language, t } = useI18n();
  const languageName = languages.find((item) => item.code === language)?.name ?? '';
  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, paddingBottom: insets.bottom + 24 }}>
      <Canopy paddingBottom={72}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 24 }}>
          <View style={{ width: 36, height: 36, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.primary }}><Icon name={icon} color="#FFFFFF" /></View>
          <Text style={{ color: '#FFFFFF', fontFamily: fonts.headline, fontSize: 22, flex: 1 }}>Fintrack</Text>
          <Pressable accessibilityRole="button" accessibilityLabel={t('language.change', { name: languageName })} onPress={() => router.push('/language')} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 40, paddingHorizontal: 12, borderRadius: 12, backgroundColor: colors.primary, opacity: pressed ? 0.8 : 1 })}>
            <Icon name="language" size={18} color="#FFFFFF" /><Text style={{ color: '#FFFFFF', fontFamily: fonts.semibold, fontSize: 13 }}>{languageName}</Text>
          </Pressable>
        </View>
        <Text accessibilityRole="header" style={[ui.title, { color: '#FFFFFF' }]}>{title}</Text>
        <Text style={[ui.body, { color: colors.brandSoft, marginTop: 4 }]}>{subtitle}</Text>
      </Canopy>
      <View style={[ui.card, { marginHorizontal: 20, marginTop: -44, borderRadius: 20, padding: 20, gap: 16 }]}>{children}</View>
      <View style={{ alignItems: 'center', marginTop: 24, paddingHorizontal: 20 }}>{footer}</View>
    </ScrollView>
  </KeyboardAvoidingView>;
}
