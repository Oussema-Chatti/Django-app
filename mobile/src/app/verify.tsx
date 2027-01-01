import { Link, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Button, Field, Notice } from '../components/controls';
import { AuthScreen } from '../components/layout';
import { Text } from '../components/Text';
import { api, saveTokens } from '../lib/api';
import { translateServer, useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function VerifyScreen() {
  const { t } = useI18n();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email ?? ''); const [code, setCode] = useState('');
  const [message, setMessage] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  async function verify() {
    setBusy(true); setError(''); setMessage('');
    try { const tokens = await api.verifyEmail(email.trim(), code.trim()); await saveTokens(tokens); router.replace('/dashboard'); }
    catch (e) { setError(e instanceof Error ? e.message : t('verify.error')); }
    finally { setBusy(false); }
  }
  async function resend() {
    setError(''); setMessage('');
    try { const result = await api.resendOtp(email.trim()); setMessage(translateServer(result.detail)); }
    catch (e) { setError(e instanceof Error ? e.message : t('verify.resend.error')); }
  }

  return <AuthScreen title={t('verify.title')} subtitle={t('verify.subtitle')}
    footer={<Link href="/login" asChild><Text style={ui.link}>{t('verify.back')}</Text></Link>}>
    {error ? <Notice>{error}</Notice> : null}{message ? <Notice tone="success">{message}</Notice> : null}
    <Field label={t('verify.email')} autoCapitalize="none" keyboardType="email-address" value={email} onChangeText={setEmail} />
    <Field label={t('verify.code')} keyboardType="number-pad" autoComplete="one-time-code" maxLength={6} value={code} onChangeText={setCode} placeholder="000000" style={{ letterSpacing: 8, fontSize: 21, textAlign: 'center' }} />
    <Button title={t(busy ? 'verify.busy' : 'verify.submit')} onPress={verify} disabled={busy} />
    <Button title={t('verify.resend')} variant="text" onPress={resend} />
  </AuthScreen>;
}
