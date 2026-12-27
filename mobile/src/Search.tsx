import { Redirect, useIsFocused, useLocalSearchParams } from 'expo-router';
import { useEffect, useEffectEvent, useState } from 'react';
import { Text, View } from 'react-native';

import { single } from './addresses';
import { PageHead } from './Document';
import { formatNumber } from './format';
import { load, LOADING, type Loadable } from './loadable';
import { searchItems, type SearchItem, type SearchResults } from './market';
import { useNavigate } from './navigation';
import { Failure, ItemList, LinkButton, Loading } from './parts';
import { ScreenFailure } from './ScreenFailure';
import { SearchForm } from './SearchForm';
import { useSession } from './session';
import { styles } from './styles';

// A busca devolve todos os resultados; a lista cresce de página em página.
const PAGE_SIZE = 30;

type Search = { visible: number; results: Loadable<SearchResults> };

export function SearchScreen() {
  const { q } = useLocalSearchParams<{ q?: string }>();
  const name = (single(q) ?? '').trim();
  // Sem nome, não há o que buscar.
  return name ? <Results key={name} name={name} /> : <Redirect href="/" />;
}

function Results({ name }: { name: string }) {
  const [search, setSearch] = useState<Search>({ visible: PAGE_SIZE, results: LOADING });
  const { openSearch, setSearching } = useSession();
  const { openItem } = useNavigate();
  const focused = useIsFocused();
  const busy = focused && search.results.status === 'loading';

  function find() {
    void load(searchItems(name)).then((results) => setSearch({ visible: PAGE_SIZE, results }));
  }

  function retry() {
    setSearch({ visible: PAGE_SIZE, results: LOADING });
    find();
  }

  const start = useEffectEvent(find);
  useEffect(() => start(), []);
  useEffect(() => openSearch(name), [openSearch, name]);
  useEffect(() => {
    if (!busy) return;
    setSearching(true);
    return () => setSearching(false);
  }, [busy, setSearching]);

  function showMore() {
    if (remainingItems(search) > 0) setSearch({ ...search, visible: search.visible + PAGE_SIZE });
  }

  return (
    <>
      <PageHead
        title={`Busca por ${name}`}
        description={`Itens de Black Desert com “${name}” no nome.`}
      />
      <SearchList
        search={search}
        onRetry={retry}
        onShowMore={showMore}
        onOpen={openItem}
      />
      <ScreenFailure
        failure={search.results.status === 'error' ? search.results.error : null}
        onRetry={retry}
      />
    </>
  );
}

const foundItems = ({ results }: Search) =>
  results.status === 'success' ? results.value.items : [];

const remainingItems = (search: Search) => foundItems(search).length - search.visible;

function SearchList({
  search,
  onRetry,
  onShowMore,
  onOpen,
}: {
  search: Search;
  onRetry: () => void;
  onShowMore: () => void;
  onOpen: (item: SearchItem) => void;
}) {
  const items = foundItems(search);
  const remaining = remainingItems(search);
  return (
    <ItemList
      testID="busca"
      items={items.slice(0, search.visible)}
      onOpen={onOpen}
      ListHeaderComponent={
        <View style={styles.listHeader}>
          <SearchForm />
          <View accessibilityLiveRegion="polite">
            {search.results.status === 'loading' && <Loading label="Buscando itens" />}
            {search.results.status === 'error' && (
              <Failure error={search.results.error} onRetry={onRetry} />
            )}
            {search.results.status === 'success' && (
              <Text style={styles.muted}>{resultsMessage(items.length)}</Text>
            )}
            {search.results.status === 'success' && search.results.value.incomplete && (
              <>
                <Text style={styles.message}>Alguns itens podem não aparecer nesta busca.</Text>
                <LinkButton label="Tentar de novo" onPress={onRetry} />
              </>
            )}
          </View>
        </View>
      }
      ListFooterComponent={
        remaining > 0 ? (
          <LinkButton
            label={`Mostrar mais (${formatNumber(remaining)} restantes)`}
            centered
            onPress={onShowMore}
          />
        ) : undefined
      }
      onEndReached={onShowMore}
    />
  );
}

function resultsMessage(count: number): string {
  if (count === 0) return 'Nenhum item encontrado.';
  return count === 1 ? '1 item' : `${formatNumber(count)} itens`;
}
