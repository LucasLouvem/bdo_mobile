import {
  apiError,
  AppError,
  apiUrlError,
  invalidResponseError,
  networkError,
  timeoutError,
} from './errors';

export type Enhancement = {
  sid: number;
  minEnhance: number;
  maxEnhance: number;
  basePrice: number;
  currentStock: number;
  totalTrades: number;
  priceMin: number;
  priceMax: number;
  lastSoldPrice: number | null;
  lastSoldAt: string | null;
};

export type MarketItem = {
  id: number;
  region: string;
  name: string | null;
  enhancements: Enhancement[];
};

export type SearchItem = {
  id: number;
  name: string;
  nameEn: string;
  iconUrl?: string | null;
  /** Registros do jogo com estes mesmos nomes, contando este. */
  versions?: number;
};

/** `incomplete`: uma fonte de nomes falhou ou ainda carrega, e podem faltar itens. */
export type SearchResults = { items: SearchItem[]; incomplete: boolean };

export type ItemInfo = SearchItem & {
  category: string | null;
  description: string | null;
  stats: Record<string, string>;
  classes: string[];
  /** O que o texto da descrição não diz. */
  effects?: string[];
  /** De onde vieram os dados, em texto pronto. */
  source?: string;
  /** Só então vale consultar os subprodutos. */
  hasByproducts?: boolean;
};

export type Filter = { key: string; name: string };

export type Category = Filter & { subs: Filter[] };

export type BrowsePage = { total: number; items: SearchItem[] };

/** Outro registro do jogo com os mesmos nomes. */
export type ItemVersion = ItemInfo & { tradable: boolean };

export type VersionsPage = { total: number; versions: ItemVersion[] };

/** Item citado por uma receita. */
export type ItemRef = {
  id: number;
  name: string | null;
  nameEn: string | null;
  iconUrl: string | null;
};

export type Ingredient = ItemRef & {
  /** Nulo quando o jogo não informa. */
  quantity: number | null;
  /** Aprimoramento exigido. */
  level?: number | null;
  /** Itens que servem no lugar deste, na mesma quantidade. */
  alternatives?: ItemRef[];
};

export type Recipe = {
  ids: string[];
  type: string;
  station: string | null;
  ingredients: Ingredient[];
  /** Item principal, quando este sai como subproduto da receita dele. */
  byproductOf?: ItemRef | null;
};

/** Um item que se faz com o da ficha. Quantidade e aprimoramento são os do item da ficha. */
export type Use = ItemRef & {
  methods: { type: string; station: string | null }[];
  /** Nulo quando o jogo não informa ou quando muda entre as receitas. */
  quantity: number | null;
  level: number | null;
};

export type UsesPage = { total: number; items: Use[]; nextOffset: number | null };

/** Uma forma de conseguir o item. */
export type SourceGroup = {
  /** A tela ignora as que não conhece. */
  method: string;
  total: number;
  /** Só os primeiros. */
  places: string[];
};

export type SourcePlaces = {
  total: number;
  places: string[];
  nextOffset: number | null;
};

/** Limite do GET /search. */
export const MAX_QUERY_LENGTH = 100;

// Maiores que os prazos da API, para que o erro dela chegue antes do nosso.
// Busca, ficha, receitas e versões podem esperar o catálogo ou várias leituras (até 20 s).
const SEARCH_TIMEOUT_MS = 25_000;
const INFO_TIMEOUT_MS = 25_000;
const DETAIL_TIMEOUT_MS = 12_000;

