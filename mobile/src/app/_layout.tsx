import { InstrumentSans_400Regular } from '@expo-google-fonts/instrument-sans/400Regular';
import { InstrumentSans_500Medium } from '@expo-google-fonts/instrument-sans/500Medium';
import { InstrumentSans_600SemiBold } from '@expo-google-fonts/instrument-sans/600SemiBold';
import { WixMadeforDisplay_600SemiBold } from '@expo-google-fonts/wix-madefor-display/600SemiBold';
import { WixMadeforDisplay_700Bold } from '@expo-google-fonts/wix-madefor-display/700Bold';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { View } from 'react-native';
import { arabicFontFiles } from '../components/Text';
import { onSessionExpired } from '../lib/api';
import { useI18n } from '../lib/i18n';
import { endSession } from '../lib/session';
import { colors } from '../lib/ui';

export default function RootLayout() {
  const [loaded, error] = useFonts({
    InstrumentSans_400Regular, InstrumentSans_500Medium, InstrumentSans_600SemiBold,
    WixMadeforDisplay_600SemiBold, WixMadeforDisplay_700Bold, ...arabicFontFiles,
  });
  const { rtl } = useI18n();
  useEffect(() => onSessionExpired(() => { endSession(); }), []);
  // If the fonts fail to load, continue with the system font.
  if (!loaded && !error) return null;
  return <View style={{ flex: 1, direction: rtl ? 'rtl' : 'ltr' }}>
    <StatusBar style="light" />
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.surface } }} />
  </View>;
}
