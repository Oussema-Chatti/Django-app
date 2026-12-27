import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { translate } from './i18n';

const AVATAR_SIZE = 640;
const RECEIPT_WIDTH = 1500;

type Photo = { uri: string; width: number; height: number };

/** Let the user choose a photo. Returns null if they cancel. */
export async function choosePhoto({ crop }: { crop: boolean }) {
  const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsEditing: crop, aspect: [1, 1], quality: 1 });
  return result.canceled ? null : result.assets[0];
}

async function toBase64(photo: Photo, size: { width?: number; height?: number } | null) {
  const context = ImageManipulator.manipulate(photo.uri);
  if (size) context.resize(size);
  const image = await context.renderAsync();
  const { base64 } = await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.85, base64: true });
  if (!base64) throw new Error(translate('profile.photo.unreadable'));
  return base64.replace(/^data:[^,]*,/, '');
}

/** Shrink a profile photo before uploading it. The server crops it to a square. */
export const photoToBase64 = (photo: Photo) => toBase64(photo, photo.width < photo.height ? { width: AVATAR_SIZE } : { height: AVATAR_SIZE });

/** Keep a receipt large enough for its text to stay readable. */
export const receiptToBase64 = (photo: Photo) => toBase64(photo, photo.width > RECEIPT_WIDTH ? { width: RECEIPT_WIDTH } : null);