const API_URL_PATTERN = /^https?:\/\/[a-z0-9.-]+(:\d{1,5})?(\/[^\s?#]*)?$/i;

export async function searchItems(query: string): Promise<SearchResults> {
  let incomplete = false;
  const items = await request(
    `/search?q=${encodeURIComponent(query)}`,
    SEARCH_TIMEOUT_MS,
    isSearchResult,
    (headers) => {
      incomplete = headers.has('X-Search-Incomplete');
    },
  );
  return { items, incomplete };
}

export function fetchCategories(): Promise<Category[]> {
  return request('/categories', DETAIL_TIMEOUT_MS, isCategoryList);
}

/** O dia do patch de onde saíram os dados do jogo, como 2026-12-24. */
export async function fetchGamePatch(): Promise<string> {
  return (await request('/game', DETAIL_TIMEOUT_MS, isGameData)).patch;
}

/** Itens do mercado, dos mais vendidos aos menos vendidos, em páginas. */
export function fetchBrowsePage(
  category: string,
  sub: string | null,
  offset: number,
): Promise<BrowsePage> {
  const filter = sub === null ? '' : `&sub=${encodeURIComponent(sub)}`;
  return request(
    `/browse?category=${encodeURIComponent(category)}${filter}&offset=${offset}`,
    DETAIL_TIMEOUT_MS,
    isBrowsePage,
  );
}

export function fetchItemInfo(id: number): Promise<ItemInfo> {
  return request(`/items/${id}`, INFO_TIMEOUT_MS, isItemInfo);
}

export function fetchRecipes(id: number): Promise<Recipe[]> {
  return request(`/items/${id}/recipes`, INFO_TIMEOUT_MS, isRecipeList);
}

export function fetchUses(id: number, offset = 0): Promise<UsesPage> {
  return request(`/items/${id}/uses?offset=${offset}`, INFO_TIMEOUT_MS, isUsesPage);
}

export function fetchByproducts(id: number): Promise<ItemRef[]> {
  return request(`/items/${id}/byproducts`, INFO_TIMEOUT_MS, isItemRefList);
}

export function fetchSources(id: number): Promise<SourceGroup[]> {
  return request(`/items/${id}/sources`, INFO_TIMEOUT_MS, isSourceList);
}

export function fetchSourcePlaces(
  id: number,
  method: string,
  offset: number,
): Promise<SourcePlaces> {
  return request(
    `/items/${id}/sources/${method}?offset=${offset}`,
    INFO_TIMEOUT_MS,
    isSourcePlaces,
  );
}

export function fetchVersions(id: number, offset: number): Promise<VersionsPage> {
  return request(`/items/${id}/versions?offset=${offset}`, INFO_TIMEOUT_MS, isVersionsPage);
}

export function fetchMarketItem(id: number): Promise<MarketItem> {
  return request(`/market/${id}`, DETAIL_TIMEOUT_MS, isMarketItem);
}

/** Nulo se a variável faltar ou for inválida. */
function apiBaseUrl(): string | null {
  const url = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '');
  return url && API_URL_PATTERN.test(url) ? url : null;
}

/** As imagens do jogo vêm da nossa API, só com o caminho; as do mercado, com o endereço todo. */
export function imageAddress(iconUrl: string): string {
  return iconUrl.startsWith('/') ? `${apiBaseUrl()}${iconUrl}` : iconUrl;
}

async function request<T>(
  path: string,
  timeoutMs: number,
  isValid: (body: unknown) => body is T,
  onHeaders?: (headers: Headers) => void,
): Promise<T> {
  const baseUrl = apiBaseUrl();
  if (!baseUrl) throw apiUrlError();

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${baseUrl}${path}`, { signal: controller.signal });
    const body: unknown = await response.json().catch((error: unknown) => {
      if (controller.signal.aborted) throw error;
      return null;
    });
    if (!response.ok) throw apiError(body, response.status);
    if (!isValid(body)) throw invalidResponseError();
    onHeaders?.(response.headers);
    return body;
  } catch (error) {
    if (error instanceof AppError) throw error;
    throw controller.signal.aborted ? timeoutError() : networkError();
  } finally {
    clearTimeout(timer);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

const NUMBER_FIELDS = [
  'sid',
  'minEnhance',
  'maxEnhance',
  'basePrice',
  'currentStock',
  'totalTrades',
  'priceMin',
  'priceMax',
] as const;

function isGameData(value: unknown): value is { patch: string } {
  return (
    isRecord(value) && typeof value.patch === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value.patch)
  );
}

function isEnhancement(value: unknown): value is Enhancement {
  return (
    isRecord(value) &&
    NUMBER_FIELDS.every((field) => typeof value[field] === 'number') &&
    (value.lastSoldPrice === null || typeof value.lastSoldPrice === 'number') &&
    (value.lastSoldAt === null || typeof value.lastSoldAt === 'string')
  );
}

function isMarketItem(value: unknown): value is MarketItem {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    typeof value.region === 'string' &&
    (value.name === null || typeof value.name === 'string') &&
    Array.isArray(value.enhancements) &&
    value.enhancements.every(isEnhancement)
  );
}

function isSearchItem(value: unknown): value is SearchItem {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    typeof value.name === 'string' &&
    typeof value.nameEn === 'string' &&
    isImageOrNull(value.iconUrl ?? null) &&
    (value.versions === undefined || typeof value.versions === 'number')
  );
}

function isSearchResult(value: unknown): value is SearchItem[] {
  return Array.isArray(value) && value.every(isSearchItem);
}

function isBrowsePage(value: unknown): value is BrowsePage {
  return isRecord(value) && typeof value.total === 'number' && isSearchResult(value.items);
}

function isFilter(value: unknown): value is Filter {
  return isRecord(value) && typeof value.key === 'string' && typeof value.name === 'string';
}

function isCategoryList(value: unknown): value is Category[] {
  return (
    Array.isArray(value) &&
    value.every(
      (category) =>
        isFilter(category) &&
        'subs' in category &&
        Array.isArray(category.subs) &&
        category.subs.every(isFilter),
    )
  );
}

function isTextOrNull(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}

function isImageOrNull(value: unknown): value is string | null {
  return value === null || (typeof value === 'string' && /^(https:\/)?\/[^/]/.test(value));
}

function isItemInfo(value: unknown): value is ItemInfo {
  return (
    isRecord(value) &&
    isTextOrNull(value.category) &&
    isTextOrNull(value.description) &&
    (value.effects === undefined || isTextList(value.effects)) &&
    (value.source === undefined || typeof value.source === 'string') &&
    isRecord(value.stats) &&
    Object.values(value.stats).every((stat) => typeof stat === 'string') &&
    Array.isArray(value.classes) &&
    value.classes.every((name) => typeof name === 'string') &&
    (value.hasByproducts === undefined || typeof value.hasByproducts === 'boolean') &&
    isSearchItem(value)
  );
}

function isVersionsPage(value: unknown): value is VersionsPage {
  return (
    isRecord(value) &&
    typeof value.total === 'number' &&
    Array.isArray(value.versions) &&
    value.versions.every(
      (version) => isItemInfo(version) && 'tradable' in version && typeof version.tradable === 'boolean',
    )
  );
}

function isItemRef(value: unknown): value is ItemRef {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    isTextOrNull(value.name) &&
    isTextOrNull(value.nameEn) &&
    isImageOrNull(value.iconUrl)
  );
}

function isItemRefList(value: unknown): value is ItemRef[] {
  return Array.isArray(value) && value.every(isItemRef);
}

function isNumberOrNull(value: unknown): value is number | null {
  return value === null || typeof value === 'number';
}

function isUse(value: unknown): value is Use {
  return (
    isRecord(value) &&
    Array.isArray(value.methods) &&
    value.methods.every(
      (method) => isRecord(method) && typeof method.type === 'string' && isTextOrNull(method.station),
    ) &&
    isNumberOrNull(value.quantity) &&
    isNumberOrNull(value.level) &&
    isItemRef(value)
  );
}

function isUsesPage(value: unknown): value is UsesPage {
  return (
    isRecord(value) &&
    typeof value.total === 'number' &&
    Array.isArray(value.items) &&
    value.items.every(isUse) &&
    isNumberOrNull(value.nextOffset)
  );
}

function isTextList(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((text) => typeof text === 'string');
}

function isSourceGroup(value: unknown): value is SourceGroup {
  return (
    isRecord(value) &&
    typeof value.method === 'string' &&
    typeof value.total === 'number' &&
    isTextList(value.places)
  );
}

function isSourceList(value: unknown): value is SourceGroup[] {
  return Array.isArray(value) && value.every(isSourceGroup);
}

function isSourcePlaces(value: unknown): value is SourcePlaces {
  return (
    isRecord(value) &&
    typeof value.total === 'number' &&
    isTextList(value.places) &&
    isNumberOrNull(value.nextOffset)
  );
}

function isIngredient(value: unknown): value is Ingredient {
  return (
    isRecord(value) &&
    isNumberOrNull(value.quantity) &&
    (value.level == null || typeof value.level === 'number') &&
    (value.alternatives === undefined || isItemRefList(value.alternatives)) &&
    isItemRef(value)
  );
}

function isRecipeList(value: unknown): value is Recipe[] {
  return (
    Array.isArray(value) &&
    value.every(
      (recipe) =>
        isRecord(recipe) &&
        Array.isArray(recipe.ids) &&
        recipe.ids.length > 0 &&
        recipe.ids.every((id) => typeof id === 'string') &&
        typeof recipe.type === 'string' &&
        isTextOrNull(recipe.station) &&
        Array.isArray(recipe.ingredients) &&
        recipe.ingredients.every(isIngredient) &&
        (recipe.byproductOf == null || isItemRef(recipe.byproductOf)),
    )
  );
}
