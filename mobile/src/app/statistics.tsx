import { useFocusEffect } from 'expo-router';
import { ReactNode, useCallback, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, View } from 'react-native';
import { Button, Chip, Meter, Notice } from '../components/controls';
import { Icon } from '../components/Icon';
import { ScreenHeader, TabBar, useTabBarSpace } from '../components/layout';
import { Text } from '../components/Text';
import { api, Statistics } from '../lib/api';
import { useCurrency } from '../lib/currency';
import { translate, useI18n } from '../lib/i18n';
import { colors, fonts, ui } from '../lib/ui';

const RANGES = [3, 6, 12] as const;
const CHART_HEIGHT = 140;
const ROW_HEIGHT = 40;

type Period = { count: (typeof RANGES)[number]; year: number; month: number };
type Month = Statistics['months'][number];

const isCurrent = (item: { year: number; month: number }) => {
  const now = new Date();
  return item.year === now.getFullYear() && item.month === now.getMonth() + 1;
};

export default function StatisticsScreen() {
  const [period, setPeriod] = useState<Period>(() => { const now = new Date(); return { count: 6, year: now.getFullYear(), month: now.getMonth() + 1 }; });
  const [data, setData] = useState<Statistics | null>(null); const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState('');
  const latest = useRef(0); const { t } = useI18n(); const { shortName } = useMonthNames();
  const bottomSpace = useTabBarSpace();

  const load = useCallback(async () => {
    const id = ++latest.current;
    try {
      const next = await api.statistics(period.count, period.month, period.year);
      if (id === latest.current) { setData(next); setError(''); }
    } catch (e) { if (id === latest.current) setError(e instanceof Error ? e.message : translate('stats.error')); }
  }, [period]);
  useFocusEffect(useCallback(() => { void load(); }, [load]));

  function show(next: Period) { setSelected(null); setPeriod(next); }
  function shift(direction: 1 | -1) {
    const end = new Date(period.year, period.month - 1 + direction * period.count, 1);
    const now = new Date();
    const limited = end > now ? now : end;
    show({ ...period, year: limited.getFullYear(), month: limited.getMonth() + 1 });
  }

  const months = data?.months ?? [];
  // Until a month is tapped, show the last one in the range.
  const index = selected !== null && selected < months.length ? selected : months.length - 1;
  const first = months[0]; const last = months[months.length - 1];

  return <View style={ui.page}>
    <ScrollView contentContainerStyle={{ paddingBottom: bottomSpace }}>
      <ScreenHeader title={t('stats.title')} subtitle={t('stats.subtitle')} />
      <View style={{ padding: 20, gap: 20 }}>
        <View style={{ gap: 12 }}>
          <View style={{ flexDirection: 'row', gap: 8 }}>{RANGES.map((count) => <Chip key={count} title={t(`stats.${count}`)} selected={period.count === count} onPress={() => show({ ...period, count })} />)}</View>
          {first ? <View style={ui.row}>
            <Arrow label={t('stats.earlier')} icon="back" onPress={() => shift(-1)} />
            <Text style={ui.strong}>{shortName(first)} {first.year} – {shortName(last)} {last.year}</Text>
            <Arrow label={t('stats.later')} icon="next" disabled={isCurrent(period)} onPress={() => shift(1)} />
          </View> : null}
        </View>
        {error ? <View style={{ gap: 8 }}><Notice>{error}</Notice><Button title={t('try.again')} variant="tonal" onPress={load} /></View> : null}
        {!data && !error ? <ActivityIndicator color={colors.primary} /> : null}
        {data ? <>
          <Summary months={months} />
          <SpendingChart months={months} selected={index} onSelect={setSelected} />
          <MonthDetail data={data} index={index} />
          <MonthTable months={months} selected={index} onSelect={setSelected} />
          <CategoryTable data={data} />
        </> : null}
      </View>
    </ScrollView>
    <TabBar active="stats" />
  </View>;
}

