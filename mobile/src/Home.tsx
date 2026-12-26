import { useEffect, useEffectEvent, useRef, useState, type RefObject } from 'react';
import { FlatList, Text, View, type FlatListInstance } from 'react-native';

import type { AppError } from './errors';
import { load, LOADING, type Loadable } from './loadable';
import {
  fetchBrowsePage,
  fetchCategories,
  type BrowsePage,
  type Category,
  type SearchItem,
} from './market';
import { Failure, Filters, Loading, ResultRow } from './parts';
import { styles } from './styles';

const ALL = 'todos';

export type Home = {
  category: string;
  sub: string | null;
  items: SearchItem[];
  // Quantos itens da API já vieram, contando os que a lista descartou por repetição.
  offset: number;
  total: number;
  status: 'loading' | 'ready' | 'error';
  error: AppError | null;
};

const emptyHome = (category: string, sub: string | null): Home => ({
  category,
  sub,
  items: [],
  offset: 0,
  total: 0,
  status: 'loading',
  error: null,
});

function addPage(home: Home, page: Loadable<BrowsePage>): Home {
  if (page.status === 'loading') return home;
  if (page.status === 'error') return { ...home, status: 'error', error: page.error };
  // Se a ordem mudar entre duas páginas, um item pode voltar a aparecer.
  const known = new Set(home.items.map(({ id }) => id));
  const items = [...home.items, ...page.value.items.filter(({ id }) => !known.has(id))];
  const offset = home.offset + page.value.items.length;
  // Uma página vazia encerra a lista, mesmo que o total diga outra coisa.
  const total = page.value.items.length > 0 ? page.value.total : offset;
  return { ...home, items, offset, total, status: 'ready', error: null };
}

// Falhas que impedem o que a pessoa pediu. As outras ficam só no aviso do local.
export const homeFailure = (home: Home) => (home.items.length === 0 ? home.error : null);

/** Categorias e a lista da que está escolhida. */
export function useHome() {
  const [categories, setCategories] = useState<Loadable<Category[]>>(LOADING);
  const [home, setHome] = useState<Home>(() => emptyHome(ALL, null));
  const list = useRef<FlatListInstance>(null);
  // Só o pedido mais recente vale; respostas antigas são ignoradas.
  const lastPage = useRef(0);
  const loadingMore = useRef(false);

  function loadCategories() {
    void load(fetchCategories()).then(setCategories);
  }

  function loadPage(base: Home) {
    const request = (lastPage.current += 1);
    loadingMore.current = true;
    void load(fetchBrowsePage(base.category, base.sub, base.offset)).then((page) => {
      if (request !== lastPage.current) return;
      loadingMore.current = false;
      setHome(addPage(base, page));
    });
  }

  function choose(category: string, sub: string | null) {
    const next = emptyHome(category, sub);
    setHome(next);
    list.current?.scrollToOffset({ offset: 0, animated: false });
    loadPage(next);
  }

  function loadMore() {
    if (home.status !== 'ready' || home.offset >= home.total || loadingMore.current) return;
    setHome({ ...home, status: 'loading', error: null });
    loadPage(home);
  }

  function retry() {
    if (categories.status === 'error') {
      setCategories(LOADING);
      loadCategories();
    }
    if (home.status === 'error') {
      setHome({ ...home, status: 'loading', error: null });
      loadPage(home);
    }
  }

  const start = useEffectEvent(() => {
    loadCategories();
    loadPage(home);
  });
  useEffect(() => start(), []);

  return { categories, home, list, choose, loadMore, retry };
}

export function HomeList({
  home,
  categories,
  list,
  onChoose,
  onLoadMore,
  onRetry,
  onOpen,
}: {
  home: Home;
  categories: Loadable<Category[]>;
  list: RefObject<FlatListInstance | null>;
  onChoose: (category: string, sub: string | null) => void;
  onLoadMore: () => void;
  onRetry: () => void;
  onOpen: (item: SearchItem) => void;
}) {
  return (
    <>
      {categories.status === 'success' && (
        <Filters
          label="Categorias"
          options={categories.value}
          selected={home.category}
          onSelect={(key) => onChoose(key, null)}
        />
      )}
      <FlatList
        ref={list}
        testID="categorias"
        data={home.items}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => <ResultRow item={item} onPress={() => onOpen(item)} />}
        ListHeaderComponent={
          <HomeHeader
            home={home}
            categories={categories}
            onSelectSub={(sub) => onChoose(home.category, sub)}
          />
        }
        ListFooterComponent={
          <HomeFooter
            home={home}
            categoriesError={categories.status === 'error' ? categories.error : null}
            onRetry={onRetry}
          />
        }
        onEndReached={onLoadMore}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
      />
    </>
  );
}

const ALL_SUBS = 'tudo';

function HomeHeader({
  home,
  categories,
  onSelectSub,
}: {
  home: Home;
  categories: Loadable<Category[]>;
  onSelectSub: (sub: string | null) => void;
}) {
  const subs =
    categories.status === 'success'
      ? (categories.value.find(({ key }) => key === home.category)?.subs ?? [])
      : [];
  return (
    <View style={styles.result}>
      {subs.length > 0 && (
        <Filters
          label="Tipos"
          options={[{ key: ALL_SUBS, name: 'Tudo' }, ...subs]}
          selected={home.sub ?? ALL_SUBS}
          inset={false}
          onSelect={(key) => onSelectSub(key === ALL_SUBS ? null : key)}
        />
      )}
      {home.items.length > 0 && <Text style={styles.muted}>Mais vendidos primeiro</Text>}
    </View>
  );
}

function HomeFooter({
  home,
  categoriesError,
  onRetry,
}: {
  home: Home;
  categoriesError: AppError | null;
  onRetry: () => void;
}) {
  return (
    <View accessibilityLiveRegion="polite" style={styles.result}>
      {home.status === 'loading' && <Loading label="Carregando itens" />}
      {home.status === 'ready' && home.offset >= home.total && (
        <Text style={styles.muted}>
          {home.items.length > 0 ? 'Fim da lista' : 'Nenhum item nesta categoria.'}
        </Text>
      )}
      {home.error ? (
        <Failure error={home.error} onRetry={onRetry} />
      ) : (
        categoriesError && (
          <Failure
            title="Categorias indisponíveis no momento."
            error={categoriesError}
            onRetry={onRetry}
          />
        )
      )}
    </View>
  );
}
