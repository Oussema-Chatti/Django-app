import { useState } from 'react';
import { View } from 'react-native';
import { Button, Field, Notice } from '../components/controls';
import { FormScreen } from '../components/layout';
import { Text } from '../components/Text';
import { api } from '../lib/api';
import { useI18n } from '../lib/i18n';
import { endSession } from '../lib/session';
import { colors, ui } from '../lib/ui';

export default function DeleteAccountScreen() {
  const { t } = useI18n();
  const [password, setPassword] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  async function remove() {
    setBusy(true); setError('');
    try { await api.deleteAccount(password); await endSession(); }
    catch (e) { setError(e instanceof Error ? e.message : t('delete.error')); setBusy(false); }
  }

  return <FormScreen title={t('profile.delete')} subtitle={t('delete.subtitle')}>
    <View style={{ borderRadius: 16, padding: 16, gap: 4, backgroundColor: colors.dangerSoft }}>
      <Text style={[ui.strong, { color: colors.dangerInk }]}>{t('delete.warning')}</Text>
      <Text style={[ui.body, { color: colors.dangerInk }]}>{t('delete.warning.note')}</Text>
    </View>
    {error ? <Notice>{error}</Notice> : null}
    <Field label={t('delete.password')} secureTextEntry autoComplete="current-password" value={password} onChangeText={setPassword} />
    <Button title={t(busy ? 'delete.busy' : 'delete.submit')} variant="dangerSolid" onPress={remove} disabled={busy || !password} />
  </FormScreen>;
}
