import { Redirect } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { hasSession } from '../lib/api';
import { colors } from '../lib/ui';

export default function Index() {
  const [destination, setDestination] = useState<'/login' | '/dashboard' | null>(null);
  useEffect(() => { hasSession().then((active) => setDestination(active ? '/dashboard' : '/login')); }, []);
  if (destination) return <Redirect href={destination} />;
  return <View style={{ flex: 1, justifyContent: 'center' }}><ActivityIndicator color={colors.primary} /></View>;
}
