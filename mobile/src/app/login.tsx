import { Link, router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, Text, TextInput, View } from 'react-native';
import { api, saveTokens } from '../lib/api';
import { colors, ui } from '../lib/ui';

export default function LoginScreen() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true); setError('');
    try { const tokens = await api.login(username.trim(), password); await saveTokens(tokens); router.replace('/dashboard'); }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not sign in.'); }
    finally { setBusy(false); }
  }

  return <KeyboardAvoidingView style={ui.page} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <View style={[ui.content, { flex: 1, justifyContent: 'center' }]}>
      <View style={{ gap: 8, marginBottom: 18 }}>
        <Text style={ui.brand}>◈ Fintrack</Text>
        <Text style={ui.eyebrow}>YOUR MONEY, IN FOCUS</Text>
        <Text style={ui.title}>Welcome back</Text>
        <Text style={ui.subtitle}>Sign in to see your monthly finances.</Text>
      </View>
      <View style={[ui.card, { gap: 15 }]}>
        {error ? <Text style={ui.error}>{error}</Text> : null}
        <View><Text style={ui.label}>Username</Text><TextInput autoCapitalize="none" autoCorrect={false} value={username} onChangeText={setUsername} placeholder="Your username" placeholderTextColor={colors.muted} style={ui.input} /></View>
        <View><Text style={ui.label}>Password</Text><TextInput secureTextEntry value={password} onChangeText={setPassword} placeholder="Your password" placeholderTextColor={colors.muted} style={ui.input} onSubmitEditing={submit} /></View>
        <Pressable onPress={submit} disabled={busy} style={[ui.button, busy && { opacity: 0.65 }]}><Text style={ui.buttonText}>{busy ? 'Signing in…' : 'Sign in'}</Text></Pressable>
      </View>
      <Text style={[ui.subtitle, { textAlign: 'center', marginTop: 18 }]}>New to Fintrack? <Link href="/signup" style={ui.link}>Create an account</Link></Text>
    </View>
  </KeyboardAvoidingView>;
}
