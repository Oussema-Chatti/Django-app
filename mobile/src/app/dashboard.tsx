import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { api, clearTokens, Dashboard, Transaction, UserProfile } from '../lib/api';
import { colors, money } from '../lib/ui';

const monthNames = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const formatPeriod = (month: number, year: number) => `${monthNames[month - 1]} ${year}`;

export default function DashboardScreen() {
  const today = new Date();
  const params = useLocalSearchParams<{ month?: string; year?: string }>();
  const initialMonth = Number(params.month) || today.getMonth() + 1; const initialYear = Number(params.year) || today.getFullYear();
  const [month, setMonth] = useState(initialMonth); const [year, setYear] = useState(initialYear);
  const [summary, setSummary] = useState<Dashboard | null>(null); const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true); setError('');
    try {
      const [dashboard, rows, user] = await Promise.all([api.dashboard(month, year), api.transactions(month, year), api.me()]);
      setSummary(dashboard); setTransactions(rows); setProfile(user);
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not load your finances.'); }
    finally { setBusy(false); }
  }, [month, year]);
  useEffect(() => {
    if (params.month && params.year) {
      const nextMonth = Number(params.month); const nextYear = Number(params.year);
      if (nextMonth >= 1 && nextMonth <= 12 && nextYear > 0) { setMonth(nextMonth); setYear(nextYear); }
    }
  }, [params.month, params.year]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));

  function shiftMonth(amount: number) {
    const next = new Date(year, month - 1 + amount, 1);
    setMonth(next.getMonth() + 1); setYear(next.getFullYear());
  }
  async function signOut() { await clearTokens(); router.replace('/login'); }

  const name = profile?.username || 'there';
  return <View style={{ flex: 1, backgroundColor: '#fff' }}>
    <ScrollView refreshControl={<RefreshControl refreshing={busy} onRefresh={load} tintColor={colors.green} />} contentContainerStyle={{ paddingBottom: 122 }}>
      <View style={{ backgroundColor: '#328f8b', paddingTop: 52, paddingBottom: 30, paddingHorizontal: 20, borderBottomLeftRadius: 38, borderBottomRightRadius: 38 }}>
        <View style={{ position: 'absolute', width: 180, height: 180, borderRadius: 90, borderWidth: 20, borderColor: 'rgba(255,255,255,0.045)', top: -72, right: 34 }} />
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 22 }}>
          <View><Text style={{ color: '#d5eeeb', fontSize: 14 }}>Good {new Date().getHours() < 12 ? 'morning' : new Date().getHours() < 18 ? 'afternoon' : 'evening'},</Text><Text style={{ color: '#fff', fontSize: 21, fontWeight: '800', marginTop: 3 }}>{name}</Text></View>
          <Pressable accessibilityLabel="Profile" onPress={() => router.push('/profile')} style={{ width: 44, height: 44, borderRadius: 14, backgroundColor: 'rgba(255,255,255,0.15)', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontSize: 21 }}>◉</Text></Pressable>
        </View>
        <View style={{ backgroundColor: '#287e7a', padding: 20, borderRadius: 23, marginBottom: -54, shadowColor: '#144c49', shadowOpacity: 0.22, shadowRadius: 18, shadowOffset: { width: 0, height: 12 }, elevation: 8 }}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={{ color: '#e4f4f2', fontWeight: '700' }}>Total balance  ⌃</Text><Text style={{ color: '#c9e9e6', fontSize: 21 }}>•••</Text></View>
          <Text style={{ color: '#fff', fontSize: 32, fontWeight: '800', marginTop: 5 }}>{summary ? `$ ${money(summary.totals.net_balance)}` : '$ 0.00'}</Text>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 22 }}>
            <View><Text style={{ color: '#c8e7e5', fontSize: 14 }}>↓  Income</Text><Text style={{ color: '#fff', fontSize: 18, fontWeight: '700', marginTop: 5 }}>$ {money(summary?.totals.income ?? 0)}</Text></View>
            <View style={{ alignItems: 'flex-end' }}><Text style={{ color: '#c8e7e5', fontSize: 14 }}>↑  Expenses</Text><Text style={{ color: '#fff', fontSize: 18, fontWeight: '700', marginTop: 5 }}>$ {money(summary?.totals.expenses ?? 0)}</Text></View>
          </View>
        </View>
      </View>

      <View style={{ paddingHorizontal: 22, paddingTop: 82, gap: 24 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <View><Text style={{ color: colors.ink, fontSize: 18, fontWeight: '800' }}>Transactions</Text><Text style={{ color: colors.muted, fontSize: 13, marginTop: 4 }}>{formatPeriod(month, year)}</Text></View>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Pressable onPress={() => shiftMonth(-1)}><Text style={{ color: colors.green, fontSize: 25 }}>‹</Text></Pressable><Pressable onPress={() => shiftMonth(1)}><Text style={{ color: colors.green, fontSize: 25 }}>›</Text></Pressable><Pressable onPress={() => router.push({ pathname: '/transaction', params: { month, year } })}><Text style={{ color: colors.muted, fontSize: 13, fontWeight: '700' }}>See all</Text></Pressable></View>
        </View>
        {error ? <Text style={{ color: colors.red, backgroundColor: '#fff0f0', padding: 12, borderRadius: 12 }}>{error}</Text> : null}
        {busy && !summary ? <ActivityIndicator color={colors.green} /> : transactions.length ? transactions.slice(0, 8).map((item) => <View key={item.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={{ width: 48, height: 48, borderRadius: 12, backgroundColor: '#eef5f4', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: colors.green, fontSize: 18, fontWeight: '800' }}>{item.category_name.slice(0, 1).toUpperCase()}</Text></View>
          <View style={{ flex: 1 }}><Text numberOfLines={1} style={{ color: colors.ink, fontWeight: '700', fontSize: 15 }}>{item.description || item.category_name}</Text><Text style={{ color: colors.muted, fontSize: 12, marginTop: 4 }}>{item.category_name} · {item.date}</Text></View>
          <Text style={{ color: item.category_type === 'INCOME' ? '#0aaf69' : colors.red, fontSize: 15, fontWeight: '800' }}>{item.category_type === 'INCOME' ? '+' : '−'} $ {money(item.amount)}</Text>
        </View>) : <View style={{ backgroundColor: '#f7f9f9', borderRadius: 16, padding: 22, alignItems: 'center' }}><Text style={{ color: colors.muted }}>No transactions in this month yet.</Text></View>}

        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 2 }}><Text style={{ color: colors.ink, fontSize: 18, fontWeight: '800' }}>Budget progress</Text><Pressable onPress={() => router.push('/budgets')}><Text style={{ color: colors.green, fontWeight: '700' }}>See all</Text></Pressable></View>
        {summary?.budgets.length ? summary.budgets.slice(0, 3).map((budget) => {
          const percent = Math.min(100, Math.max(0, budget.percentage)); const barColor = budget.percentage >= 100 ? colors.red : budget.percentage >= 75 ? '#e7a82b' : colors.green;
          return <View key={budget.category} style={{ gap: 8 }}><View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={{ color: colors.ink, fontWeight: '700' }}>{budget.category}</Text><Text style={{ color: colors.muted }}>$ {money(budget.spent)} / {money(budget.limit)}</Text></View><View style={{ height: 8, backgroundColor: '#edf1f1', borderRadius: 9 }}><View style={{ width: `${percent}%`, height: 8, backgroundColor: barColor, borderRadius: 9 }} /></View></View>;
        }) : <Text style={{ color: colors.muted }}>No budgets set for {formatPeriod(month, year)}.</Text>}
      </View>
    </ScrollView>

    <View style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: 82, backgroundColor: '#fff', borderTopWidth: 1, borderTopColor: '#f0f1f1', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', paddingBottom: 7 }}>
      <Pressable onPress={() => router.replace('/dashboard')} style={{ alignItems: 'center', width: 56 }}><Text style={{ fontSize: 25, color: colors.green }}>⌂</Text><Text style={{ fontSize: 10, color: colors.green, fontWeight: '700' }}>Home</Text></Pressable>
      <Pressable onPress={() => router.push('/statistics')} style={{ alignItems: 'center', width: 56 }}><Text style={{ fontSize: 22, color: '#a9aeae' }}>▥</Text><Text style={{ fontSize: 10, color: '#999' }}>Stats</Text></Pressable>
      <Pressable onPress={() => router.push({ pathname: '/transaction', params: { month, year } })} style={{ width: 62, height: 62, borderRadius: 31, backgroundColor: colors.green, alignItems: 'center', justifyContent: 'center', marginTop: -38, shadowColor: colors.green, shadowOpacity: 0.25, shadowRadius: 12, elevation: 6 }}><Text style={{ fontSize: 34, color: '#fff', lineHeight: 39 }}>＋</Text></Pressable>
      <Pressable onPress={() => router.push('/budgets')} style={{ alignItems: 'center', width: 56 }}><Text style={{ fontSize: 22, color: '#a9aeae' }}>▣</Text><Text style={{ fontSize: 10, color: '#999' }}>Budgets</Text></Pressable>
      <Pressable onPress={() => router.push('/profile')} style={{ alignItems: 'center', width: 56 }}><Text style={{ fontSize: 23, color: '#a9aeae' }}>♙</Text><Text style={{ fontSize: 10, color: '#999' }}>Profile</Text></Pressable>
    </View>
  </View>;
}
