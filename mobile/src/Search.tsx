import { useRef, useState } from 'react';
import { FlatList, Text, View } from 'react-native';

import { formatNumber } from './format';
import { load, LOADING, type Loadable } from './loadable';
import { searchItems, type SearchItem, type SearchResults } from './market';
import { Failure, LinkButton, Loading, ResultRow } from './parts';
import { styles } from './styles';

// A busca devolve todos os resultados; a lista cresce de página em página.
const PAGE_SIZE = 30;

// A chave separa uma busca da outra: cada uma começa do topo da própria lista.
export type Search = { key: number; name: string; visible: number; results: Loadable<SearchResults> };

export const searchFailure = (search: Search) =>
  search.results.status === 'error' ? search.results.error : null;

export function useSearch() {
  const [search, setSearch] = useState<Search | null>(null);
  // Só o pedido mais recente vale; respostas antigas são ignoradas.
  const lastSearch = useRef(0);

  async function find(name: string) {
    const key = (lastSearch.current += 1);
    const next = { key, name, visible: PAGE_SIZE };
    setSearch({ ...next, results: LOADING });
    const results = await load(searchItems(name));
    if (key === lastSearch.current) setSearch({ ...next, results });
  }

  function clear() {
    lastSearch.current += 1;
    setSearch(null);
  }

  function showMore() {
    if (search && remainingItems(search) > 0) {
      setSearch({ ...search, visible: search.visible + PAGE_SIZE });
    }
  }

  return { search, find, clear, showMore };
}

const foundItems = ({ results }: Search) =>
  results.status === 'success' ? results.value.items : [];

const remainingItems = (search: Search) => foundItems(search).length - search.visible;

export function SearchList({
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
    <FlatList
      testID="busca"
      data={items.slice(0, search.visible)}
      keyExtractor={(item) => String(item.id)}
      renderItem={({ item }) => <ResultRow item={item} onPress={() => onOpen(item)} />}
      ListHeaderComponent={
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
      }
      ListFooterComponent={
        remaining > 0 ? (
          <LinkButton
            label={`Mostrar mais (${formatNumber(remaining)} restantes)`}
            onPress={onShowMore}
          />
        ) : undefined
      }
      onEndReached={onShowMore}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    />
  );
}

function resultsMessage(count: number): string {
  if (count === 0) return 'Nenhum item encontrado.';
  return count === 1 ? '1 item' : `${formatNumber(count)} itens`;
}
