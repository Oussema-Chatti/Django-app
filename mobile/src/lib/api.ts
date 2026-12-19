import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

// Android emulator -> Windows host. For a physical phone, replace this with
// your computer's LAN address, for example http://192.168.1.20:8000.
export const API_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://10.0.2.2:8000';

const ACCESS_KEY = 'fintrack.access';
const REFRESH_KEY = 'fintrack.refresh';
let refreshInFlight: Promise<string | null> | null = null;

export type Category = { id: number; name: string; type: 'INCOME' | 'EXPENSE' };
export type Transaction = {
  id: number; category: number; category_name: string; category_type: 'INCOME' | 'EXPENSE';
  amount: string; date: string; description: string;
};
export type Dashboard = {
  month: number; year: number;
  totals: { income: string; expenses: string; net_balance: string };
  spending_by_category: { category_id: number; category: string; total: string }[];
  budgets: { category: string; spent: string; limit: string; percentage: number }[];
};
export type UserProfile = { id: number; username: string; email: string };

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

async function fetchWithTimeout(url: string, options: RequestInit = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } catch {
    if (controller.signal.aborted) {
      throw new Error(`Fintrack could not reach the server at ${API_URL}. Check that the backend is running and your phone and PC share Wi-Fi.`);
    }
    throw new Error(`Network error while contacting Fintrack at ${API_URL}. Check the server address and your connection.`);
  } finally {
    clearTimeout(timeout);
  }
}

async function request<T>(path: string, options: RequestInit = {}, authenticated = false): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');

  if (authenticated) {
    const access = await getToken(ACCESS_KEY);
    if (access) headers.set('Authorization', `Bearer ${access}`);
  }

  let response = await fetchWithTimeout(`${API_URL}${path}`, { ...options, headers });
  if (authenticated && response.status === 401) {
    if (!refreshInFlight) {
      refreshInFlight = (async () => {
        const refresh = await getToken(REFRESH_KEY);
        if (!refresh) return null;
        const refreshed = await fetchWithTimeout(`${API_URL}/api/v1/auth/token/refresh/`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh }),
        });
        if (!refreshed.ok) { await clearTokens(); return null; }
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
    const detail = body.detail ?? Object.values(body).flat().join(' ') ?? `Request failed (${response.status})`;
    throw new Error(String(detail));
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

export const api = {
  signup: (data: { username: string; email: string; password: string; password_confirm: string }) =>
    request<{ detail: string; email: string }>('/api/v1/auth/signup/', { method: 'POST', body: JSON.stringify(data) }),
  verifyEmail: (email: string, code: string) =>
    request<Tokens>('/api/v1/auth/verify-email/', { method: 'POST', body: JSON.stringify({ email, code }) }),
  resendOtp: (email: string) =>
    request<{ detail: string }>('/api/v1/auth/resend-otp/', { method: 'POST', body: JSON.stringify({ email }) }),
  login: (username: string, password: string) =>
    request<Tokens>('/api/v1/auth/token/', { method: 'POST', body: JSON.stringify({ username, password }) }),
  me: () => request<UserProfile>('/api/v1/me/', {}, true),
  dashboard: (month: number, year: number) =>
    request<Dashboard>(`/api/v1/dashboard/?month=${month}&year=${year}`, {}, true),
  categories: () => request<Category[]>('/api/v1/categories/', {}, true),
  transactions: (month: number, year: number) =>
    request<Transaction[]>(`/api/v1/transactions/?month=${month}&year=${year}`, {}, true),
  createTransaction: (data: { category: number; amount: string; date: string; description: string }) =>
    request<Transaction>('/api/v1/transactions/', { method: 'POST', body: JSON.stringify(data) }, true),
  createBudget: (data: { category: number; monthly_limit: string; month: string }) =>
    request<{ id: number }>('/api/v1/budgets/', { method: 'POST', body: JSON.stringify(data) }, true),
  deleteTransaction: (id: number) =>
    request<void>(`/api/v1/transactions/${id}/`, { method: 'DELETE' }, true),
};
