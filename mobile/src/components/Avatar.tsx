import { Image, View } from 'react-native';
import { UserProfile } from '../lib/api';
import { colors, fonts } from '../lib/ui';
import { Text } from './Text';

/** The user's photo, or their initial when they have not added one. */
export function Avatar({ profile, size }: { profile: UserProfile | null; size: number }) {
  const shape = { width: size, height: size, borderRadius: size / 2, backgroundColor: colors.secondary };
  if (profile?.avatar) return <Image source={{ uri: profile.avatar }} accessibilityIgnoresInvertColors style={shape} />;
  const initial = (profile?.first_name || profile?.username || 'F').slice(0, 1).toUpperCase();
  return <View style={[shape, { alignItems: 'center', justifyContent: 'center' }]}>
    <Text style={{ color: colors.secondaryInk, fontFamily: fonts.display, fontSize: size * 0.4 }}>{initial}</Text>
  </View>;
}
