import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { Button, Notice } from '../components/controls';
import { CategoryTile } from '../components/Icon';
import { FormScreen } from '../components/layout';
import { Text, TextInput } from '../components/Text';
import { api, Sheet } from '../lib/api';
import { parseAmount, useCurrency } from '../lib/currency';
import { translate, useI18n } from '../lib/i18n';
import { colors, fonts, ui } from '../lib/ui';

export default function SheetScreen() {
  const { currency, money } = useCurrency(); const { t, category } = useI18n();
  const [sheet, setSheet] = useState<Sheet | null>(null); const [amounts, setAmounts] = useState<Record<number, string>>({});
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.sheet().then((data) => {
      setSheet(data); setAmounts(Object.fromEntries(data.items.map((item) => [item.category, item.amount ?? ''])));
    }).catch((e) => setError(e instanceof Error ? e.message : translate('sheet.error')));
  }, []);

  const total = Object.values(amounts).reduce((sum, amount) => sum + (Number(parseAmount(amount)) || 0), 0);

  async function save() {
    setBusy(true); setError('');
    try {
      await api.saveSheet(Object.entries(amounts).map(([id, amount]) => ({ category: Number(id), amount: parseAmount(amount) || null })));
      if (router.canGoBack()) router.back(); else router.replace('/budgets');
    } catch (e) { setError(e instanceof Error ? e.message : t('sheet.save.error')); }
    finally { setBusy(false); }
  }

  return <FormScreen title={t('sheet.title')} subtitle={t('sheet.subtitle')}>
    <Text style={ui.body}>{t('sheet.note')}</Text>
    {sheet ? <View style={[ui.card, { paddingVertical: 4 }]}>
      {sheet.items.map((item, index) => {
        const name = item.custom ? item.name : category(item.name);
        return <View key={item.category} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10, borderTopWidth: index ? 1 : 0, borderTopColor: colors.track }}>
          <CategoryTile category={item.name} size={36} />
          <Text numberOfLines={2} style={[ui.strong, { flex: 1 }]}>{name}</Text>
          <TextInput accessibilityLabel={name} value={amounts[item.category]} onChangeText={(text) => setAmounts((all) => ({ ...all, [item.category]: text }))} keyboardType="decimal-pad" placeholder={t('sheet.none')} placeholderTextColor="#6F7978" maxLength={12} style={[ui.input, { width: 128, textAlign: 'right' }]} />
        </View>;
      })}
      <View style={[ui.row, { paddingVertical: 16, borderTopWidth: 1, borderTopColor: colors.line }]}>
        <Text style={ui.strong}>{t('sheet.total')}</Text>
        <Text numberOfLines={1} adjustsFontSizeToFit style={{ flexShrink: 1, color: colors.ink, fontFamily: fonts.display, fontSize: 20, fontVariant: ['tabular-nums'] }}>{money(total.toFixed(currency.decimals))}</Text>
      </View>
    </View> : error ? null : <ActivityIndicator color={colors.primary} />}
    {error ? <Notice>{error}</Notice> : null}
    <Button title={t(busy ? 'saving' : 'sheet.save')} onPress={save} disabled={busy || !sheet} />
  </FormScreen>;
}