function useMonthNames() {
  const { month, shortMonth } = useI18n();
  return {
    shortName: (item: Month) => shortMonth(item.month),
    fullName: (item: Month) => `${month(item.month).charAt(0).toUpperCase()}${month(item.month).slice(1)} ${item.year}`,
  };
}

function Arrow({ label, icon, onPress, disabled = false }: { label: string; icon: 'back' | 'next'; onPress: () => void; disabled?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled }} disabled={disabled} onPress={onPress} style={{ width: 44, height: 44, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.tint, opacity: disabled ? 0.4 : 1 }}><Icon name={icon} color={colors.primary} /></Pressable>;
}

function Card({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return <View style={[ui.card, { gap: 16 }]}>
    <View><Text accessibilityRole="header" style={ui.heading}>{title}</Text>{note ? <Text style={ui.small}>{note}</Text> : null}</View>
    {children}
  </View>;
}

function Summary({ months }: { months: Month[] }) {
  const { money } = useCurrency(); const { t } = useI18n(); const { fullName } = useMonthNames();
  const active = months.filter((item) => Number(item.expenses) > 0);
  const total = active.reduce((sum, item) => sum + Number(item.expenses), 0);
  const highest = active.reduce<Month | null>((best, item) => (best && Number(best.expenses) >= Number(item.expenses) ? best : item), null);
  return <View style={{ backgroundColor: colors.primary, borderRadius: 20, padding: 20, gap: 16 }}>
    <View><Text style={[ui.label, { color: colors.brandSoft }]}>{t('stats.total')}</Text><Text numberOfLines={1} adjustsFontSizeToFit style={{ color: '#FFFFFF', fontFamily: fonts.display, fontSize: 30, lineHeight: 36, fontVariant: ['tabular-nums'] }}>{money(total)}</Text></View>
    <View style={{ flexDirection: 'row', gap: 12, paddingTop: 12, borderTopWidth: 1, borderTopColor: 'rgba(255,255,255,0.15)' }}>
      <Figure label={t('stats.average')} value={money(active.length ? total / active.length : 0)} note={active.length < months.length ? t('stats.active', { count: active.length }) : undefined} />
      <Figure label={t('stats.highest')} value={highest ? money(highest.expenses) : '–'} note={highest ? fullName(highest) : undefined} />
    </View>
  </View>;
}

function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return <View style={{ flex: 1 }}>
    <Text style={[ui.small, { color: colors.brandSoft }]}>{label}</Text>
    <Text numberOfLines={1} adjustsFontSizeToFit style={[ui.strong, { color: '#FFFFFF', fontVariant: ['tabular-nums'] }]}>{value}</Text>
    {note ? <Text style={[ui.small, { color: colors.brandSoft }]}>{note}</Text> : null}
  </View>;
}

function SpendingChart({ months, selected, onSelect }: { months: Month[]; selected: number; onSelect: (index: number) => void }) {
  const { money } = useCurrency(); const { t, rtl } = useI18n(); const { shortName, fullName } = useMonthNames();
  const max = Math.max(...months.map((item) => Number(item.expenses)), 0);
  return <Card title={t('stats.chart')} note={t('stats.chart.note')}>
    <View style={{ flexDirection: 'row' }}>{months.map((item, index) => {
      const value = Number(item.expenses); const active = index === selected;
      return <Pressable key={`${item.year}-${item.month}`} accessibilityRole="button" accessibilityLabel={`${fullName(item)}, ${t('amount.spent', { amount: money(value) })}`} accessibilityState={{ selected: active }} onPress={() => onSelect(index)} style={{ flex: 1, alignItems: 'center', gap: 6 }}>
        <View style={{ height: CHART_HEIGHT, alignSelf: 'stretch', alignItems: 'center', justifyContent: 'flex-end', borderBottomWidth: 1, borderBottomColor: colors.line }}>
          <View style={{ width: '64%', maxWidth: 32, height: value ? Math.max(3, (value / max) * CHART_HEIGHT) : 0, borderTopLeftRadius: 4, borderTopRightRadius: 4, backgroundColor: active ? colors.primary : '#7DB5AF' }} />
        </View>
        {/* Arabic months have no short form, so twelve of them only fit as numbers. */}
        <Text numberOfLines={1} style={{ textAlign: 'center', color: active ? colors.primary : colors.muted, fontFamily: active ? fonts.semibold : fonts.body, fontSize: 11 }}>{rtl && months.length > 6 ? item.month : shortName(item)}</Text>
      </Pressable>;
    })}</View>
  </Card>;
}

