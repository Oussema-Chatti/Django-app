import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Button, Field, Notice } from '../components/controls';
import { AuthScreen } from '../components/layout';
import { Text } from '../components/Text';
import { api, saveTokens } from '../lib/api';
import { useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function LoginScreen() {
  const { t } = useI18n();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true); setError('');
    try { const tokens = await api.login(username.trim(), password); await saveTokens(tokens); router.replace('/dashboard'); }
    catch (e) { setError(e instanceof Error ? e.message : t('login.error')); }
    finally { setBusy(false); }
  }

  return <AuthScreen title={t('login.title')} subtitle={t('login.subtitle')}
    footer={<Text style={ui.body}>{t('login.new')} <Link href="/signup" asChild><Text style={ui.link}>{t('login.create')}</Text></Link></Text>}>
    {error ? <Notice>{error}</Notice> : null}
    <Field label={t('username')} autoCapitalize="none" autoCorrect={false} autoComplete="username" value={username} onChangeText={setUsername} placeholder={t('login.username.hint')} />
    <Field label={t('password')} secureTextEntry autoComplete="current-password" value={password} onChangeText={setPassword} placeholder={t('login.password.hint')} onSubmitEditing={submit} />
    <Button title={t(busy ? 'login.busy' : 'login.submit')} onPress={submit} disabled={busy} />
  </AuthScreen>;
}
