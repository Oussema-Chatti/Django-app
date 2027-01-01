import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';
import { Notice } from '../components/controls';
import { FormScreen, OptionRow } from '../components/layout';
import { Text } from '../components/Text';
import { api } from '../lib/api';
import { currencies, useCurrency } from '../lib/currency';
import { useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function CurrencyScreen() {
  const { currency } = useCurrency(); const { t, currencyName } = useI18n();
  const [saving, setSaving] = useState(''); const [error, setError] = useState('');

  async function choose(code: string) {
    setSaving(code); setError('');
    try {
      await api.updateProfile({ currency: code });
      if (router.canGoBack()) router.back(); else router.replace('/profile');
    } catch (e) { setError(e instanceof Error ? e.message : t('currency.error')); }
    finally { setSaving(''); }
  }

  return <FormScreen title={t('currency.title')} subtitle={t('currency.subtitle')}>
    <Text style={ui.body}>{t('currency.note')}</Text>
    {error ? <Notice>{error}</Notice> : null}
    <View style={[ui.card, { paddingVertical: 4 }]}>
      {currencies.map((item, index) => <OptionRow key={item.code} first={!index} code={item.code} title={currencyName(item) + (item.symbol ? ` (${item.symbol})` : '')}
        selected={item.code === currency.code} busy={saving === item.code} disabled={Boolean(saving)} onPress={() => choose(item.code)} />)}
    </View>
  </FormScreen>;
}