function MonthDetail({ data, index }: { data: Statistics; index: number }) {
  const { money } = useCurrency(); const { t, month: monthName, category } = useI18n(); const { fullName } = useMonthNames();
  const month = data.months[index]; const previous = data.months[index - 1];
  const spent = Number(month.expenses); const before = Number(previous?.expenses ?? 0);
  // A month that is still running can't be compared with a finished one.
  const change = !isCurrent(month) && before > 0 ? Math.round(((spent - before) / before) * 100) : null;
  const rows = data.categories.map((item) => ({ id: item.category_id, name: category(item.category), value: Number(item.monthly[index]) })).filter((item) => item.value > 0).sort((a, b) => b.value - a.value);
  const note = isCurrent(month) ? t('stats.so.far') : change === null ? undefined
    : t(change === 0 ? 'stats.same' : change > 0 ? 'stats.more' : 'stats.less', { percent: Math.abs(change), month: monthName(previous.month) });
  return <Card title={fullName(month)} note={note}>
    <View style={{ gap: 8 }}>
      <Line label={t('income')} value={money(month.income)} color={colors.success} />
      <Line label={t('stats.spent')} value={money(month.expenses)} color={colors.danger} />
      <Line label={t('stats.left')} value={money(month.net)} color={colors.ink} />
    </View>
    <View style={{ borderTopWidth: 1, borderTopColor: colors.track, paddingTop: 16, gap: 14 }}>
      {rows.length ? rows.map((item) => <View key={item.id} style={{ gap: 6 }}>
        <View style={ui.row}><Text numberOfLines={1} style={[ui.body, { color: colors.ink, flexShrink: 1 }]}>{item.name}</Text><Text style={[ui.strong, { fontSize: 14, fontVariant: ['tabular-nums'] }]}>{money(item.value)} <Text style={ui.small}>{Math.round((item.value / spent) * 100)}%</Text></Text></View>
        <Meter percentage={(item.value / spent) * 100} />
      </View>) : <Text style={ui.body}>{t('stats.empty.month')}</Text>}
    </View>
  </Card>;
}

function Line({ label, value, color }: { label: string; value: string; color: string }) {
  return <View style={ui.row}><Text style={ui.body}>{label}</Text><Text style={[ui.strong, { color, fontVariant: ['tabular-nums'] }]}>{value}</Text></View>;
}

function Cell({ children, header = false, strong = false, color = colors.ink }: { children: string; header?: boolean; strong?: boolean; color?: string }) {
  return <Text numberOfLines={1} adjustsFontSizeToFit={!header} style={{ textAlign: 'right', color: header ? colors.muted : color, fontFamily: header || strong ? fonts.semibold : fonts.body, fontSize: header ? 12 : 13, fontVariant: ['tabular-nums'] }}>{children}</Text>;
}

