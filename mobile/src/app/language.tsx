import { router } from 'expo-router';
import { View } from 'react-native';
import { FormScreen, OptionRow } from '../components/layout';
import { languages, setLanguage, useI18n } from '../lib/i18n';
import { ui } from '../lib/ui';

export default function LanguageScreen() {
  const { language, t } = useI18n();
  return <FormScreen title={t('language.title')} subtitle={t('language.subtitle')}>
    <View style={[ui.card, { paddingVertical: 4 }]}>
      {languages.map((item, index) => <OptionRow key={item.code} first={!index} title={item.name} selected={item.code === language}
        onPress={() => { setLanguage(item.code); if (router.canGoBack()) router.back(); else router.replace('/'); }} />)}
    </View>
  </FormScreen>;
}
