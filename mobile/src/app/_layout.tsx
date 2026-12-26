import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { FocusStyle } from '../Document';
import { SearchForm } from '../SearchForm';
import { SessionProvider } from '../session';
import { styles } from '../styles';

// Em um link direto, o início fica por baixo: Voltar leva a ele.
export const unstable_settings = { anchor: 'index' };

export default function RootLayout() {
  return (
    <SessionProvider>
      <FocusStyle />
      <StatusBar style="light" />
      <SafeAreaView style={styles.screen}>
        <SearchForm />
        <View style={styles.screens}>
          <Stack
            screenOptions={{ headerShown: false, animation: 'none', contentStyle: styles.screen }}
          />
        </View>
      </SafeAreaView>
    </SessionProvider>
  );
}
