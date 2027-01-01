import { useState } from 'react';
import { Button, Field, Notice } from '../components/controls';
import { FormScreen } from '../components/layout';
import { api, saveTokens } from '../lib/api';
import { useI18n } from '../lib/i18n';

export default function ChangePasswordScreen() {
  const { t } = useI18n();
  const [current, setCurrent] = useState(''); const [password, setPassword] = useState(''); const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [done, setDone] = useState(false);

  async function save() {
    setBusy(true); setError(''); setDone(false);
    try {
      await saveTokens(await api.changePassword({ current_password: current, new_password: password, new_password_confirm: confirmation }));
      setCurrent(''); setPassword(''); setConfirmation(''); setDone(true);
    } catch (e) { setError(e instanceof Error ? e.message : t('password.error')); }
    finally { setBusy(false); }
  }

  return <FormScreen title={t('profile.password')} subtitle={t('password.subtitle')}>
    {error ? <Notice>{error}</Notice> : null}
    {done ? <Notice tone="success">{t('password.done')}</Notice> : null}
    <Field label={t('password.current')} secureTextEntry autoComplete="current-password" value={current} onChangeText={setCurrent} />
    <Field label={t('password.new')} secureTextEntry autoComplete="new-password" value={password} onChangeText={setPassword} />
    <Field label={t('password.confirm')} secureTextEntry autoComplete="new-password" value={confirmation} onChangeText={setConfirmation} />
    <Button title={t(busy ? 'saving' : 'profile.password')} onPress={save} disabled={busy || !current || !password || !confirmation} />
  </FormScreen>;
}
