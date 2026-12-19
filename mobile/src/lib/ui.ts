import { StyleSheet } from 'react-native';

export const colors = {
  ink: '#171b1b', muted: '#747b7c', green: '#328f8b', greenDark: '#247672',
  canvas: '#ffffff', white: '#ffffff', border: '#d8dddd', red: '#f0443e', purple: '#328f8b',
};

export const ui = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.canvas },
  content: { padding: 22, paddingTop: 30, paddingBottom: 44, gap: 18 },
  brand: { color: colors.ink, fontSize: 23, fontWeight: '800', letterSpacing: -0.4 },
  eyebrow: { color: colors.purple, fontSize: 12, fontWeight: '800', letterSpacing: 1.6 },
  title: { color: colors.ink, fontSize: 29, fontWeight: '800', letterSpacing: -0.7 },
  subtitle: { color: colors.muted, fontSize: 15, lineHeight: 22 },
  card: { backgroundColor: colors.white, borderRadius: 22, padding: 20, borderWidth: 1, borderColor: '#edf1f6' },
  label: { color: colors.ink, fontSize: 14, fontWeight: '700', marginBottom: 7 },
  input: { backgroundColor: colors.white, borderWidth: 1, borderColor: colors.border, borderRadius: 13, paddingHorizontal: 15, paddingVertical: 13, color: colors.ink, fontSize: 16 },
  button: { backgroundColor: colors.green, minHeight: 50, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 18 },
  buttonText: { color: colors.white, fontSize: 16, fontWeight: '800' },
  secondaryButton: { borderWidth: 1, borderColor: colors.border, minHeight: 48, borderRadius: 14, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 16 },
  secondaryText: { color: colors.ink, fontSize: 15, fontWeight: '700' },
  error: { color: colors.red, backgroundColor: '#fff0f2', borderRadius: 12, padding: 12, lineHeight: 20 },
  link: { color: colors.greenDark, fontWeight: '800' },
});

export function money(value: string | number) {
  const amount = Number(value);
  return `${Number.isFinite(amount) ? amount.toFixed(2) : '0.00'}`;
}
