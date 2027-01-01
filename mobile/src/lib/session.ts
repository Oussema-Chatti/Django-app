import { router } from 'expo-router';
import { clearTokens } from './api';

/** Forget the session and close every signed-in screen. */
export async function endSession() {
  await clearTokens();
  if (router.canDismiss()) router.dismissAll();
  router.replace('/login');
}
