import { Link, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, Text, TextInput, View } from 'react-native';
import { api, saveTokens } from '../lib/api';
import { colors, ui } from '../lib/ui';

export default function VerifyScreen() {
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email ?? ''); const [code, setCode] = useState('');
  const [message, setMessage] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  async function verify() {
    setBusy(true); setError(''); setMessage('');
    try { const tokens = await api.verifyEmail(email.trim(), code.trim()); await saveTokens(tokens); router.replace('/dashboard'); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not verify the code.'); }
    finally { setBusy(false); }
  }
  async function resend() {
    setError(''); setMessage('');
    try { const result = await api.resendOtp(email.trim()); setMessage(result.detail); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not resend the code.'); }
  }
  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <View style={[ui.content, { flex: 1, justifyContent: 'center' }]}>
      <View style={{ gap: 8, marginBottom: 18 }}><Text style={ui.brand}>◈ Fintrack</Text><Text style={ui.eyebrow}>ONE QUICK CHECK</Text><Text style={ui.title}>Verify your email</Text><Text style={ui.subtitle}>Enter the six-digit code we sent to your email address.</Text></View>
      <View style={[ui.card, { gap: 15 }]}>
        {error ? <Text style={ui.error}>{error}</Text> : null}{message ? <Text style={[ui.subtitle, { color: colors.greenDark }]}>{message}</Text> : null}
        <View><Text style={ui.label}>Email address</Text><TextInput autoCapitalize="none" keyboardType="email-address" value={email} onChangeText={setEmail} style={ui.input} /></View>
        <View><Text style={ui.label}>Verification code</Text><TextInput keyboardType="number-pad" maxLength={6} value={code} onChangeText={setCode} placeholder="000000" placeholderTextColor={colors.muted} style={[ui.input, { letterSpacing: 8, fontSize: 21 }]} /></View>
        <Pressable onPress={verify} disabled={busy} style={[ui.button, busy && { opacity: 0.65 }]}><Text style={ui.buttonText}>{busy ? 'Verifying…' : 'Verify and continue'}</Text></Pressable>
        <Pressable onPress={resend} style={{ alignItems: 'center', padding: 8 }}><Text style={ui.link}>Send me another code</Text></Pressable>
      </View>
      <Link href="/login" style={[ui.subtitle, { textAlign: 'center', marginTop: 18 }]}>Back to sign in</Link>
    </View>
  </KeyboardAvoidingView>;
}
