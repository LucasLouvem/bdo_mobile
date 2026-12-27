import { useEffect, useEffectEvent, useState } from 'react';

import type { AppError } from './errors';
import { load, LOADING, type Loadable } from './loadable';
import {
  fetchByproducts,
  fetchItemInfo,
  fetchMarketItem,
  fetchRecipes,
  fetchSources,
  fetchUses,
  type Enhancement,
  type ItemInfo,
  type ItemRef,
  type Recipe,
  type SearchItem,
  type SourceGroup,
  type UsesPage,
} from './market';

// Cada parte carrega em separado: uma não depende da outra.
export type Sheet = {
  item: SearchItem;
  info: Loadable<ItemInfo>;
  sources: Loadable<SourceGroup[]>;
  recipes: Loadable<Recipe[]>;
  /** Só a primeira página; as outras ficam com a seção. */
  uses: Loadable<UsesPage>;
  // Nulo enquanto a ficha não disser que há subprodutos.
  byproducts: Loadable<ItemRef[]> | null;
  market: Loadable<Enhancement[]>;
};

/** Não é falha: o item só não passa pelo Mercado Central. */
export const isNotTraded = (error: AppError) => error.type === 'ITEM_NOT_FOUND';

// Os subprodutos só são consultados quando a ficha carrega.
export const sheetFailure = ({ info, sources, recipes, market }: Sheet) =>
  info.status === 'error' &&
  sources.status === 'error' &&
  recipes.status === 'error' &&
  market.status === 'error' &&
  !isNotTraded(market.error)
    ? info.error
    : null;

// Os subprodutos esperam a ficha dizer que existem.
const FIRST_PARTS = ['info', 'sources', 'recipes', 'uses', 'market'] as const;

/** Uma ficha e a carga de cada parte. Em um link direto, só o identificador é conhecido. */
export function useSheet(id: number, known: SearchItem | null) {
  const [sheet, setSheet] = useState<Sheet>(() => ({
    item: known ?? { id, name: '', nameEn: '' },
    info: LOADING,
    sources: LOADING,
    recipes: LOADING,
    uses: LOADING,
    byproducts: null,
    market: LOADING,
  }));

  const update = (part: Partial<Sheet>) => setSheet((current) => ({ ...current, ...part }));

  const ask = {
    async info() {
      const info = await load(fetchItemInfo(id));
      update({ info });
      if (info.status === 'success' && info.value.hasByproducts) retry('byproducts');
    },
    async sources() {
      update({ sources: await load(fetchSources(id)) });
    },
    async recipes() {
      update({ recipes: await load(fetchRecipes(id)) });
    },
    async uses() {
      update({ uses: await load(fetchUses(id)) });
    },
    async byproducts() {
      update({ byproducts: await load(fetchByproducts(id)) });
    },
    async market() {
      const market = load(fetchMarketItem(id).then(({ enhancements }) => enhancements));
      update({ market: await market });
    },
  };

  function retry(part: keyof typeof ask) {
    update({ [part]: LOADING });
    void ask[part]();
  }

  const start = useEffectEvent(() => FIRST_PARTS.forEach((part) => void ask[part]()));
  useEffect(() => start(), []);

  return { sheet, retry, retryAll: () => FIRST_PARTS.forEach(retry) };
}
