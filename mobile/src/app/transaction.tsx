import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, View } from 'react-native';
import { Button, Chip, Field, Notice } from '../components/controls';
import { Icon } from '../components/Icon';
import { ScreenHeader } from '../components/layout';
import { Text } from '../components/Text';
import { api, Category } from '../lib/api';
import { parseAmount, useCurrency } from '../lib/currency';
import { translate, useI18n } from '../lib/i18n';
import { colors, fonts, ui } from '../lib/ui';

export default function TransactionScreen() {
  const params = useLocalSearchParams<{ month?: string; year?: string; scan?: string; sure?: string; amount?: string; date?: string; note?: string; category?: string }>();
  const [kind, setKind] = useState<'EXPENSE' | 'INCOME'>('EXPENSE');
  const [categories, setCategories] = useState<Category[]>([]); const [category, setCategory] = useState<number | null>(null);
  const [amount, setAmount] = useState(''); const [date, setDate] = useState(localDate()); const [description, setDescription] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false); const [newName, setNewName] = useState(''); const [categoryError, setCategoryError] = useState(''); const [savingCategory, setSavingCategory] = useState(false);
  const { currency } = useCurrency(); const { t, category: categoryName, currencyName } = useI18n();
  const chosen = categories.find((item) => item.id === category);
  const options = useMemo(() => categories.filter((item) => item.type === kind), [categories, kind]);
  useEffect(() => { Promise.all([api.categories(), api.me()]).then(([items]) => setCategories(items)).catch((e) => setError(e instanceof Error ? e.message : translate('add.categories.error'))).finally(() => setLoading(false)); }, []);
  // A scanned receipt comes back to this screen as parameters.
  useEffect(() => {
    if (!params.scan) return;
    setKind('EXPENSE'); setAdding(false); setCategoryError(''); setError('');
    setAmount(params.amount ?? ''); setDescription(params.note ?? ''); setCategory(Number(params.category) || null);
    setDate(params.date || localDate());
    // eslint-disable-next-line react-hooks/exhaustive-deps -- "scan" is new for every receipt
  }, [params.scan]);

  function changeKind(value: Category['type']) {
    if (value === kind) return;
    setKind(value); setCategory(null); setAdding(false); setNewName(''); setCategoryError('');
  }

  async function addCategory() {
    setSavingCategory(true); setCategoryError('');
    try {
      const created = await api.createCategory({ name: newName.trim(), type: kind });
      setCategories((items) => [...items, created]); setCategory(created.id); setAdding(false); setNewName('');
    } catch (e) { setCategoryError(e instanceof Error ? e.message : t('add.category.error')); }
    finally { setSavingCategory(false); }
  }
  async function removeCategory(id: number) {
    setSavingCategory(true); setCategoryError('');
    try { await api.deleteCategory(id); setCategories((items) => items.filter((item) => item.id !== id)); setCategory(null); }
    catch (e) { setCategoryError(e instanceof Error ? e.message : t('add.delete.error')); }
    finally { setSavingCategory(false); }
  }

  async function save() {
    if (!category) { setError(t('add.choose.category')); return; }
    setBusy(true); setError('');
    try {
      await api.createTransaction({ category, amount: parseAmount(amount), date, description: description.trim() });
      router.dismissTo({ pathname: '/dashboard', params: { month: params.month, year: params.year } });
    } catch (e) { setError(e instanceof Error ? e.message : t('add.save.error')); }
    finally { setBusy(false); }
  }

  const income = kind === 'INCOME';
  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: 40 }}>
      <ScreenHeader title={t(income ? 'add.income' : 'add.expense')} subtitle={t('add.subtitle')} back />
      <View style={{ padding: 20, gap: 20 }}>
        <View style={{ flexDirection: 'row', padding: 4, borderRadius: 999, backgroundColor: colors.tint }}>
          {(['EXPENSE', 'INCOME'] as const).map((value) => {
            const selected = kind === value;
            return <Pressable key={value} accessibilityRole="tab" accessibilityState={{ selected }} onPress={() => changeKind(value)} style={{ flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 999, backgroundColor: selected ? colors.surface : 'transparent', boxShadow: selected ? '0px 1px 2px rgba(0, 0, 0, 0.12)' : undefined }}><Text style={{ color: selected ? colors.ink : colors.muted, fontFamily: fonts.semibold, fontSize: 14 }}>{t(value === 'EXPENSE' ? 'expense' : 'income')}</Text></Pressable>;
          })}
        </View>
        {income ? null : <Pressable accessibilityRole="button" onPress={() => router.push({ pathname: '/scan', params: { month: params.month, year: params.year } })} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14, borderRadius: 16, backgroundColor: colors.secondary, opacity: pressed ? 0.7 : 1 })}>
          <Icon name="scan" size={24} color={colors.secondaryInk} />
          <View style={{ flex: 1 }}><Text style={[ui.strong, { color: colors.secondaryInk }]}>{t('scan.button')}</Text><Text style={[ui.small, { color: colors.secondaryInk }]}>{t('scan.button.note')}</Text></View>
          <Icon name="next" color={colors.secondaryInk} />
        </Pressable>}
        {params.scan && !income ? <Notice tone={params.sure === 'yes' ? 'success' : 'warning'}>{t(params.sure === 'yes' ? 'scan.done' : 'scan.guess')}</Notice> : null}
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}>
          <View style={{ flex: 1 }}><Field label={t('amount')} keyboardType="decimal-pad" value={amount} onChangeText={setAmount} placeholder={(0).toFixed(currency.decimals)} style={{ fontFamily: fonts.semibold, fontSize: 22, borderColor: colors.primary }} /></View>
          <Pressable accessibilityRole="button" accessibilityLabel={t('add.currency', { name: currencyName(currency) })} onPress={() => router.push('/currency')} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 52, paddingHorizontal: 14, borderRadius: 12, backgroundColor: colors.secondary, opacity: pressed ? 0.7 : 1 })}>
            <Text style={{ color: colors.secondaryInk, fontFamily: fonts.semibold, fontSize: 16 }}>{currency.code}</Text><Icon name="next" size={18} color={colors.secondaryInk} />
          </Pressable>
        </View>
        <View style={{ gap: 8 }}><Text style={ui.label}>{t('category')}</Text>
          {loading ? <ActivityIndicator color={colors.primary} /> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {options.map((item) => <Chip key={item.id} title={item.custom ? item.name : categoryName(item.name)} selected={category === item.id} onPress={() => { setCategory(item.id); setCategoryError(''); }} />)}
            {adding ? null : <Pressable accessibilityRole="button" onPress={() => { setAdding(true); setCategoryError(''); }} style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 4, borderRadius: 999, borderWidth: 1, borderStyle: 'dashed', borderColor: colors.primary, paddingHorizontal: 14, paddingVertical: 10, opacity: pressed ? 0.6 : 1 })}><Icon name="add" size={16} color={colors.primary} /><Text style={{ color: colors.primary, fontFamily: fonts.semibold, fontSize: 14 }}>{t('add.new.category')}</Text></Pressable>}
          </View>}
          {adding ? <View style={[ui.panel, { gap: 12 }]}>
            <Field label={t(income ? 'add.new.income' : 'add.new.expense')} autoFocus maxLength={40} value={newName} onChangeText={setNewName} onSubmitEditing={() => { if (newName.trim() && !savingCategory) void addCategory(); }} returnKeyType="done" placeholder={t(income ? 'add.example.income' : 'add.example.expense')} />
            <View style={{ flexDirection: 'row', gap: 8 }}>
              <View style={{ flex: 1 }}><Button title={t('cancel')} variant="text" onPress={() => { setAdding(false); setNewName(''); setCategoryError(''); }} /></View>
              <View style={{ flex: 1 }}><Button title={t(savingCategory ? 'add.adding' : 'add.add')} onPress={addCategory} disabled={savingCategory || !newName.trim()} /></View>
            </View>
          </View> : null}
          {chosen?.custom && !adding ? <Pressable accessibilityRole="button" hitSlop={8} disabled={savingCategory} onPress={() => removeCategory(chosen.id)} style={{ alignSelf: 'flex-start', paddingVertical: 4 }}><Text style={{ color: colors.danger, fontFamily: fonts.semibold, fontSize: 13 }}>{t('add.delete', { name: chosen.name })}</Text></Pressable> : null}
          {categoryError ? <Notice>{categoryError}</Notice> : null}
        </View>
        <Field label={t('date')} value={date} onChangeText={setDate} placeholder="YYYY-MM-DD" />
        <Field label={t('note')} value={description} onChangeText={setDescription} placeholder={t('note.hint')} />
        {error ? <Notice>{error}</Notice> : null}
        <Button title={t(busy ? 'saving' : income ? 'add.save.income' : 'add.save.expense')} onPress={save} disabled={busy || loading} />
      </View>
    </ScrollView>
  </KeyboardAvoidingView>;
}

function localDate() { const current = new Date(); return `${current.getFullYear()}-${String(current.getMonth() + 1).padStart(2, '0')}-${String(current.getDate()).padStart(2, '0')}`; }
