import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, ScrollView, View } from 'react-native';
import { ConfirmDelete, DeleteButton } from '../components/ConfirmDelete';
import { budgetTone, Button, Chip, Field, Meter, Notice, Pill } from '../components/controls';
import { CategoryTile, Icon } from '../components/Icon';
import { ScreenHeader, TabBar, useTabBarSpace } from '../components/layout';
import { Text } from '../components/Text';
import { api, Category, Dashboard, Sheet } from '../lib/api';
import { parseAmount, useCurrency } from '../lib/currency';
import { translate, useI18n } from '../lib/i18n';
import { colors, ui } from '../lib/ui';

export default function BudgetsScreen() {
  const now = new Date(); const month = now.getMonth() + 1; const year = now.getFullYear();
  const [summary, setSummary] = useState<Dashboard | null>(null); const [categories, setCategories] = useState<Category[]>([]); const [sheet, setSheet] = useState<Sheet | null>(null);
  const [category, setCategory] = useState<number | null>(null); const [limit, setLimit] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState<Dashboard['budgets'][number] | null>(null);
  const bottomSpace = useTabBarSpace(); const { currency, money } = useCurrency(); const { t, month: monthName, category: categoryName } = useI18n();
  const load = useCallback(async () => {
    try {
      const [dashboard, allCategories, plan] = await Promise.all([api.dashboard(month, year), api.categories(), api.sheet()]);
      setSummary(dashboard); setSheet(plan); setCategories(allCategories.filter((item) => item.type === 'EXPENSE'));
    } catch (e) { setError(e instanceof Error ? e.message : translate('budgets.error')); }
  }, [month, year]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));

  async function addBudget() {
    if (!category) { setError(t('budgets.choose')); return; }
    setBusy(true); setError('');
    try { await api.createBudget({ category, monthly_limit: parseAmount(limit), month: `${year}-${String(month).padStart(2, '0')}-01` }); setLimit(''); setCategory(null); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : t('budgets.create.error')); }
    finally { setBusy(false); }
  }

  return <View style={ui.page}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: bottomSpace }}>
      <ScreenHeader title={t('budgets.title')} subtitle={`${monthName(month)} ${year}`} />
      <View style={{ padding: 20, gap: 12 }}>
        <View style={[ui.panel, { gap: 12, marginBottom: 4 }]}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <Icon name="sheet" size={24} color={colors.primary} />
            <View style={{ flex: 1 }}><Text accessibilityRole="header" style={ui.heading}>{t('sheet.title')}</Text><Text style={ui.body}>{t(sheet?.saved ? 'sheet.active' : 'sheet.intro')}</Text></View>
          </View>
          <Button title={t(sheet?.saved ? 'sheet.edit' : 'sheet.create')} variant={sheet?.saved ? 'tonal' : 'primary'} onPress={() => router.push('/sheet')} />
        </View>
        {!summary && !error ? <ActivityIndicator color={colors.primary} /> : null}
        {summary?.budgets.map((item) => {
          const percentage = Number(item.percentage);
          return <View key={item.category} style={[ui.card, { gap: 12 }]}>
            <View style={ui.row}><CategoryTile category={item.category} size={40} /><View style={{ flex: 1 }}><Text numberOfLines={1} style={ui.strong}>{categoryName(item.category)}</Text>{sheet?.saved ? <Text numberOfLines={1} style={ui.small}>{t(item.id === null ? 'sheet.monthly' : 'sheet.once')}</Text> : null}</View><Pill percentage={percentage}>{t('budgets.used', { percent: percentage })}</Pill>{item.id === null ? null : <DeleteButton label={t('delete.row', { name: categoryName(item.category) })} onPress={() => setDeleting(item)} />}</View>
            <Meter percentage={percentage} color={budgetTone(percentage).bar} />
            <View style={ui.row}><Text style={ui.small}>{t('amount.spent', { amount: money(item.spent) })}</Text><Text style={ui.small}>{t('amount.limit', { amount: money(item.limit) })}</Text></View>
          </View>;
        })}
        {summary && !summary.budgets.length ? <View style={[ui.panel, { alignItems: 'center', paddingVertical: 24 }]}><Text style={ui.body}>{t('budgets.empty')}</Text></View> : null}
        <View style={[ui.card, { gap: 16, marginTop: 12 }]}>
          <View><Text accessibilityRole="header" style={ui.heading}>{t(sheet?.saved ? 'sheet.exception' : 'budgets.create.title')}</Text><Text style={ui.body}>{t(sheet?.saved ? 'sheet.exception.note' : 'budgets.create.note')}</Text></View>
          <View style={{ gap: 8 }}><Text style={ui.label}>{t('budgets.category')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{categories.map((item) => <Chip key={item.id} title={item.custom ? item.name : categoryName(item.name)} selected={category === item.id} onPress={() => setCategory(item.id)} />)}</View></View>
          <Field label={t('budgets.limit', { code: currency.code })} value={limit} onChangeText={setLimit} keyboardType="decimal-pad" placeholder="0.00" />
          {error ? <Notice>{error}</Notice> : null}
          <Button title={t(busy ? 'saving' : 'budgets.create')} onPress={addBudget} disabled={busy} />
        </View>
      </View>
    </ScrollView>
    {deleting ? <ConfirmDelete title={t('delete.budget')} item={`${categoryName(deleting.category)} · ${money(deleting.limit)}`} note={t('delete.budget.note')} onClose={() => setDeleting(null)} onDelete={async () => { if (deleting.id !== null) await api.deleteBudget(deleting.id); void load(); }} /> : null}
    <TabBar active="budgets" />
  </View>;
}
