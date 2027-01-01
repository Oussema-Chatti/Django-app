import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Button, Field, Notice } from '../components/controls';
import { FormScreen } from '../components/layout';
import { Text } from '../components/Text';
import { api } from '../lib/api';
import { translate, useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function EditProfileScreen() {
  const { t } = useI18n();
  const [firstName, setFirstName] = useState(''); const [lastName, setLastName] = useState('');
  const [username, setUsername] = useState(''); const [email, setEmail] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false); const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    api.me().then((profile) => {
      setFirstName(profile.first_name); setLastName(profile.last_name);
      setUsername(profile.username); setEmail(profile.email); setLoaded(true);
    }).catch((e) => setError(e instanceof Error ? e.message : translate('profile.load.error')));
  }, []);

  async function save() {
    setBusy(true); setError('');
    try {
      await api.updateProfile({ first_name: firstName.trim(), last_name: lastName.trim(), username: username.trim() });
      if (router.canGoBack()) router.back(); else router.replace('/profile');
    } catch (e) { setError(e instanceof Error ? e.message : t('edit.error')); }
    finally { setBusy(false); }
  }

  return <FormScreen title={t('profile.edit')} subtitle={t('edit.subtitle')}>
    {error ? <Notice>{error}</Notice> : null}
    <Field label={t('edit.first')} autoComplete="given-name" maxLength={150} value={firstName} onChangeText={setFirstName} editable={loaded} placeholder={t('edit.optional')} />
    <Field label={t('edit.last')} autoComplete="family-name" maxLength={150} value={lastName} onChangeText={setLastName} editable={loaded} placeholder={t('edit.optional')} />
    <Field label={t('username')} autoCapitalize="none" autoCorrect={false} maxLength={150} value={username} onChangeText={setUsername} editable={loaded} />
    <Text style={ui.small}>{t('edit.note', { email: email || '…' })}</Text>
    <Button title={t(busy ? 'saving' : 'edit.save')} onPress={save} disabled={busy || !loaded || !username.trim()} />
  </FormScreen>;
}
