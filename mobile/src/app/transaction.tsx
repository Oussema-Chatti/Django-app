import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { api, Category } from '../lib/api';
import { colors, ui } from '../lib/ui';

export default function TransactionScreen() {
  const params = useLocalSearchParams<{ month?: string; year?: string }>();
  const [kind, setKind] = useState<'EXPENSE' | 'INCOME'>('EXPENSE');
  const [categories, setCategories] = useState<Category[]>([]); const [category, setCategory] = useState<number | null>(null);
  const [amount, setAmount] = useState(''); const [date, setDate] = useState(localDate()); const [description, setDescription] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [loading, setLoading] = useState(true);
  const options = useMemo(() => categories.filter((item) => item.type === kind), [categories, kind]);
  useEffect(() => { api.categories().then(setCategories).catch((e) => setError(e instanceof Error ? e.message : 'Could not load categories.')).finally(() => setLoading(false)); }, []);
  useEffect(() => { setCategory(null); }, [kind]);

  async function save() {
    if (!category) { setError('Choose a category first.'); return; }
    setBusy(true); setError('');
    try {
      await api.createTransaction({ category, amount: amount.trim(), date, description: description.trim() });
      router.replace({ pathname: '/dashboard', params: { month: params.month, year: params.year } });
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save this transaction.'); }
    finally { setBusy(false); }
  }

  return <KeyboardAvoidingView style={{ flex: 1, backgroundColor: '#fff' }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ flexGrow: 1, paddingBottom: 30 }}>
      <View style={{ backgroundColor: '#328f8b', paddingTop: 54, paddingHorizontal: 22, paddingBottom: 64, borderBottomLeftRadius: 38, borderBottomRightRadius: 38 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}><Pressable onPress={() => router.back()}><Text style={{ color: '#fff', fontSize: 30 }}>‹</Text></Pressable><Text style={{ color: '#fff', fontSize: 18, fontWeight: '800' }}>Add {kind === 'INCOME' ? 'Income' : 'Expense'}</Text><Text style={{ color: '#fff', fontSize: 18 }}>•••</Text></View>
      </View>
      <View style={{ backgroundColor: '#fff', marginHorizontal: 20, marginTop: -33, borderRadius: 22, padding: 20, gap: 20, borderWidth: 1, borderColor: '#f0f1f1' }}>
        <View><Text style={fieldLabel}>TYPE</Text><View style={{ flexDirection: 'row', gap: 10 }}>
          {(['EXPENSE', 'INCOME'] as const).map((value) => <Pressable key={value} onPress={() => setKind(value)} style={{ flex: 1, paddingVertical: 12, borderRadius: 12, backgroundColor: kind === value ? colors.green : '#f2f5f5', alignItems: 'center' }}><Text style={{ color: kind === value ? '#fff' : colors.muted, fontWeight: '800' }}>{value === 'EXPENSE' ? 'Expense' : 'Income'}</Text></Pressable>)}
        </View></View>
        <View><Text style={fieldLabel}>CATEGORY</Text>{loading ? <ActivityIndicator color={colors.green} /> : options.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{options.map((item) => <Pressable key={item.id} onPress={() => setCategory(item.id)} style={{ borderRadius: 12, borderWidth: 1, borderColor: category === item.id ? colors.green : colors.border, backgroundColor: category === item.id ? '#eaf5f4' : '#fff', paddingVertical: 10, paddingHorizontal: 13 }}><Text style={{ color: category === item.id ? colors.greenDark : colors.ink, fontWeight: '700' }}>{item.name}</Text></Pressable>)}</View> : <Text style={{ color: colors.muted }}>No {kind.toLowerCase()} categories yet. Add one from the web app.</Text>}</View>
        <View><Text style={fieldLabel}>AMOUNT</Text><TextInput keyboardType="decimal-pad" value={amount} onChangeText={setAmount} placeholder="$ 0.00" placeholderTextColor={colors.muted} style={[ui.input, { borderColor: colors.green, color: colors.green, fontWeight: '700' }]} /></View>
        <View><Text style={fieldLabel}>DATE</Text><TextInput value={date} onChangeText={setDate} placeholder="YYYY-MM-DD" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <View><Text style={fieldLabel}>NOTE</Text><TextInput value={description} onChangeText={setDescription} placeholder="Add a note (optional)" placeholderTextColor={colors.muted} style={ui.input} /></View>
        {error ? <Text style={ui.error}>{error}</Text> : null}
        <Pressable onPress={save} disabled={busy || loading} style={[ui.button, { backgroundColor: kind === 'INCOME' ? '#13aa70' : colors.green }, busy && { opacity: 0.6 }]}><Text style={ui.buttonText}>{busy ? 'Saving…' : `Save ${kind === 'INCOME' ? 'income' : 'expense'}`}</Text></Pressable>
      </View>
    </ScrollView>
  </KeyboardAvoidingView>;
}

function fieldLabelStyle() { return { color: '#777f80', fontSize: 12, letterSpacing: 0.8, marginBottom: 9, fontWeight: '700' as const }; }
const fieldLabel = fieldLabelStyle();
function localDate() { const current = new Date(); return `${current.getFullYear()}-${String(current.getMonth() + 1).padStart(2, '0')}-${String(current.getDate()).padStart(2, '0')}`; }
