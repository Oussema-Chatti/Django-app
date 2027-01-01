import { SymbolView, SymbolViewProps } from 'expo-symbols';
import { View } from 'react-native';
import { useI18n } from '../lib/i18n';
import { colors } from '../lib/ui';

type SymbolNames = Exclude<SymbolViewProps['name'], string>;

// SF Symbols on iOS, Material Symbols on Android and web.
const symbols = {
  home: { ios: 'house.fill', android: 'home', web: 'home' },
  stats: { ios: 'chart.bar.fill', android: 'bar_chart', web: 'bar_chart' },
  budgets: { ios: 'flag.fill', android: 'flag', web: 'flag' },
  profile: { ios: 'person.fill', android: 'person', web: 'person' },
  add: { ios: 'plus', android: 'add', web: 'add' },
  back: { ios: 'chevron.left', android: 'chevron_left', web: 'chevron_left' },
  next: { ios: 'chevron.right', android: 'chevron_right', web: 'chevron_right' },
  income: { ios: 'arrow.down', android: 'arrow_downward', web: 'arrow_downward' },
  expense: { ios: 'arrow.up', android: 'arrow_upward', web: 'arrow_upward' },
  savings: { ios: 'dollarsign.circle.fill', android: 'savings', web: 'savings' },
  lock: { ios: 'lock.fill', android: 'lock', web: 'lock' },
  edit: { ios: 'pencil', android: 'edit', web: 'edit' },
  camera: { ios: 'camera.fill', android: 'photo_camera', web: 'photo_camera' },
  email: { ios: 'envelope.fill', android: 'mail', web: 'mail' },
  calendar: { ios: 'calendar', android: 'calendar_month', web: 'calendar_month' },
  language: { ios: 'globe', android: 'language', web: 'language' },
  delete: { ios: 'trash', android: 'delete', web: 'delete' },
  sheet: { ios: 'calendar', android: 'event_repeat', web: 'event_repeat' },
  scan: { ios: 'qrcode.viewfinder', android: 'qr_code_scanner', web: 'qr_code_scanner' },
  check: { ios: 'checkmark', android: 'check', web: 'check' },
  currency: { ios: 'coloncurrencysign.circle.fill', android: 'currency_exchange', web: 'currency_exchange' },
  work: { ios: 'briefcase.fill', android: 'work', web: 'work' },
  payments: { ios: 'banknote.fill', android: 'payments', web: 'payments' },
  housing: { ios: 'building.2.fill', android: 'apartment', web: 'apartment' },
  food: { ios: 'fork.knife', android: 'restaurant', web: 'restaurant' },
  transport: { ios: 'car.fill', android: 'directions_car', web: 'directions_car' },
  utilities: { ios: 'bolt.fill', android: 'bolt', web: 'bolt' },
  health: { ios: 'heart.fill', android: 'favorite', web: 'favorite' },
  shopping: { ios: 'bag.fill', android: 'shopping_bag', web: 'shopping_bag' },
  receipt: { ios: 'doc.text.fill', android: 'receipt_long', web: 'receipt_long' },
  tag: { ios: 'tag.fill', android: 'sell', web: 'sell' },
} satisfies Record<string, SymbolNames>;

export type IconName = keyof typeof symbols;

const categoryIcons: Record<string, IconName> = {
  Salary: 'work', 'Other income': 'payments', Housing: 'housing', Food: 'food', Transport: 'transport',
  Utilities: 'utilities', Health: 'health', Shopping: 'shopping', 'Other expense': 'receipt',
};

export function Icon({ name, size = 20, color = colors.ink }: { name: IconName; size?: number; color?: string }) {
  const { rtl } = useI18n();
  const mirrored = rtl && (name === 'back' || name === 'next');
  return <SymbolView name={symbols[name]} size={size} tintColor={color} style={mirrored ? { transform: [{ scaleX: -1 }] } : undefined} />;
}

export function CategoryTile({ category, income = false, size = 44 }: { category: string; income?: boolean; size?: number }) {
  return <View style={{ width: size, height: size, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: income ? colors.successSoft : colors.tint }}>
    <Icon name={categoryIcons[category] ?? 'tag'} color={income ? colors.successInk : colors.primary} />
  </View>;
}
