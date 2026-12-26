import { useNavigationContainerRef, useRouter } from 'expo-router';
import { CommonActions, type NavigationState } from 'expo-router/react-navigation';
import { Keyboard, Platform } from 'react-native';

import { categoryAddress, itemAddress, searchAddress } from './addresses';
import type { SearchItem } from './market';
import { useSession } from './session';

const SEARCH = 'busca';

/** Os caminhos entre as telas. */
export function useNavigate() {
  const router = useRouter();
  const container = useNavigationContainerRef();
  const { remember, setQuery } = useSession();

  /** As telas empilhadas, da primeira à atual. */
  function stack() {
    const root = container.current?.getRootState();
    return root?.routes[root.index]?.state;
  }

  function goBack() {
    // Em um link direto não há tela anterior: volta ao início.
    if (router.canGoBack()) router.back();
    else router.replace('/');
  }

  function goHome() {
    router.dismissTo('/');
  }

  function openItem(item: SearchItem) {
    Keyboard.dismiss();
    remember(item);
    router.push(itemAddress(item));
  }

  function openSearch(name: string) {
    Keyboard.dismiss();
    if (Platform.OS === 'web') {
      const current = stack()?.routes.at(-1);
      const again = current?.name === SEARCH && (current.params as { q?: string })?.q === name;
      // Repetir a busca consulta de novo, sem criar outra entrada no histórico.
      if (again) router.replace(searchAddress(name));
      else router.push(searchAddress(name));
      return;
    }
    // No aparelho, uma busca nova fecha as fichas e a busca anterior.
    if (router.canDismiss()) router.dismissAll();
    router.push(searchAddress(name));
  }

  /** Fecha a busca aberta. Uma ficha por cima dela continua aberta. */
  function closeSearch() {
    setQuery('');
    const state = stack();
    if (!state) return;
    const screens = state.routes.slice(0, (state.index ?? 0) + 1);
    const below = screens.findLastIndex(({ name }) => name !== SEARCH);
    if (below === -1) router.replace('/');
    else if (below < screens.length - 1) router.dismiss(screens.length - 1 - below);
    else if (Platform.OS !== 'web') {
      const kept = screens.filter(({ name }) => name !== SEARCH);
      if (kept.length < screens.length) {
        container.current?.dispatch({
          ...CommonActions.reset({ ...state, routes: kept, index: kept.length - 1 } as NavigationState),
          target: state.key,
        });
      }
    }
  }

  function openCategory(category: string, sub: string | null) {
    router.push(categoryAddress(category, sub));
  }

  return { goBack, goHome, openItem, openSearch, closeSearch, openCategory };
}
