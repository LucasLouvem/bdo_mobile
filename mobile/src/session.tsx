import {
  createContext,
  use,
  useCallback,
  useMemo,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from 'react';

import { load, LOADING, type Loadable } from './loadable';
import { fetchCategories, fetchGamePatch, type Category, type SearchItem } from './market';

type Session = {
  categories: Loadable<Category[]>;
  /** Só a primeira chamada consulta. */
  loadCategories: () => void;
  retryCategories: () => void;
  /** O dia do patch dos dados do jogo. Nulo enquanto não se sabe: é só informativo. */
  gamePatch: string | null;
  loadGamePatch: () => void;
  /** Texto do campo de busca, o mesmo em todas as telas que o mostram. */
  query: string;
  setQuery: (text: string) => void;
  /** Uma busca aberta põe o próprio nome no campo; ao fechar, volta o da anterior. */
  openSearch: (name: string) => () => void;
  /** A pessoa apagou o texto da busca que se fechou: o campo seguinte recebe o cursor. */
  typingRef: RefObject<boolean>;
  searching: boolean;
  setSearching: (searching: boolean) => void;
  /** Itens já vistos em uma lista: a ficha mostra nome e imagem antes da resposta da API. */
  remember: (item: SearchItem) => void;
  known: (id: number) => SearchItem | null;
};

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = use(SessionContext);
  if (!session) throw new Error('SessionProvider ausente');
  return session;
}

/** O que as telas dividem enquanto o app está aberto. Nada é gravado. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [categories, setCategories] = useState<Loadable<Category[]>>(LOADING);
  const [gamePatch, setGamePatch] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const typingRef = useRef(false);
  const requested = useRef(false);
  const patchRequested = useRef(false);
  const searches = useRef<{ name: string }[]>([]);
  const items = useRef(new Map<number, SearchItem>());

  const retryCategories = useCallback(() => {
    setCategories(LOADING);
    void load(fetchCategories()).then(setCategories);
  }, []);

  const loadCategories = useCallback(() => {
    if (requested.current) return;
    requested.current = true;
    retryCategories();
  }, [retryCategories]);

  const loadGamePatch = useCallback(() => {
    if (patchRequested.current) return;
    patchRequested.current = true;
    void load(fetchGamePatch()).then((patch) => {
      if (patch.status === 'success') setGamePatch(patch.value);
      // A próxima lista aberta tenta de novo.
      else patchRequested.current = false;
    });
  }, []);

  const openSearch = useCallback((name: string) => {
    const search = { name };
    searches.current.push(search);
    setQuery(name);
    return () => {
      searches.current = searches.current.filter((other) => other !== search);
      setQuery(searches.current.at(-1)?.name ?? '');
    };
  }, []);

  const remember = useCallback((item: SearchItem) => void items.current.set(item.id, item), []);
  const known = useCallback((id: number) => items.current.get(id) ?? null, []);

  const session = useMemo(
    () => ({
      categories,
      loadCategories,
      retryCategories,
      gamePatch,
      loadGamePatch,
      query,
      setQuery,
      openSearch,
      typingRef,
      searching,
      setSearching,
      remember,
      known,
    }),
    [
      categories,
      loadCategories,
      retryCategories,
      gamePatch,
      loadGamePatch,
      query,
      openSearch,
      searching,
      remember,
      known,
    ],
  );
  return <SessionContext value={session}>{children}</SessionContext>;
}
