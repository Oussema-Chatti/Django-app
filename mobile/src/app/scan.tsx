import { BarcodeSettings, CameraView, useCameraPermissions } from 'expo-camera';
import { router, useLocalSearchParams } from 'expo-router';
import { useRef, useState } from 'react';
import { ActivityIndicator, Linking, Platform, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Button, Notice } from '../components/controls';
import { ScreenHeader } from '../components/layout';
import { Text } from '../components/Text';
import { api, Receipt } from '../lib/api';
import { useI18n } from '../lib/i18n';
import { choosePhoto, receiptToBase64 } from '../lib/photo';
import { colors, ui } from '../lib/ui';

// Changing the scanner's settings restarts the camera on Android and cancels a photo
// being taken, so scanning stays on and onCode ignores codes while the app is busy.
const codeTypes: BarcodeSettings = { barcodeTypes: ['qr', 'pdf417', 'aztec', 'datamatrix', 'code128', 'ean13'] };

export default function ScanScreen() {
  const params = useLocalSearchParams<{ month?: string; year?: string }>();
  const { t } = useI18n(); const insets = useSafeAreaInsets();
  const [permission, requestPermission] = useCameraPermissions();
  const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  const camera = useRef<CameraView>(null);
  // The camera reports the same code many times a second.
  const working = useRef(false); const lastCode = useRef('');

  async function read(getReceipt: () => Promise<Receipt | null>, nothingFound: string) {
    if (working.current) return;
    working.current = true; setError('');
    try {
      const receipt = await getReceipt();
      if (!receipt) return;
      if (!receipt.amount) { setError(nothingFound); return; }
      router.dismissTo({ pathname: '/transaction', params: {
        month: params.month, year: params.year, scan: String(Date.now()), sure: receipt.sure ? 'yes' : 'no',
        amount: receipt.amount, date: receipt.date ?? '', note: receipt.merchant, category: receipt.category ? String(receipt.category) : '',
      } });
    } catch (e) { setError(e instanceof Error ? e.message : t('scan.error')); }
    finally { working.current = false; setBusy(false); }
  }
  function onCode(code: string) {
    if (working.current || code === lastCode.current) return;
    lastCode.current = code;
    void read(() => { setBusy(true); return api.readReceipt({ code }); }, t('scan.no.price'));
  }
  const takePhoto = () => read(async () => {
    setBusy(true);
    const photo = await camera.current?.takePictureAsync({ quality: 0.9 });
    return photo ? api.readReceipt({ image: await receiptToBase64(photo) }) : null;
  }, t('scan.no.total'));
  const pickPhoto = () => read(async () => {
    const photo = await choosePhoto({ crop: false });
    if (!photo) return null;
    setBusy(true);
    return api.readReceipt({ image: await receiptToBase64(photo) });
  }, t('scan.no.total'));

  const allowed = permission?.granted; const blocked = permission && !permission.granted && !permission.canAskAgain;
  return <View style={ui.page}>
    <ScreenHeader title={t('scan.title')} subtitle={t('scan.subtitle')} back />
    <ScrollView contentContainerStyle={{ flexGrow: 1, padding: 20, paddingBottom: insets.bottom + 20, gap: 12 }}>
      <View style={{ flex: 1, minHeight: 320, borderRadius: 20, overflow: 'hidden', backgroundColor: allowed ? colors.ink : colors.tint }}>
        {allowed ? <CameraView ref={camera} style={{ flex: 1 }} facing="back" barcodeScannerSettings={codeTypes} onBarcodeScanned={({ data }) => onCode(data)} />
          : permission ? <View style={{ flex: 1, justifyContent: 'center', padding: 24, gap: 16 }}>
            <Text style={[ui.body, { textAlign: 'center' }]}>{t(blocked ? 'scan.settings' : 'scan.permission')}</Text>
            {blocked && Platform.OS === 'web' ? null : <Button title={t(blocked ? 'profile.settings' : 'scan.allow')} variant="tonal" onPress={() => { if (blocked) void Linking.openSettings(); else void requestPermission(); }} />}
          </View> : null}
        {busy ? <View style={{ position: 'absolute', top: 0, bottom: 0, start: 0, end: 0, alignItems: 'center', justifyContent: 'center', gap: 12, backgroundColor: 'rgba(6, 60, 57, 0.85)' }}><ActivityIndicator size="large" color="#FFFFFF" /><Text accessibilityRole="alert" style={[ui.strong, { color: '#FFFFFF' }]}>{t('scan.reading')}</Text></View> : null}
      </View>
      {error ? <Notice>{error}</Notice> : <Text style={[ui.small, { textAlign: 'center' }]}>{t('scan.tip')}</Text>}
      {allowed ? <Button title={t('scan.photo')} onPress={takePhoto} disabled={busy} /> : null}
      <Button title={t('scan.gallery')} variant="tonal" onPress={pickPhoto} disabled={busy} />
    </ScrollView>
  </View>;
}
