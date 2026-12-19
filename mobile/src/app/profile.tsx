import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { api, clearTokens, UserProfile } from '../lib/api';
import { colors, ui } from '../lib/ui';

export default function ProfileScreen() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  useFocusEffect(useCallback(() => { api.me().then(setProfile).catch(() => {}); }, []));
  async function signOut() { await clearTokens(); router.replace('/login'); }
  return <View style={{ flex: 1, backgroundColor: '#fff' }}>
    <View style={{ backgroundColor: colors.green, paddingTop: 58, paddingBottom: 62, alignItems: 'center', borderBottomLeftRadius: 40, borderBottomRightRadius: 40 }}><Text style={{ color: '#fff', fontSize: 19, fontWeight: '800' }}>Profile</Text><View style={{ width: 92, height: 92, borderRadius: 46, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center', marginTop: 28 }}><Text style={{ color: colors.green, fontSize: 35, fontWeight: '800' }}>{profile?.username.slice(0, 1).toUpperCase() ?? 'F'}</Text></View><Text style={{ color: '#fff', fontSize: 20, fontWeight: '800', marginTop: 12 }}>{profile?.username ?? 'Fintrack user'}</Text><Text style={{ color: '#d9eeec', marginTop: 4 }}>{profile?.email ?? ''}</Text></View>
    <View style={{ padding: 22, gap: 14, marginTop: 15 }}><View style={[ui.card, { flexDirection: 'row', alignItems: 'center', gap: 14 }]}><Text style={{ fontSize: 22, color: colors.green }}>◉</Text><View><Text style={{ color: colors.ink, fontWeight: '800' }}>Account information</Text><Text style={{ color: colors.muted, marginTop: 4 }}>Signed in as {profile?.username ?? 'Fintrack user'}</Text></View></View><View style={[ui.card, { flexDirection: 'row', alignItems: 'center', gap: 14 }]}><Text style={{ fontSize: 22, color: colors.green }}>⌑</Text><View><Text style={{ color: colors.ink, fontWeight: '800' }}>Privacy</Text><Text style={{ color: colors.muted, marginTop: 4 }}>Your account data is private to you.</Text></View></View><Pressable onPress={signOut} style={[ui.secondaryButton, { marginTop: 8 }]}><Text style={[ui.secondaryText, { color: colors.red }]}>Log out</Text></Pressable></View>
    <View style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: 72, backgroundColor: '#fff', borderTopWidth: 1, borderTopColor: '#f0f1f1', flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center' }}><Pressable onPress={() => router.replace('/dashboard')}><Text style={{ color: colors.muted }}>⌂  Home</Text></Pressable><Pressable onPress={() => router.push('/statistics')}><Text style={{ color: colors.muted }}>▥  Stats</Text></Pressable><Pressable onPress={() => router.push('/budgets')}><Text style={{ color: colors.muted }}>▣  Budgets</Text></Pressable><Text style={{ color: colors.green, fontWeight: '800' }}>♙  Profile</Text></View>
  </View>;
}
