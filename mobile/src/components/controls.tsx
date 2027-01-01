import { ReactNode } from 'react';
import { Pressable, TextInputProps, View } from 'react-native';
import { colors, fonts, ui } from '../lib/ui';
import { Text, TextInput } from './Text';

const variants = {
  primary: { backgroundColor: colors.primary, color: '#FFFFFF' },
  tonal: { backgroundColor: colors.secondary, color: colors.secondaryInk },
  danger: { backgroundColor: colors.dangerSoft, color: colors.dangerInk },
  dangerSolid: { backgroundColor: colors.danger, color: '#FFFFFF' },
  dangerText: { backgroundColor: 'transparent', color: colors.danger },
  text: { backgroundColor: 'transparent', color: colors.primary },
};

export function Button({ title, onPress, disabled = false, variant = 'primary' }: {
  title: string; onPress: () => void; disabled?: boolean; variant?: keyof typeof variants;
}) {
  const { backgroundColor, color } = variants[variant];
  return <Pressable accessibilityRole="button" onPress={onPress} disabled={disabled} style={({ pressed }) => ({
    minHeight: 48, borderRadius: 999, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 24,
    backgroundColor, opacity: disabled ? 0.6 : pressed ? 0.85 : 1,
  })}><Text style={{ color, fontFamily: fonts.semibold, fontSize: 15 }}>{title}</Text></Pressable>;
}

export function Field({ label, style, ...props }: TextInputProps & { label: string }) {
  return <View style={{ gap: 4 }}>
    <Text style={ui.label}>{label}</Text>
    <TextInput accessibilityLabel={label} placeholderTextColor="#6F7978" style={[ui.input, style]} {...props} />
  </View>;
}

export function Chip({ title, selected, onPress }: { title: string; selected: boolean; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ selected }} onPress={onPress} style={{
    borderRadius: 999, borderWidth: 1, paddingHorizontal: 14, paddingVertical: 10,
    borderColor: selected ? colors.primary : colors.line, backgroundColor: selected ? colors.secondary : colors.surface,
  }}><Text style={{ color: selected ? colors.secondaryInk : colors.ink, fontFamily: fonts.medium, fontSize: 14 }}>{title}</Text></Pressable>;
}

export function Notice({ children, tone = 'error' }: { children: ReactNode; tone?: 'error' | 'success' | 'warning' }) {
  const [background, color] = { error: [colors.dangerSoft, colors.dangerInk], success: [colors.successSoft, colors.successInk], warning: [colors.warningSoft, colors.warningInk] }[tone];
  return <View accessibilityRole="alert" style={{ borderRadius: 12, padding: 12, backgroundColor: background }}>
    <Text style={[ui.body, { color }]}>{children}</Text>
  </View>;
}

/** Colors for budget usage: normal, close to the limit, and over it. */
export function budgetTone(percentage: number) {
  if (percentage >= 100) return { bar: colors.danger, soft: colors.dangerSoft, ink: colors.dangerInk };
  if (percentage >= 75) return { bar: colors.warning, soft: colors.warningSoft, ink: colors.warningInk };
  return { bar: colors.primary, soft: colors.successSoft, ink: colors.successInk };
}

export function Pill({ children, percentage = 0 }: { children: ReactNode; percentage?: number }) {
  const tone = budgetTone(percentage);
  return <View style={{ borderRadius: 999, paddingHorizontal: 8, paddingVertical: 4, backgroundColor: tone.soft }}>
    <Text style={{ color: tone.ink, fontFamily: fonts.semibold, fontSize: 12, lineHeight: 16 }}>{children}</Text>
  </View>;
}

export function Meter({ percentage, color = colors.primary }: { percentage: number; color?: string }) {
  const width = Math.min(100, Math.max(0, percentage));
  return <View style={{ height: 8, borderRadius: 999, backgroundColor: colors.track, overflow: 'hidden' }}>
    <View style={{ width: `${width}%`, height: 8, borderRadius: 999, backgroundColor: color }} />
  </View>;
}
