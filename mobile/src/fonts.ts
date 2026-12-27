import { useFonts } from 'expo-font';
import { useEffect, useState } from 'react';
import { Platform } from 'react-native';

import { fonts } from './theme';

// A fonte vem com o app: a espera é curta. Se não vier, a do sistema serve.
const DEADLINE = 2000;

/** Verdadeiro quando já dá para mostrar as telas, com ou sem a fonte. */
export function useAppFonts(): boolean {
  const [loaded, error] = useFonts({
    [fonts.regular]: require('../assets/fonts/RedditSans-Regular.ttf'),
    [fonts.medium]: require('../assets/fonts/RedditSans-Medium.ttf'),
    [fonts.bold]: require('../assets/fonts/RedditSans-Bold.ttf'),
  });
  const [late, setLate] = useState(false);
  const waiting = !loaded && !error;
  useEffect(() => {
    if (!waiting) return;
    const timer = setTimeout(() => setLate(true), DEADLINE);
    return () => clearTimeout(timer);
  }, [waiting]);
  // O navegador troca a letra sozinho quando a fonte chega.
  return Platform.OS === 'web' || !waiting || late;
}