function MonthTable({ months, selected, onSelect }: { months: Month[]; selected: number; onSelect: (index: number) => void }) {
  const { currency, plain } = useCurrency(); const { t, rtl } = useI18n(); const { shortName, fullName } = useMonthNames();
  const sum = (key: 'income' | 'expenses' | 'net') => plain(months.reduce((total, item) => total + Number(item[key]), 0));
  const row = { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: ROW_HEIGHT, paddingHorizontal: 8 } as const;
  return <Card title={t('stats.table')} note={t('stats.table.note', { code: currency.code })}>
    <View style={{ marginHorizontal: -8 }}>
      <View style={row}><Text style={[ui.label, { width: 64, fontSize: 12 }]}>{t('stats.month')}</Text>{[t('income'), t('stats.spent'), t('stats.left')].map((title) => <View key={title} style={{ flex: 1 }}><Cell header>{title}</Cell></View>)}</View>
      {months.map((item, index) => ({ item, index })).reverse().map(({ item, index }) => <Pressable key={`${item.year}-${item.month}`} accessibilityRole="button" accessibilityLabel={`${fullName(item)}: ${t('income')} ${plain(item.income)}, ${t('stats.spent')} ${plain(item.expenses)}, ${t('stats.left')} ${plain(item.net)}`} accessibilityState={{ selected: index === selected }} onPress={() => onSelect(index)} style={[row, { borderTopWidth: 1, borderTopColor: colors.track, backgroundColor: index === selected ? colors.tint : undefined }]}>
        <Text numberOfLines={1} style={{ width: 64, color: colors.ink, fontFamily: fonts.medium, fontSize: rtl ? 12 : 13 }}>{shortName(item)} {String(item.year % 100).padStart(2, '0')}</Text>
        <View style={{ flex: 1 }}><Cell>{plain(item.income)}</Cell></View>
        <View style={{ flex: 1 }}><Cell>{plain(item.expenses)}</Cell></View>
        <View style={{ flex: 1 }}><Cell color={Number(item.net) < 0 ? colors.danger : colors.success}>{plain(item.net)}</Cell></View>
      </Pressable>)}
      <View style={[row, { borderTopWidth: 2, borderTopColor: colors.line }]}><Text style={[ui.label, { width: 64, color: colors.ink }]}>{t('stats.sum')}</Text>{(['income', 'expenses', 'net'] as const).map((key) => <View key={key} style={{ flex: 1 }}><Cell strong>{sum(key)}</Cell></View>)}</View>
    </View>
  </Card>;
}

function CategoryTable({ data }: { data: Statistics }) {
  const { currency, plain } = useCurrency(); const { t, category } = useI18n(); const { shortName } = useMonthNames();
  // The names stay in place while the months scroll sideways.
  const columns = [
    { key: 'total', title: t('stats.sum'), values: data.categories.map((item) => item.total) },
    ...data.months.map((month, index) => ({ key: `${month.year}-${month.month}`, title: shortName(month), values: data.categories.map((item) => item.monthly[index]) })).reverse(),
  ];
  const cell = { height: ROW_HEIGHT, justifyContent: 'center' } as const;
  return <Card title={t('stats.categories')} note={data.categories.length ? t('stats.categories.note', { code: currency.code }) : undefined}>
    {data.categories.length ? <View style={{ flexDirection: 'row' }}>
      <View style={{ width: 104, borderEndWidth: 1, borderEndColor: colors.track }}>
        <View style={cell}><Text style={[ui.label, { fontSize: 12 }]}>{t('category')}</Text></View>
        {data.categories.map((item) => <View key={item.category_id} style={[cell, { borderTopWidth: 1, borderTopColor: colors.track, paddingEnd: 6 }]}><Text numberOfLines={1} style={{ color: colors.ink, fontFamily: fonts.medium, fontSize: 13 }}>{category(item.category)}</Text></View>)}
      </View>
      {/* Phones disagree on where a right-to-left list starts, so this one is always left-to-right. */}
      <ScrollView horizontal showsHorizontalScrollIndicator style={{ direction: 'ltr' }}>
        {columns.map((column) => <View key={column.key} style={{ minWidth: 76 }}>
          <View style={[cell, { paddingLeft: 12 }]}><Cell header>{column.title}</Cell></View>
          {column.values.map((value, index) => <View key={data.categories[index].category_id} style={[cell, { borderTopWidth: 1, borderTopColor: colors.track, paddingLeft: 12 }]}><Cell strong={column.key === 'total'} color={Number(value) ? colors.ink : colors.muted}>{Number(value) ? plain(value) : '–'}</Cell></View>)}
        </View>)}
      </ScrollView>
    </View> : <Text style={ui.body}>{t('stats.empty')}</Text>}
  </Card>;
}
