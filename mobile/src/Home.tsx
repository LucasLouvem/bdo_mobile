import { useLocalSearchParams } from 'expo-router';
import { useEffect, useEffectEvent, useRef, useState, type RefObject } from 'react';
import { Platform, Text, View, type FlatListInstance } from 'react-native';

import { ALL, categoryAddress, single } from './addresses';
import { PageHead } from './Document';
import type { AppError } from './errors';
import { load, type Loadable } from './loadable';
import {
  fetchBrowsePage,
  type BrowsePage,
  type Category,
  type SearchItem,
} from './market';
import { useNavigate } from './navigation';
import { NotFound } from './NotFound';
import { Failure, Filters, ItemList, Loading } from './parts';
import { ScreenFailure } from './ScreenFailure';
import { useSession } from './session';
import { styles } from './styles';

type Home = {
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
const homeFailure = (home: Home) => (home.items.length === 0 ? home.error : null);

/** A lista de uma categoria. */
function useHome(category: string, sub: string | null) {
  const [home, setHome] = useState<Home>(() => emptyHome(category, sub));
  const list = useRef<FlatListInstance>(null);
  // Só o pedido mais recente vale; respostas antigas são ignoradas.
  const lastPage = useRef(0);
  const loadingMore = useRef(false);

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
    if (home.status !== 'error') return;
    setHome({ ...home, status: 'loading', error: null });
    loadPage(home);
  }

  const start = useEffectEvent(() => loadPage(home));
  useEffect(() => start(), []);

  return { home, list, choose, loadMore, retry };
}

export function CategoryScreen() {
  const { categoria, tipo } = useLocalSearchParams<{ categoria: string; tipo?: string }>();
  return <HomeScreen category={single(categoria)} sub={single(tipo)} />;
}

export function HomeScreen({ category = ALL, sub }: { category?: string; sub?: string }) {
  const { home, list, choose, loadMore, retry } = useHome(category, sub || null);
  const { categories, loadCategories, retryCategories } = useSession();
  const { openItem, openCategory } = useNavigate();
  useEffect(() => loadCategories(), [loadCategories]);

  function retryAll() {
    if (categories.status === 'error') retryCategories();
    retry();
  }

  if (home.error?.type === 'INVALID_CATEGORY') return <NotFound />;
  return (
    <>
      <PageHead {...pageOf(home, categories)} />
      <HomeList
        home={home}
        categories={categories}
        list={list}
        // No site, cada categoria tem endereço. No aparelho, Voltar não percorre categorias.
        onChoose={Platform.OS === 'web' ? openCategory : choose}
        onLoadMore={loadMore}
        onRetry={retryAll}
        onOpen={openItem}
      />
      <ScreenFailure failure={homeFailure(home)} onRetry={retryAll} />
    </>
  );
}

function pageOf({ category, sub }: Home, categories: Loadable<Category[]>) {
  if (category === ALL) {
    return {
      description:
        'Preços, receitas e fichas dos itens de Black Desert no Mercado Central da América do Sul.',
    };
  }
  const chosen =
    categories.status === 'success' ? categories.value.find(({ key }) => key === category) : null;
  if (!chosen) return {};
  const type = chosen.subs.find(({ key }) => key === sub);
  const title = type ? `${chosen.name}: ${type.name}` : chosen.name;
  return { title, description: `${title} no Mercado Central, com os mais vendidos primeiro.` };
}

function HomeList({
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
          address={(key) => categoryAddress(key, null)}
          onSelect={(key) => onChoose(key, null)}
        />
      )}
      <ItemList
        ref={list}
        testID="categorias"
        items={home.items}
        onOpen={onOpen}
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
      />
    </>
  );
}

const ALL_SUBS = 'tudo';
const FAN_NOTICE =
  'Projeto de fãs, sem vínculo com a Pearl Abyss. Black Desert e seu conteúdo pertencem à Pearl Abyss.';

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
      {/* No topo: a lista cresce ao rolar, e no fim dela quase ninguém o veria. */}
      {home.category === ALL && <Text style={styles.note}>{FAN_NOTICE}</Text>}
      {subs.length > 0 && (
        <Filters
          label="Tipos"
          options={[{ key: ALL_SUBS, name: 'Tudo' }, ...subs]}
          selected={home.sub ?? ALL_SUBS}
          inset={false}
          address={(key) => categoryAddress(home.category, key === ALL_SUBS ? null : key)}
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
