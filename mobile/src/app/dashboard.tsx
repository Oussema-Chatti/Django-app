import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, View } from 'react-native';
import { Avatar } from '../components/Avatar';
import { ConfirmDelete, DeleteButton } from '../components/ConfirmDelete';
import { budgetTone, Meter, Notice, Pill } from '../components/controls';
import { CategoryTile, Icon } from '../components/Icon';
import { Canopy, TabBar, useTabBarSpace } from '../components/layout';
import { Text } from '../components/Text';
import { api, Dashboard, Transaction, UserProfile } from '../lib/api';
import { useCurrency } from '../lib/currency';
import { translate, useI18n } from '../lib/i18n';
import { colors, fonts, ui } from '../lib/ui';

const PREVIEW_COUNT = 8;

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? 'greeting.morning' : hour < 18 ? 'greeting.afternoon' : 'greeting.evening';
}

export default function DashboardScreen() {
  const today = new Date();
  const params = useLocalSearchParams<{ month?: string; year?: string }>();
  const initialMonth = Number(params.month) || today.getMonth() + 1; const initialYear = Number(params.year) || today.getFullYear();
  const [month, setMonth] = useState(initialMonth); const [year, setYear] = useState(initialYear);
  const [summary, setSummary] = useState<Dashboard | null>(null); const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  const [showAll, setShowAll] = useState(false); const [deleting, setDeleting] = useState<Transaction | null>(null);
  const bottomSpace = useTabBarSpace(); const { money } = useCurrency(); const { t, month: monthName, shortMonth, category } = useI18n();

  const load = useCallback(async () => {
    setBusy(true); setError('');
    try {
      const [dashboard, rows, user] = await Promise.all([api.dashboard(month, year), api.transactions(month, year), api.me()]);
      setSummary(dashboard); setTransactions(rows); setProfile(user);
    } catch (e) { setError(e instanceof Error ? e.message : translate('home.error')); }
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
    setMonth(next.getMonth() + 1); setYear(next.getFullYear()); setShowAll(false);
  }

  const budgets = summary?.budgets ?? [];
  const limit = budgets.reduce((total, item) => total + Number(item.limit), 0);
  const spent = budgets.reduce((total, item) => total + Number(item.spent), 0);
  const used = limit ? (spent / limit) * 100 : 0;
  const nameOf = (item: Transaction) => item.description || category(item.category_name);
  const signed = (item: Transaction) => money(item.amount, item.category_type === 'INCOME' ? '+' : '−');
  const visible = showAll ? transactions : transactions.slice(0, PREVIEW_COUNT);

  return <View style={ui.page}>
    <ScrollView refreshControl={<RefreshControl refreshing={busy} onRefresh={load} tintColor={colors.primary} />} contentContainerStyle={{ paddingBottom: bottomSpace }}>
      <Canopy paddingBottom={96}>
        <View style={ui.row}>
          <Pressable accessibilityRole="button" accessibilityLabel={t('tab.profile')} onPress={() => router.push('/profile')} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, flexShrink: 1 }}>
            <Avatar profile={profile} size={40} />
            <View style={{ flexShrink: 1 }}><Text style={[ui.small, { color: colors.brandSoft }]}>{t(greeting())}</Text><Text numberOfLines={1} style={[ui.heading, { color: '#FFFFFF' }]}>{profile?.first_name || profile?.username || t('greeting.there')}</Text></View>
          </Pressable>
          <View style={{ flexDirection: 'row', alignItems: 'center', borderRadius: 12, backgroundColor: colors.primary }}>
            <MonthButton label={t('month.previous')} icon="back" onPress={() => shiftMonth(-1)} />
            <Text style={{ color: '#FFFFFF', fontFamily: fonts.semibold, fontSize: 13 }}>{shortMonth(month)} {year}</Text>
            <MonthButton label={t('month.next')} icon="next" onPress={() => shiftMonth(1)} />
          </View>
        </View>
      </Canopy>

      <View style={{ paddingHorizontal: 20, marginTop: -64, gap: 24 }}>
        <View style={{ backgroundColor: colors.primary, padding: 24, borderRadius: 20, gap: 16, boxShadow: '0px 10px 18px rgba(6, 60, 57, 0.25)' }}>
          <View style={{ gap: 4 }}>
            <Text style={[ui.label, { color: colors.brandSoft }]}>{t('net.balance')}</Text>
            <Text numberOfLines={1} adjustsFontSizeToFit style={{ color: '#FFFFFF', fontFamily: fonts.display, fontSize: 30, lineHeight: 36, letterSpacing: -0.5, fontVariant: ['tabular-nums'] }}>{money(summary?.totals.net_balance ?? 0)}</Text>
          </View>
          <View style={{ flexDirection: 'row', gap: 12, paddingTop: 12, borderTopWidth: 1, borderTopColor: 'rgba(255,255,255,0.15)' }}>
            <Total icon="income" label={t('income')} value={summary?.totals.income ?? 0} />
            <Total icon="expense" label={t('expenses')} value={summary?.totals.expenses ?? 0} />
          </View>
        </View>

        {error ? <Notice>{error}</Notice> : null}

        {budgets.length ? <View style={[ui.panel, { gap: 8 }]}>
          <View style={ui.row}><Text style={[ui.strong, { fontSize: 14 }]}>{t('home.month.budget', { month: monthName(month) })}</Text><Text style={{ color: spent > limit ? colors.danger : colors.success, fontFamily: fonts.semibold, fontSize: 12 }}>{t(spent > limit ? 'home.over' : 'home.left', { amount: money(Math.abs(limit - spent)) })}</Text></View>
          <Meter percentage={used} color={budgetTone(used).bar} />
          <View style={ui.row}><Text style={ui.small}>{t('amount.spent', { amount: money(spent) })}</Text><Text style={ui.small}>{t('amount.limit', { amount: money(limit) })}</Text></View>
        </View> : null}

        <View style={{ gap: 12 }}>
          <View style={ui.row}><Text accessibilityRole="header" style={ui.heading}>{t('budgets.title')}</Text><Pressable accessibilityRole="link" hitSlop={8} onPress={() => router.push('/budgets')}><Text style={ui.link}>{t('see.all')}</Text></Pressable></View>
          {budgets.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12 }}>{budgets.slice(0, 4).map((budget) => {
            const percentage = Number(budget.percentage);
            return <View key={budget.category} style={[ui.card, { flexBasis: '45%', flexGrow: 1, gap: 8 }]}>
              <View style={ui.row}><CategoryTile category={budget.category} size={32} /><Pill percentage={percentage}>{Math.round(percentage)}%</Pill></View>
              <Text numberOfLines={1} style={[ui.strong, { fontSize: 14 }]}>{category(budget.category)}</Text>
              <View><Text numberOfLines={1} style={[ui.small, { color: colors.ink, fontFamily: fonts.semibold }]}>{money(budget.spent)}</Text><Text numberOfLines={1} style={ui.small}>{t('home.of', { amount: money(budget.limit) })}</Text></View>
              <Meter percentage={percentage} color={budgetTone(percentage).bar} />
            </View>;
          })}</View> : <Text style={ui.body}>{t('home.no.budgets', { month: `${monthName(month)} ${year}` })}</Text>}
        </View>

        <View style={{ gap: 4 }}>
          <View style={[ui.row, { marginBottom: 4 }]}><Text accessibilityRole="header" style={ui.heading}>{t('transactions')}</Text>{transactions.length > PREVIEW_COUNT ? <Pressable accessibilityRole="button" hitSlop={8} onPress={() => setShowAll(!showAll)}><Text style={ui.link}>{showAll ? t('home.less') : t('home.all', { count: transactions.length })}</Text></Pressable> : null}</View>
          {busy && !summary ? <ActivityIndicator color={colors.primary} /> : visible.length ? visible.map((item) => {
            const income = item.category_type === 'INCOME';
            return <View key={item.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 8 }}>
              <CategoryTile category={item.category_name} income={income} />
              <View style={{ flex: 1 }}><Text numberOfLines={1} style={ui.strong}>{nameOf(item)}</Text><Text numberOfLines={1} style={ui.small}>{item.date} · {category(item.category_name)}</Text></View>
              <Text style={[ui.strong, { color: income ? colors.success : colors.danger, fontVariant: ['tabular-nums'] }]}>{signed(item)}</Text>
              <DeleteButton label={t('delete.row', { name: nameOf(item) })} onPress={() => setDeleting(item)} />
            </View>;
          }) : <View style={[ui.panel, { alignItems: 'center', paddingVertical: 24 }]}><Text style={ui.body}>{t('home.empty')}</Text></View>}
        </View>
      </View>
    </ScrollView>
    {deleting ? <ConfirmDelete title={t('delete.transaction')} item={`${nameOf(deleting)} · ${signed(deleting)}`} note={t('delete.subtitle')} onClose={() => setDeleting(null)} onDelete={async () => { await api.deleteTransaction(deleting.id); void load(); }} /> : null}
    <TabBar active="home" period={{ month, year }} />
  </View>;
}

function MonthButton({ label, icon, onPress }: { label: string; icon: 'back' | 'next'; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={{ width: 36, height: 40, alignItems: 'center', justifyContent: 'center' }}><Icon name={icon} color="#FFFFFF" /></Pressable>;
}

function Total({ icon, label, value }: { icon: 'income' | 'expense'; label: string; value: string | number }) {
  // The net balance above already names the currency.
  const { currency, money, plain } = useCurrency();
  return <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
    <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brand, alignItems: 'center', justifyContent: 'center' }}><Icon name={icon} size={16} color="#FFFFFF" /></View>
    <View style={{ flex: 1 }}><Text style={[ui.small, { color: colors.brandSoft }]}>{label}</Text><Text numberOfLines={1} adjustsFontSizeToFit style={[ui.strong, { color: '#FFFFFF', fontVariant: ['tabular-nums'] }]}>{currency.symbol ? money(value) : plain(value)}</Text></View>
  </View>;
}
