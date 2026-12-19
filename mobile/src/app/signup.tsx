import { Link, router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { api } from '../lib/api';
import { colors, ui } from '../lib/ui';

export default function SignupScreen() {
  const [username, setUsername] = useState(''); const [email, setEmail] = useState('');
  const [password, setPassword] = useState(''); const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  async function submit() {
    setBusy(true); setError('');
    try { await api.signup({ username: username.trim(), email: email.trim(), password, password_confirm: confirmation }); router.push({ pathname: '/verify', params: { email: email.trim() } }); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not create the account.'); }
    finally { setBusy(false); }
  }
  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <ScrollView contentContainerStyle={[ui.content, { flexGrow: 1, justifyContent: 'center' }]} keyboardShouldPersistTaps="handled">
      <View style={{ gap: 8, marginBottom: 18 }}><Text style={ui.brand}>◈ Fintrack</Text><Text style={ui.eyebrow}>A FRESH START</Text><Text style={ui.title}>Create your account</Text><Text style={ui.subtitle}>Your finance dashboard is only a few steps away.</Text></View>
      <View style={[ui.card, { gap: 14 }]}>
        {error ? <Text style={ui.error}>{error}</Text> : null}
        <View><Text style={ui.label}>Username</Text><TextInput autoCapitalize="none" value={username} onChangeText={setUsername} placeholder="Choose a username" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <View><Text style={ui.label}>Email</Text><TextInput autoCapitalize="none" keyboardType="email-address" value={email} onChangeText={setEmail} placeholder="you@example.com" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <View><Text style={ui.label}>Password</Text><TextInput secureTextEntry value={password} onChangeText={setPassword} placeholder="Create a password" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <View><Text style={ui.label}>Confirm password</Text><TextInput secureTextEntry value={confirmation} onChangeText={setConfirmation} placeholder="Enter it again" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <Pressable onPress={submit} disabled={busy} style={[ui.button, busy && { opacity: 0.65 }]}><Text style={ui.buttonText}>{busy ? 'Creating account…' : 'Create account'}</Text></Pressable>
      </View>
      <Text style={[ui.subtitle, { textAlign: 'center', marginTop: 18 }]}>Already registered? <Link href="/login" style={ui.link}>Sign in</Link></Text>
    </ScrollView>
  </KeyboardAvoidingView>;
}
