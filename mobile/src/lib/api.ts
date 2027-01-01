import Constants from 'expo-constants';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { setCurrency } from './currency';
import { getLanguage, translate, translateServer } from './i18n';

// In development, use the Expo dev server the app was loaded from. It forwards
// /api requests to Django (see metro.config.js), so no address is configured.
function devServerUrl() {
  if (!__DEV__) return undefined;
  if (Platform.OS === 'web') return typeof location === 'undefined' ? undefined : location.origin;
  const host = Constants.expoConfig?.hostUri?.split('/')[0];
  if (!host) return undefined;
  return host.includes('.exp.direct') ? `https://${host.split(':')[0]}` : `http://${host}`;
}

// Set EXPO_PUBLIC_API_BASE_URL for release builds, which have no dev server.
export const API_URL = process.env.EXPO_PUBLIC_API_BASE_URL || devServerUrl() || 'http://10.0.2.2:8000';

const ACCESS_KEY = 'fintrack.access';
const REFRESH_KEY = 'fintrack.refresh';
let refreshInFlight: Promise<string | null> | null = null;
let sessionExpired = () => {};

/** Set what happens when the server no longer accepts the saved session. */
export function onSessionExpired(handler: () => void) { sessionExpired = handler; }

export type Category = { id: number; name: string; type: 'INCOME' | 'EXPENSE'; custom: boolean };
export type Transaction = {
  id: number; category: number; category_name: string; category_type: 'INCOME' | 'EXPENSE';
  amount: string; date: string; description: string;
};
export type Dashboard = {
  month: number; year: number; currency: string;
  totals: { income: string; expenses: string; net_balance: string };
  spending_by_category: { category_id: number; category: string; total: string }[];
  // Limits from the monthly sheet have no id.
  budgets: { id: number | null; category: string; spent: string; limit: string; percentage: number }[];
};
/** Planned spending per category, repeated every month. */
export type Sheet = { saved: boolean; items: { category: number; name: string; custom: boolean; amount: string | null }[] };
/** What the server could read from a receipt. */
export type Receipt = { amount: string | null; date: string | null; merchant: string; category: number | null; sure: boolean };
export type Statistics = {
  currency: string;
  months: { year: number; month: number; income: string; expenses: string; net: string }[];
  categories: { category_id: number; category: string; monthly: string[]; total: string }[];
};
export type UserProfile = {
  id: number; username: string; email: string; first_name: string; last_name: string;
  date_joined: string; avatar: string | null; currency: string;
};

type Tokens = { access: string; refresh: string };

// SecureStore is for iOS/Android. The browser build uses localStorage so the
// same learning app can run in Expo's web preview.
async function getToken(key: string) {
  if (Platform.OS === 'web') return typeof localStorage === 'undefined' ? null : localStorage.getItem(key);
  return SecureStore.getItemAsync(key);
}
async function setToken(key: string, value: string) {
  if (Platform.OS === 'web') { if (typeof localStorage !== 'undefined') localStorage.setItem(key, value); return; }
  await SecureStore.setItemAsync(key, value);
}
async function removeToken(key: string) {
  if (Platform.OS === 'web') { if (typeof localStorage !== 'undefined') localStorage.removeItem(key); return; }
  await SecureStore.deleteItemAsync(key);
}

type RequestOptions = RequestInit & { timeout?: number };

async function fetchWithTimeout(url: string, { timeout: limit = 12000, ...options }: RequestOptions = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), limit);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } catch {
    if (controller.signal.aborted) {
      throw new Error(translate('error.unreachable', { url: API_URL }));
    }
    throw new Error(translate('error.network', { url: API_URL }));
  } finally {
    clearTimeout(timeout);
  }
}

async function request<T>(path: string, options: RequestOptions = {}, authenticated = false): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');

  headers.set('Accept-Language', getLanguage());
  if (authenticated) {
    const access = await getToken(ACCESS_KEY);
    if (access) headers.set('Authorization', `Bearer ${access}`);
  }

  let response = await fetchWithTimeout(`${API_URL}${path}`, { ...options, headers });
  if (authenticated && response.status === 401) {
    if (!refreshInFlight) {
      refreshInFlight = (async () => {
        const refresh = await getToken(REFRESH_KEY);
        if (!refresh) { sessionExpired(); return null; }
        const refreshed = await fetchWithTimeout(`${API_URL}/api/v1/auth/token/refresh/`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh }),
        });
        if (refreshed.status === 401) { await clearTokens(); sessionExpired(); return null; }
        if (!refreshed.ok) throw new Error(translate('error.trouble'));
        const tokens = await refreshed.json() as Tokens;
        await saveTokens(tokens);
        return tokens.access;
      })().finally(() => { refreshInFlight = null; });
    }
    const access = await refreshInFlight;
    if (access) {
      headers.set('Authorization', `Bearer ${access}`);
      response = await fetchWithTimeout(`${API_URL}${path}`, { ...options, headers });
    }
  }

  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const messages = Object.values(body.detail ? { detail: body.detail } : body).flat().map((item) => translateServer(String(item)));
    throw new Error(messages.join(' ') || translate('error.request', { status: response.status }));
  }
  return body as T;
}

