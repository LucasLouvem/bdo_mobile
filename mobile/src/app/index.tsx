import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback } from 'react';

import { HomeScreen } from '../Home';

/** Por baixo de um link direto, o início recebe os parâmetros do link. Aqui não valem e saem do endereço. */
export default function Index() {
  const router = useRouter();
  const inherited = Object.keys(useLocalSearchParams()).join();
  useFocusEffect(
    useCallback(() => {
      if (!inherited) return;
      router.setParams(Object.fromEntries(inherited.split(',').map((name) => [name, undefined])));
    }, [inherited, router]),
  );
  return <HomeScreen />;
}
