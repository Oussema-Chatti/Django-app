import { useState } from 'react';
import { Modal, Pressable, View } from 'react-native';
import { useI18n } from '../lib/i18n';
import { colors, ui } from '../lib/ui';
import { Button, Notice } from './controls';
import { Icon } from './Icon';
import { Text } from './Text';

export function DeleteButton({ label, onPress }: { label: string; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} hitSlop={6} onPress={onPress} style={({ pressed }) => ({ width: 36, height: 36, marginEnd: -8, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: pressed ? colors.dangerSoft : 'transparent' })}>
    <Icon name="delete" size={20} color={colors.muted} />
  </Pressable>;
}

/** Ask before deleting. Mount it only while there is something to delete. */
export function ConfirmDelete({ title, item, note, onDelete, onClose }: {
  title: string; item: string; note: string; onDelete: () => Promise<void>; onClose: () => void;
}) {
  const { t, rtl } = useI18n();
  const [busy, setBusy] = useState(false); const [error, setError] = useState('');

  async function confirm() {
    setBusy(true); setError('');
    try { await onDelete(); onClose(); }
    catch (e) { setError(e instanceof Error ? e.message : t('delete.failed')); setBusy(false); }
  }

  // A modal is outside the app's root view, so it needs its own direction.
  return <Modal transparent statusBarTranslucent animationType="fade" onRequestClose={() => { if (!busy) onClose(); }}>
    <View style={{ flex: 1, justifyContent: 'center', padding: 24, backgroundColor: 'rgba(6, 60, 57, 0.6)', direction: rtl ? 'rtl' : 'ltr' }}>
      <View accessibilityViewIsModal style={[ui.card, { width: '100%', maxWidth: 420, alignSelf: 'center', gap: 16, padding: 24 }]}>
        <View style={{ gap: 4 }}>
          <Text accessibilityRole="header" style={ui.heading}>{title}</Text>
          <Text style={ui.strong}>{item}</Text>
          <Text style={ui.body}>{note}</Text>
        </View>
        {error ? <Notice>{error}</Notice> : null}
        <View style={{ gap: 8 }}>
          <Button title={t(busy ? 'delete.busy' : 'delete.action')} variant="dangerSolid" onPress={confirm} disabled={busy} />
          <Button title={t('cancel')} variant="text" onPress={onClose} disabled={busy} />
        </View>
      </View>
    </View>
  </Modal>;
}
