import { Href, router, useFocusEffect } from 'expo-router';
import { ReactNode, useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, View } from 'react-native';
import { Avatar } from '../components/Avatar';
import { Button, Notice } from '../components/controls';
import { Icon, IconName } from '../components/Icon';
import { Canopy, TabBar, useTabBarSpace } from '../components/layout';
import { Text } from '../components/Text';
import { api, UserProfile } from '../lib/api';
import { useCurrency } from '../lib/currency';
import { languages, translate, useI18n } from '../lib/i18n';
import { choosePhoto, photoToBase64 } from '../lib/photo';
import { endSession } from '../lib/session';
import { colors, ui } from '../lib/ui';

export default function ProfileScreen() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [error, setError] = useState(''); const [saving, setSaving] = useState(false);
  const bottomSpace = useTabBarSpace(); const { currency } = useCurrency(); const { t, language, month, currencyName } = useI18n();

  const load = useCallback(async () => {
    try { setProfile(await api.me()); setError(''); }
    catch (e) { setError(message(e, translate('profile.load.error'))); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  async function changePhoto() {
    setError('');
    try {
      const photo = await choosePhoto({ crop: true });
      if (!photo) return;
      setSaving(true);
      setProfile(await api.setAvatar(await photoToBase64(photo)));
    } catch (e) { setError(message(e, t('profile.photo.error'))); }
    finally { setSaving(false); }
  }
  async function removePhoto() {
    setError(''); setSaving(true);
    try { setProfile(await api.removeAvatar()); }
    catch (e) { setError(message(e, t('profile.photo.remove.error'))); }
    finally { setSaving(false); }
  }

  const fullName = profile ? `${profile.first_name} ${profile.last_name}`.trim() : '';
  const joined = profile ? new Date(profile.date_joined) : null;

  return <View style={ui.page}>
    <ScrollView contentContainerStyle={{ paddingBottom: bottomSpace }}>
      <Canopy paddingBottom={28}>
        <View style={{ alignItems: 'center' }}>
          <Pressable accessibilityRole="button" accessibilityLabel={t(profile?.avatar ? 'profile.photo.change' : 'profile.photo.add')} disabled={!profile || saving} onPress={changePhoto} style={({ pressed }) => ({ marginTop: 8, opacity: pressed ? 0.85 : 1 })}>
            <View style={{ borderRadius: 999, borderWidth: 3, borderColor: 'rgba(255,255,255,0.35)' }}><Avatar profile={profile} size={104} /></View>
            <View style={{ position: 'absolute', end: 0, bottom: 0, width: 36, height: 36, borderRadius: 18, borderWidth: 2, borderColor: colors.brand, backgroundColor: colors.surface, alignItems: 'center', justifyContent: 'center' }}>
              {saving ? <ActivityIndicator size="small" color={colors.primary} /> : <Icon name="camera" size={18} color={colors.primary} />}
            </View>
          </Pressable>
          <Text accessibilityRole="header" numberOfLines={1} style={[ui.title, { color: '#FFFFFF', fontSize: 24, lineHeight: 30, marginTop: 12 }]}>{fullName || profile?.username || ' '}</Text>
          <Text style={[ui.body, { color: colors.brandSoft }]}>{profile ? (fullName ? `@${profile.username}` : profile.email) : ' '}</Text>
        </View>
      </Canopy>
      <View style={{ padding: 20, gap: 24 }}>
        {error ? <View style={{ gap: 8 }}><Notice>{error}</Notice>{profile ? null : <Button title={t('try.again')} variant="tonal" onPress={load} />}</View> : null}
        {profile ? <Section title={t('profile.about')}>
          <Row icon="email" title={t('email')} detail={profile.email} />
          <Row icon="profile" title={t('username')} detail={profile.username} />
          {joined ? <Row icon="calendar" title={t('profile.since')} detail={`${month(joined.getMonth() + 1)} ${joined.getFullYear()}`} last /> : null}
        </Section> : null}
        {profile ? <Section title={t('profile.settings')}>
          <Row icon="language" title={t('language.title')} detail={languages.find((item) => item.code === language)?.name ?? ''} href="/language" />
          <Row icon="currency" title={t('currency.title')} detail={`${currencyName(currency)} (${currency.code})`} href="/currency" />
          <Row icon="edit" title={t('profile.edit')} detail={t('profile.edit.note')} href="/edit-profile" />
          <Row icon="lock" title={t('profile.password')} detail={t('profile.password.note')} href="/change-password" last={!profile.avatar} />
          {profile.avatar ? <Row icon="camera" title={t('profile.photo.remove')} detail={t('profile.photo.remove.note')} onPress={saving ? undefined : removePhoto} last /> : null}
        </Section> : null}
        <Button title={t('profile.logout')} variant="tonal" onPress={endSession} />
        {profile ? <Button title={t('profile.delete')} variant="dangerText" onPress={() => router.push('/delete-account')} /> : null}
      </View>
    </ScrollView>
    <TabBar active="profile" />
  </View>;
}

function message(error: unknown, fallback: string) { return error instanceof Error ? error.message : fallback; }

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <View style={{ gap: 8 }}>
    <Text accessibilityRole="header" style={ui.heading}>{title}</Text>
    <View style={[ui.card, { paddingVertical: 4 }]}>{children}</View>
  </View>;
}

function Row({ icon, title, detail, href, onPress, last = false }: {
  icon: IconName; title: string; detail: string; href?: Href; onPress?: () => void; last?: boolean;
}) {
  const press = href ? () => router.push(href) : onPress;
  return <Pressable accessibilityRole={press ? 'button' : undefined} disabled={!press} onPress={press} style={({ pressed }) => ({
    flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12, opacity: pressed ? 0.6 : 1,
    borderBottomWidth: last ? 0 : 1, borderBottomColor: colors.track,
  })}>
    <View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: colors.tint, alignItems: 'center', justifyContent: 'center' }}><Icon name={icon} color={colors.primary} /></View>
    <View style={{ flex: 1 }}><Text style={ui.strong}>{title}</Text><Text numberOfLines={1} style={ui.body}>{detail}</Text></View>
    {href ? <Icon name="next" color={colors.muted} /> : null}
  </Pressable>;
}
