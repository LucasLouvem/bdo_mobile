import { useEffect, useEffectEvent, useState } from 'react';
import {
  BackHandler,
  Keyboard,
  Platform,
  Pressable,
  ScrollView,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ErrorModal } from './ErrorModal';
import type { AppError } from './errors';
import { homeFailure, HomeList, useHome, type Home } from './Home';
import { ItemDetail } from './ItemDetail';
import { MAX_QUERY_LENGTH, type SearchItem } from './market';
import { Layer } from './parts';
import { searchFailure, SearchList, useSearch, type Search } from './Search';
import { sheetFailure, useSheets, type Sheet } from './sheets';
import { styles } from './styles';
import { colors } from './theme';

/** Falha do nível à mostra. */
function currentFailure(home: Home, search: Search | null, sheets: Sheet[]): AppError | null {
  const sheet = sheets.at(-1);
  if (sheet) return sheetFailure(sheet);
  return search ? searchFailure(search) : homeFailure(home);
}

/** Três níveis: categorias, resultados da busca e fichas. O de cima cobre os outros. */
export default function MarketScreen() {
  const [query, setQuery] = useState('');
  const [emptyQuery, setEmptyQuery] = useState(false);
  const { categories, home, list, choose, loadMore, retry: retryHome } = useHome();
  const { search, find, clear, showMore } = useSearch();
  const { sheets, setSheets, open, loadParts, ...parts } = useSheets();
  // Falha já fechada, ou que aconteceu com o nível coberto: fica só o aviso do local.
  const [dismissed, setDismissed] = useState<AppError | null>(null);
  const searching = search?.results.status === 'loading';

  function clearSearch() {
    clear();
    setQuery('');
    setEmptyQuery(false);
    if (sheets.length === 0) setDismissed(homeFailure(home));
  }

  function changeQuery(text: string) {
    if (text === '') clearSearch();
    else {
      setQuery(text);
      setEmptyQuery(false);
    }
  }

  function submit() {
    if (searching) return;
    const name = query.trim();
    setEmptyQuery(!name);
    if (!name) return;
    Keyboard.dismiss();
    setSheets([]);
    void find(name);
  }

  function openSheet(item: SearchItem, below: Sheet[]) {
    Keyboard.dismiss();
    open(item, below);
  }

  function closeSheet() {
    const below = sheets.slice(0, -1);
    setSheets(below);
    setDismissed(currentFailure(home, search, below));
  }

  const failure = currentFailure(home, search, sheets);

  function retryFailure() {
    const sheet = sheets.at(-1);
    if (sheet) loadParts(sheet);
    else if (search) void find(search.name);
    else retryHome();
  }

  const onHome = sheets.length === 0 && search === null;
  const goBack = useEffectEvent(() => {
    if (sheets.length > 0) closeSheet();
    else clearSearch();
    return true;
  });
  useEffect(() => {
    if (Platform.OS !== 'android' || onHome) return;
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => goBack());
    return () => subscription.remove();
  }, [onHome]);

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.top}>
        <Text style={styles.title} accessibilityRole="header">
          Mercado Central
        </Text>
        <View style={styles.form}>
          <View style={styles.field}>
            <TextInput
              style={styles.input}
              value={query}
              onChangeText={changeQuery}
              onSubmitEditing={submit}
              placeholder="Adaga Tuvala"
              placeholderTextColor={colors.muted}
              autoCapitalize="none"
              autoCorrect={false}
              returnKeyType="search"
              maxLength={MAX_QUERY_LENGTH}
              editable={!searching}
              accessibilityLabel="Nome do item"
            />
            {query !== '' && (
              <Pressable
                style={({ pressed }) => [styles.clear, pressed && styles.dimmed]}
                onPress={clearSearch}
                accessibilityRole="button"
                accessibilityLabel="Limpar busca"
              >
                <Text style={styles.muted}>Limpar</Text>
              </Pressable>
            )}
          </View>
          <Pressable
            style={({ pressed }) => [styles.button, (pressed || searching) && styles.dimmed]}
            onPress={submit}
            disabled={searching}
            accessibilityRole="button"
            accessibilityState={{ disabled: searching, busy: searching }}
          >
            <Text style={styles.buttonText}>Buscar</Text>
          </Pressable>
        </View>
        <View accessibilityLiveRegion="polite" style={!emptyQuery && styles.emptyNotice}>
          {emptyQuery && <Text style={styles.error}>Informe o nome de um item.</Text>}
        </View>
      </View>

      <View style={styles.layers}>
        <Layer visible={onHome}>
          <HomeList
            home={home}
            categories={categories}
            list={list}
            onChoose={choose}
            onLoadMore={loadMore}
            onRetry={retryHome}
            onOpen={(item) => openSheet(item, [])}
          />
        </Layer>

        {search && (
          <Layer visible={sheets.length === 0}>
            <SearchList
              key={search.key}
              search={search}
              onRetry={() => void find(search.name)}
              onShowMore={showMore}
              onOpen={(item) => openSheet(item, [])}
            />
          </Layer>
        )}

        {sheets.map((sheet, index) => (
          <Layer key={sheet.key} visible={index === sheets.length - 1}>
            <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
              <ItemDetail
                sheet={sheet}
                onBack={closeSheet}
                onOpen={(item) => openSheet(item, sheets.slice(0, index + 1))}
                onRetryInfo={() => void parts.loadInfo(sheet)}
                onRetrySources={() => void parts.loadSources(sheet)}
                onRetryRecipes={() => void parts.loadRecipes(sheet)}
                onRetryMarket={() => void parts.loadMarket(sheet)}
                onRetryByproducts={() => void parts.loadByproducts(sheet)}
              />
            </ScrollView>
          </Layer>
        ))}
      </View>

      {failure && failure !== dismissed && (
        <ErrorModal
          error={failure}
          onRetry={retryFailure}
          onClose={() => setDismissed(failure)}
        />
      )}
    </SafeAreaView>
  );
}
