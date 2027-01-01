import { IBMPlexSansArabic_400Regular } from '@expo-google-fonts/ibm-plex-sans-arabic/400Regular';
import { IBMPlexSansArabic_500Medium } from '@expo-google-fonts/ibm-plex-sans-arabic/500Medium';
import { IBMPlexSansArabic_600SemiBold } from '@expo-google-fonts/ibm-plex-sans-arabic/600SemiBold';
import { IBMPlexSansArabic_700Bold } from '@expo-google-fonts/ibm-plex-sans-arabic/700Bold';
import { Platform, StyleProp, StyleSheet, Text as NativeText, TextInput as NativeTextInput, TextInputProps, TextProps, TextStyle } from 'react-native';
import { useI18n } from '../lib/i18n';
import { fonts } from '../lib/ui';

export const arabicFontFiles = { IBMPlexSansArabic_400Regular, IBMPlexSansArabic_500Medium, IBMPlexSansArabic_600SemiBold, IBMPlexSansArabic_700Bold };

// The Latin fonts have no Arabic letters.
const arabicFonts: Record<string, keyof typeof arabicFontFiles> = {
  [fonts.body]: 'IBMPlexSansArabic_400Regular', [fonts.medium]: 'IBMPlexSansArabic_500Medium', [fonts.semibold]: 'IBMPlexSansArabic_600SemiBold',
  [fonts.headline]: 'IBMPlexSansArabic_600SemiBold', [fonts.display]: 'IBMPlexSansArabic_700Bold',
};

function arabic(style: StyleProp<TextStyle>): TextStyle {
  const flat = StyleSheet.flatten(style) ?? {};
  // Spacing between letters would break the joined Arabic script.
  return { ...flat, letterSpacing: 0, fontFamily: flat.fontFamily ? arabicFonts[flat.fontFamily] ?? flat.fontFamily : undefined };
}

// iOS and Android swap left and right inside a right-to-left layout; browsers do not.
const swaps = Platform.OS !== 'web';

/** React Native's Text, with an Arabic font and alignment when needed. */
export function Text({ style, ...props }: TextProps) {
  const { rtl } = useI18n();
  if (!rtl) return <NativeText style={style} {...props} />;
  const adapted = arabic(style);
  const align = swaps ? adapted.textAlign ?? 'left' : adapted.textAlign === 'right' ? 'left' : adapted.textAlign ?? 'right';
  return <NativeText style={[adapted, { textAlign: align }]} {...props} />;
}

export function TextInput({ style, ...props }: TextInputProps) {
  const { rtl } = useI18n();
  return <NativeTextInput style={rtl ? [{ textAlign: 'right' }, arabic(style)] : style} {...props} />;
}
