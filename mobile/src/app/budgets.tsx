import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { api, Category, Dashboard } from '../lib/api';
import { colors, money, ui } from '../lib/ui';

export default function BudgetsScreen() {
  const now = new Date(); const month = now.getMonth() + 1; const year = now.getFullYear();
  const [summary, setSummary] = useState<Dashboard | null>(null); const [categories, setCategories] = useState<Category[]>([]);
  const [category, setCategory] = useState<number | null>(null); const [limit, setLimit] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { const [dashboard, allCategories] = await Promise.all([api.dashboard(month, year), api.categories()]); setSummary(dashboard); setCategories(allCategories.filter((item) => item.type === 'EXPENSE')); } catch (e) { setError(e instanceof Error ? e.message : 'Could not load budgets.'); } }, [month, year]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  async function addBudget() {
    if (!category) { setError('Choose an expense category.'); return; }
    setBusy(true); setError('');
    try { await api.createBudget({ category, monthly_limit: limit.trim(), month: `${year}-${String(month).padStart(2, '0')}-01` }); setLimit(''); setCategory(null); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not add the budget.'); }
    finally { setBusy(false); }
  }
  return <View style={{ flex: 1, backgroundColor: colors.canvas }}>
    <ScrollView contentContainerStyle={{ padding: 22, paddingTop: 54, paddingBottom: 110, gap: 18 }}>
      <Pressable onPress={() => router.back()}><Text style={{ color: colors.green, fontSize: 16, fontWeight: '700' }}>‹  Dashboard</Text></Pressable>
      <View style={{ gap: 7 }}><Text style={ui.eyebrow}>PLAN AHEAD</Text><Text style={ui.title}>Budgets</Text><Text style={ui.subtitle}>Keep an eye on your spending limits.</Text></View>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={{ color: colors.ink, fontSize: 18, fontWeight: '800' }}>This month</Text><Text style={{ color: colors.muted }}>{new Date(year, month - 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</Text></View>
      {summary?.budgets.length ? summary.budgets.map((item) => {
        const pct = Math.min(100, Math.max(0, item.percentage)); const color = item.percentage >= 100 ? colors.red : item.percentage >= 75 ? '#e4a52c' : colors.green;
        return <View key={item.category} style={[ui.card, { gap: 12 }]}><View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={{ color: colors.ink, fontWeight: '800', fontSize: 16 }}>{item.category}</Text><Text style={{ color, fontWeight: '800' }}>{item.percentage}%</Text></View><View style={{ height: 9, borderRadius: 8, backgroundColor: '#edf1f1' }}><View style={{ height: 9, borderRadius: 8, width: `${pct}%`, backgroundColor: color }} /></View><Text style={{ color: colors.muted }}>$ {money(item.spent)} spent of $ {money(item.limit)}</Text></View>;
      }) : <View style={[ui.card, { alignItems: 'center', paddingVertical: 26 }]}><Text style={{ color: colors.muted }}>No budgets for this month yet.</Text></View>}
      <View style={[ui.card, { gap: 15 }]}><Text style={{ color: colors.ink, fontSize: 18, fontWeight: '800' }}>Create a budget</Text><Text style={ui.subtitle}>Choose a category and monthly spending limit.</Text>
        <Text style={ui.label}>Expense category</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{categories.map((item) => <Pressable key={item.id} onPress={() => setCategory(item.id)} style={{ borderRadius: 12, paddingHorizontal: 12, paddingVertical: 10, backgroundColor: category === item.id ? '#eaf5f4' : '#f5f7f7', borderWidth: 1, borderColor: category === item.id ? colors.green : colors.border }}><Text style={{ color: category === item.id ? colors.greenDark : colors.ink, fontWeight: '700' }}>{item.name}</Text></Pressable>)}</View>
        <Text style={ui.label}>Monthly limit</Text><TextInput value={limit} onChangeText={setLimit} keyboardType="decimal-pad" placeholder="$ 0.00" placeholderTextColor={colors.muted} style={ui.input} />
        {error ? <Text style={ui.error}>{error}</Text> : null}<Pressable onPress={addBudget} disabled={busy} style={ui.button}><Text style={ui.buttonText}>{busy ? 'Saving…' : 'Create budget'}</Text></Pressable>
      </View>
    </ScrollView>
    <View style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: 72, backgroundColor: '#fff', borderTopWidth: 1, borderTopColor: '#f0f1f1', flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center' }}><Pressable onPress={() => router.replace('/dashboard')}><Text style={{ color: colors.muted, fontSize: 14 }}>⌂  Home</Text></Pressable><Text style={{ color: colors.green, fontWeight: '800' }}>▣  Budgets</Text><Pressable onPress={() => router.push('/profile')}><Text style={{ color: colors.muted, fontSize: 14 }}>♙  Profile</Text></Pressable></View>
    {!summary && !error ? <ActivityIndicator style={{ position: 'absolute', top: '50%', alignSelf: 'center' }} color={colors.green} /> : null}
  </View>;
}