export async function saveTokens(tokens: Tokens) {
  await setToken(ACCESS_KEY, tokens.access);
  await setToken(REFRESH_KEY, tokens.refresh);
}
export async function clearTokens() {
  await removeToken(ACCESS_KEY);
  await removeToken(REFRESH_KEY);
}
export async function hasSession() { return Boolean(await getToken(REFRESH_KEY)); }

/** Keep the shared currency in step with every response that names it. */
async function withCurrency<T extends { currency: string }>(response: Promise<T>) {
  const body = await response;
  setCurrency(body.currency);
  return body;
}

export const api = {
  signup: (data: { username: string; email: string; password: string; password_confirm: string }) =>
    request<{ detail: string; email: string }>('/api/v1/auth/signup/', { method: 'POST', body: JSON.stringify(data) }),
  verifyEmail: (email: string, code: string) =>
    request<Tokens>('/api/v1/auth/verify-email/', { method: 'POST', body: JSON.stringify({ email, code }) }),
  resendOtp: (email: string) =>
    request<{ detail: string }>('/api/v1/auth/resend-otp/', { method: 'POST', body: JSON.stringify({ email }) }),
  login: (username: string, password: string) =>
    request<Tokens>('/api/v1/auth/token/', { method: 'POST', body: JSON.stringify({ username, password }) }),
  me: () => withCurrency(request<UserProfile>('/api/v1/me/', {}, true)),
  updateProfile: (data: { username?: string; first_name?: string; last_name?: string; currency?: string }) =>
    withCurrency(request<UserProfile>('/api/v1/me/', { method: 'PATCH', body: JSON.stringify(data) }, true)),
  setAvatar: (image: string) =>
    request<UserProfile>('/api/v1/me/avatar/', { method: 'PUT', body: JSON.stringify({ image }) }, true),
  removeAvatar: () => request<UserProfile>('/api/v1/me/avatar/', { method: 'DELETE' }, true),
  changePassword: (data: { current_password: string; new_password: string; new_password_confirm: string }) =>
    request<Tokens>('/api/v1/me/password/', { method: 'POST', body: JSON.stringify(data) }, true),
  deleteAccount: (current_password: string) =>
    request<{ detail: string }>('/api/v1/me/delete/', { method: 'POST', body: JSON.stringify({ current_password }) }, true),
  dashboard: (month: number, year: number) =>
    withCurrency(request<Dashboard>(`/api/v1/dashboard/?month=${month}&year=${year}`, {}, true)),
  statistics: (months: number, month: number, year: number) =>
    withCurrency(request<Statistics>(`/api/v1/statistics/?months=${months}&month=${month}&year=${year}`, {}, true)),
  categories: () => request<Category[]>('/api/v1/categories/', {}, true),
  createCategory: (data: { name: string; type: Category['type'] }) =>
    request<Category>('/api/v1/categories/', { method: 'POST', body: JSON.stringify(data) }, true),
  deleteCategory: (id: number) =>
    request<void>(`/api/v1/categories/${id}/`, { method: 'DELETE' }, true),
  transactions: (month: number, year: number) =>
    request<Transaction[]>(`/api/v1/transactions/?month=${month}&year=${year}`, {}, true),
  // Reading a photo takes the server longer than other requests.
  readReceipt: (data: { code: string } | { image: string }) =>
    request<Receipt>('/api/v1/receipts/read/', { method: 'POST', body: JSON.stringify(data), timeout: 40000 }, true),
  createTransaction: (data: { category: number; amount: string; date: string; description: string }) =>
    request<Transaction>('/api/v1/transactions/', { method: 'POST', body: JSON.stringify(data) }, true),
  createBudget: (data: { category: number; monthly_limit: string; month: string }) =>
    request<{ id: number }>('/api/v1/budgets/', { method: 'POST', body: JSON.stringify(data) }, true),
  sheet: () => request<Sheet>('/api/v1/sheet/', {}, true),
  saveSheet: (items: { category: number; amount: string | null }[]) =>
    request<Sheet>('/api/v1/sheet/', { method: 'PUT', body: JSON.stringify({ items }) }, true),
  deleteBudget: (id: number) =>
    request<void>(`/api/v1/budgets/${id}/`, { method: 'DELETE' }, true),
  deleteTransaction: (id: number) =>
    request<void>(`/api/v1/transactions/${id}/`, { method: 'DELETE' }, true),
};
