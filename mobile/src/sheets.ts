import { useRef, useState } from 'react';

import type { AppError } from './errors';
import { load, LOADING, type Loadable } from './loadable';
import {
  fetchByproducts,
  fetchItemInfo,
  fetchMarketItem,
  fetchRecipes,
  fetchSources,
  type Enhancement,
  type ItemInfo,
  type ItemRef,
  type Recipe,
  type SearchItem,
  type SourceGroup,
} from './market';

// Cada parte carrega em separado: uma não depende da outra.
export type Sheet = {
  // O mesmo item pode estar aberto em dois níveis; a chave diz qual ficha pediu a resposta.
  key: number;
  item: SearchItem;
  info: Loadable<ItemInfo>;
  sources: Loadable<SourceGroup[]>;
  recipes: Loadable<Recipe[]>;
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

/** Fichas abertas, da primeira à atual, e a carga de cada parte. */
export function useSheets() {
  const [sheets, setSheets] = useState<Sheet[]>([]);
  const lastSheet = useRef(0);

  function update(key: number, part: Partial<Sheet>) {
    setSheets((current) =>
      current.map((sheet) => (sheet.key === key ? { ...sheet, ...part } : sheet)),
    );
  }

  function open(item: SearchItem, below: Sheet[]) {
    const key = (lastSheet.current += 1);
    const sheet: Sheet = {
      key,
      item,
      info: LOADING,
      sources: LOADING,
      recipes: LOADING,
      byproducts: null,
      market: LOADING,
    };
    setSheets([...below, sheet]);
    loadParts(sheet);
  }

  function loadParts(sheet: Sheet) {
    void loadInfo(sheet);
    void loadSources(sheet);
    void loadRecipes(sheet);
    void loadMarket(sheet);
  }

  async function loadInfo(sheet: Sheet) {
    update(sheet.key, { info: LOADING });
    const info = await load(fetchItemInfo(sheet.item.id));
    update(sheet.key, { info });
    if (info.status === 'success' && info.value.hasByproducts) void loadByproducts(sheet);
  }

  async function loadSources({ key, item }: Sheet) {
    update(key, { sources: LOADING });
    const sources = await load(fetchSources(item.id));
    update(key, { sources });
  }

  async function loadMarket({ key, item }: Sheet) {
    update(key, { market: LOADING });
    const market = await load(fetchMarketItem(item.id).then(({ enhancements }) => enhancements));
    update(key, { market });
  }

  async function loadRecipes({ key, item }: Sheet) {
    update(key, { recipes: LOADING });
    const recipes = await load(fetchRecipes(item.id));
    update(key, { recipes });
  }

  async function loadByproducts({ key, item }: Sheet) {
    update(key, { byproducts: LOADING });
    const byproducts = await load(fetchByproducts(item.id));
    update(key, { byproducts });
  }

  return {
    sheets,
    setSheets,
    open,
    loadParts,
    loadInfo,
    loadSources,
    loadRecipes,
    loadMarket,
    loadByproducts,
  };
}
