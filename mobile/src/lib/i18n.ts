import * as SecureStore from 'expo-secure-store';
import { useSyncExternalStore } from 'react';
import { Platform } from 'react-native';
import { ar, categoryNames, currencyNames, decimalsMessage, en, fr, Key, months, serverMessages, shortMonths } from './translations';

export const languages = [
  { code: 'en', name: 'English' },
  { code: 'fr', name: 'Français' },
  { code: 'ar', name: 'العربية' },
] as const;
export type Language = (typeof languages)[number]['code'];

const STORAGE_KEY = 'fintrack.language';
const texts = { en, fr, ar };

function known(value: string | null | undefined) {
  return languages.find((item) => item.code === value?.slice(0, 2).toLowerCase())?.code;
}

/** The saved choice, or else the phone's own language. */
function firstLanguage(): Language {
  try {
    const saved = Platform.OS === 'web' ? localStorage.getItem(STORAGE_KEY) : SecureStore.getItem(STORAGE_KEY);
    return known(saved) ?? known(Intl.DateTimeFormat().resolvedOptions().locale) ?? 'en';
  } catch { return 'en'; }
}

let current = firstLanguage();
const listeners = new Set<() => void>();

export const getLanguage = () => current;

export function setLanguage(language: Language) {
  try {
    if (Platform.OS === 'web') localStorage.setItem(STORAGE_KEY, language); else SecureStore.setItem(STORAGE_KEY, language);
  } catch { /* The choice still applies until the app closes. */ }
  current = language;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

type Values = Record<string, string | number>;
const fill = (text: string, values: Values = {}) => text.replace(/\{(\w+)\}/g, (match, name) => String(values[name] ?? match));

/** Translate outside a component. Inside one, use useI18n so that it re-renders. */
export function translate(key: Key, values?: Values) { return fill(texts[current][key], values); }

/** Translate a message written by the server, or return it unchanged. */
export function translateServer(message: string) {
  if (current === 'en') return message;
  const decimals = message.match(/^Use at most (\d) decimal places for (\w+)\.$/);
  if (decimals) return fill(decimalsMessage[current], { count: decimals[1], code: decimals[2] });
  return serverMessages[message]?.[current] ?? message;
}

export function useI18n() {
  const language = useSyncExternalStore(subscribe, getLanguage, getLanguage);
  return {
    language,
    rtl: language === 'ar',
    t: translate,
    /** Month names take a number from 1 to 12. */
    month: (month: number) => months[language][month - 1],
    shortMonth: (month: number) => shortMonths[language][month - 1],
    category: (name: string) => (language === 'en' ? name : categoryNames[name]?.[language] ?? name),
    currencyName: (item: { code: string; name: string }) => (language === 'en' ? item.name : currencyNames[item.code]?.[language] ?? item.name),
  };
}
