import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Button, Field, Notice } from '../components/controls';
import { AuthScreen } from '../components/layout';
import { Text } from '../components/Text';
import { api } from '../lib/api';
import { useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function SignupScreen() {
  const { t } = useI18n();
  const [username, setUsername] = useState(''); const [email, setEmail] = useState('');
  const [password, setPassword] = useState(''); const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true); setError('');
    try { await api.signup({ username: username.trim(), email: email.trim(), password, password_confirm: confirmation }); router.push({ pathname: '/verify', params: { email: email.trim() } }); }
    catch (e) { setError(e instanceof Error ? e.message : t('signup.error')); }
    finally { setBusy(false); }
  }

  return <AuthScreen title={t('signup.title')} subtitle={t('signup.subtitle')}
    footer={<Text style={ui.body}>{t('signup.registered')} <Link href="/login" asChild><Text style={ui.link}>{t('login.submit')}</Text></Link></Text>}>
    {error ? <Notice>{error}</Notice> : null}
    <Field label={t('username')} autoCapitalize="none" autoCorrect={false} value={username} onChangeText={setUsername} placeholder={t('signup.username.hint')} />
    <Field label={t('email')} autoCapitalize="none" keyboardType="email-address" autoComplete="email" value={email} onChangeText={setEmail} placeholder="you@example.com" />
    <Field label={t('password')} secureTextEntry autoComplete="new-password" value={password} onChangeText={setPassword} placeholder={t('signup.password.hint')} />
    <Field label={t('signup.confirm')} secureTextEntry autoComplete="new-password" value={confirmation} onChangeText={setConfirmation} placeholder={t('signup.confirm.hint')} />
    <Button title={t(busy ? 'signup.busy' : 'signup.submit')} onPress={submit} disabled={busy} />
  </AuthScreen>;
}
