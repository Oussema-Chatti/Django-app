import { useSyncExternalStore } from 'react';
import { Language, useI18n } from './i18n';

export type Currency = { code: string; name: string; symbol?: string; decimals: number };

// Keep this list the same as core/currencies.py.
export const currencies: Currency[] = [
  { code: 'USD', name: 'US dollar', symbol: '$', decimals: 2 },
  { code: 'EUR', name: 'Euro', symbol: '€', decimals: 2 },
  { code: 'GBP', name: 'British pound', symbol: '£', decimals: 2 },
  { code: 'TND', name: 'Tunisian dinar', decimals: 3 },
  { code: 'DZD', name: 'Algerian dinar', decimals: 2 },
  { code: 'LYD', name: 'Libyan dinar', decimals: 3 },
  { code: 'KWD', name: 'Kuwaiti dinar', decimals: 3 },
  { code: 'JOD', name: 'Jordanian dinar', decimals: 3 },
  { code: 'BHD', name: 'Bahraini dinar', decimals: 3 },
  { code: 'MAD', name: 'Moroccan dirham', decimals: 2 },
  { code: 'AED', name: 'UAE dirham', decimals: 2 },
  { code: 'SAR', name: 'Saudi riyal', decimals: 2 },
  { code: 'QAR', name: 'Qatari riyal', decimals: 2 },
  { code: 'EGP', name: 'Egyptian pound', decimals: 2 },
  { code: 'TRY', name: 'Turkish lira', decimals: 2 },
  { code: 'CHF', name: 'Swiss franc', decimals: 2 },
  { code: 'CAD', name: 'Canadian dollar', decimals: 2 },
];

// The account's currency comes from the server and is shared by every screen.
let current = currencies[0];
const listeners = new Set<() => void>();

export function setCurrency(code: string) {
  const next = currencies.find((item) => item.code === code) ?? currencies[0];
  if (next === current) return;
  current = next;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

function format(value: string | number, decimals: number, language: Language) {
  const amount = Number(value);
  const safe = Number.isFinite(amount) ? amount : 0;
  const [whole, fraction] = Math.abs(safe).toFixed(decimals).split('.');
  const [group, point] = language === 'fr' ? ['\u00a0', ','] : [',', '.'];
  const digits = whole.replace(/\B(?=(\d{3})+$)/g, group) + point + fraction;
  return { digits, sign: safe < 0 ? '-' : '' };
}

/** The account's currency, with formatters that follow it and the language. */
export function useCurrency() {
  const currency = useSyncExternalStore(subscribe, () => current, () => current);
  const { language, rtl } = useI18n();
  // In Arabic text, keep the sign, number and currency in their usual order.
  const isolate = (text: string) => (rtl ? `\u2066${text}\u2069` : text);
  return {
    currency,
    /** For example -$1,234.50, 12.500 TND or 1 234,50 €. */
    money: (value: string | number, plus: '' | '+' | '−' = '') => {
      const { digits, sign } = format(value, currency.decimals, language);
      const unit = currency.symbol ?? currency.code;
      const text = currency.symbol && language !== 'fr' ? unit + digits : `${digits}\u00a0${unit}`;
      return isolate(plus + sign + text);
    },
    /** Only the number, for tables that name the currency once. */
    plain: (value: string | number) => {
      const { digits, sign } = format(value, currency.decimals, language);
      return isolate(sign + digits);
    },
  };
}

/** Accept a comma as the decimal separator, as many phone keyboards offer. */
export function parseAmount(text: string) { return text.trim().replace(',', '.'); }
