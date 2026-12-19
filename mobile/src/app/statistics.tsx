import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native';
import { api, Dashboard } from '../lib/api';
import { colors, money, ui } from '../lib/ui';

export default function StatisticsScreen() {
  const [summary, setSummary] = useState<Dashboard | null>(null); const [error, setError] = useState('');
  const load = useCallback(async () => { const today = new Date(); try { setSummary(await api.dashboard(today.getMonth() + 1, today.getFullYear())); } catch (e) { setError(e instanceof Error ? e.message : 'Could not load statistics.'); } }, []);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  const max = Math.max(1, ...(summary?.spending_by_category.map((row) => Number(row.total)) ?? []));
  return <View style={{ flex: 1, backgroundColor: '#fff' }}><ScrollView contentContainerStyle={{ padding: 22, paddingTop: 54, paddingBottom: 100, gap: 20 }}>
    <Pressable onPress={() => router.back()}><Text style={{ color: colors.green, fontSize: 16, fontWeight: '700' }}>‹  Dashboard</Text></Pressable><Text style={ui.title}>Statistics</Text><Text style={ui.subtitle}>Your spending breakdown for this month.</Text>
    <View style={[ui.card, { gap: 16 }]}><Text style={{ color: colors.ink, fontWeight: '800', fontSize: 18 }}>Spending by category</Text>{summary?.spending_by_category.length ? summary.spending_by_category.map((item) => <View key={item.category} style={{ gap: 7 }}><View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={{ color: colors.ink, fontWeight: '700' }}>{item.category}</Text><Text style={{ color: colors.red, fontWeight: '700' }}>$ {money(item.total)}</Text></View><View style={{ height: 9, backgroundColor: '#edf1f1', borderRadius: 9 }}><View style={{ width: `${Number(item.total) / max * 100}%`, height: 9, backgroundColor: colors.green, borderRadius: 9 }} /></View></View>) : <Text style={ui.subtitle}>No expense data for this month yet.</Text>}</View>
    <View style={[ui.card, { gap: 10 }]}><Text style={{ color: colors.ink, fontWeight: '800', fontSize: 18 }}>Monthly overview</Text><Text style={ui.subtitle}>Income  ·  $ {money(summary?.totals.income ?? 0)}</Text><Text style={ui.subtitle}>Expenses  ·  $ {money(summary?.totals.expenses ?? 0)}</Text><Text style={{ color: colors.green, fontWeight: '800', fontSize: 17 }}>Balance  ·  $ {money(summary?.totals.net_balance ?? 0)}</Text></View>
    {error ? <Text style={ui.error}>{error}</Text> : null}{!summary && !error ? <ActivityIndicator color={colors.green} /> : null}
  </ScrollView><View style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: 72, backgroundColor: '#fff', borderTopWidth: 1, borderTopColor: '#f0f1f1', flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center' }}><Pressable onPress={() => router.replace('/dashboard')}><Text style={{ color: colors.muted }}>⌂  Home</Text></Pressable><Text style={{ color: colors.green, fontWeight: '800' }}>▥  Stats</Text><Pressable onPress={() => router.push('/budgets')}><Text style={{ color: colors.muted }}>▣  Budgets</Text></Pressable><Pressable onPress={() => router.push('/profile')}><Text style={{ color: colors.muted }}>♙  Profile</Text></Pressable></View></View>;
}
