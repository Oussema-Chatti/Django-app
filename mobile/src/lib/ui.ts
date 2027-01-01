import { StyleSheet } from 'react-native';

export const colors = {
  primary: '#066560', brand: '#2F7E79', brandSoft: '#E1FFFB',
  secondary: '#C8E6E2', secondaryInk: '#1A3533',
  success: '#177B4C', successSoft: '#E2F5EB', successInk: '#0B452A',
  warning: '#C8643C', warningSoft: '#FFDBCD', warningInk: '#53220B',
  danger: '#BA1A1A', dangerSoft: '#FFDAD6', dangerInk: '#93000A',
  surface: '#FFFFFF', tint: '#F1F4F3', track: '#E0E3E2', line: '#BEC9C7',
  ink: '#181C1C', muted: '#3F4948',
};

// Each weight is its own font file, so set fontFamily and never fontWeight.
export const fonts = {
  body: 'InstrumentSans_400Regular',
  medium: 'InstrumentSans_500Medium',
  semibold: 'InstrumentSans_600SemiBold',
  headline: 'WixMadeforDisplay_600SemiBold',
  display: 'WixMadeforDisplay_700Bold',
};

export const ui = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.surface },
  title: { color: colors.ink, fontFamily: fonts.display, fontSize: 28, lineHeight: 34, letterSpacing: -0.3 },
  heading: { color: colors.ink, fontFamily: fonts.headline, fontSize: 18, lineHeight: 24 },
  strong: { color: colors.ink, fontFamily: fonts.semibold, fontSize: 16, lineHeight: 22 },
  body: { color: colors.muted, fontFamily: fonts.body, fontSize: 14, lineHeight: 20 },
  small: { color: colors.muted, fontFamily: fonts.body, fontSize: 12, lineHeight: 16 },
  label: { color: colors.muted, fontFamily: fonts.semibold, fontSize: 13, lineHeight: 18 },
  link: { color: colors.primary, fontFamily: fonts.semibold, fontSize: 14 },
  card: { backgroundColor: colors.surface, borderRadius: 16, borderWidth: 1, borderColor: colors.line, padding: 16 },
  panel: { backgroundColor: colors.tint, borderRadius: 16, padding: 16 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  input: {
    backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: 12,
    paddingHorizontal: 12, paddingVertical: 12, color: colors.ink, fontFamily: fonts.body, fontSize: 16,
  },
});
