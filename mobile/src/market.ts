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
  sourceUrl: string | null;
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
  /** Nulo quando a fonte aponta para algo que não é um item. */
  id: number | null;
  name: string | null;
  nameEn: string | null;
  iconUrl: string | null;
};

export type Ingredient = ItemRef & {
  quantity: number;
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

export type SourceMethod = 'fishing' | 'gathering' | 'hunting' | 'nodes' | 'vendors';

/** Uma forma de conseguir o item. Na coleta, há um grupo para cada origem. */
export type SourceGroup = {
  method: SourceMethod;
  origin: { name: string; nameEn: string } | null;
  total: number;
  /** Só os primeiros. */
  places: string[];
};

export type SourcePlaces = {
  total: number;
  places: string[];
  /** Pontos desta página cujo lugar a fonte não informa. */
  unnamed: number;
  nextOffset: number | null;
};

/** Limite do GET /icons. */
export const MAX_ICONS = 20;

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

export function fetchByproducts(id: number): Promise<ItemRef[]> {
  return request(`/items/${id}/byproducts`, INFO_TIMEOUT_MS, isItemRefList);
}

export function fetchSources(id: number): Promise<SourceGroup[]> {
  return request(`/items/${id}/sources`, INFO_TIMEOUT_MS, isSourceList);
}

export function fetchSourcePlaces(
  id: number,
  { method, origin }: SourceGroup,
  offset: number,
): Promise<SourcePlaces> {
  const filter = origin ? `origin=${encodeURIComponent(origin.nameEn)}&` : '';
  return request(
    `/items/${id}/sources/${method}?${filter}offset=${offset}`,
    INFO_TIMEOUT_MS,
    isSourcePlaces,
  );
}

/** Imagens que a receita não trouxe, por ID. Vêm só as encontradas. */
export function fetchIcons(ids: number[]): Promise<Record<number, string>> {
  return request(`/icons?ids=${ids.join(',')}`, INFO_TIMEOUT_MS, isIconMap);
}

export function fetchVersions(id: number, offset: number): Promise<VersionsPage> {
  return request(`/items/${id}/versions?offset=${offset}`, INFO_TIMEOUT_MS, isVersionsPage);
}

export function fetchMarketItem(id: number): Promise<MarketItem> {
  return request(`/market/${id}`, DETAIL_TIMEOUT_MS, isMarketItem);
}

async function request<T>(
  path: string,
  timeoutMs: number,
  isValid: (body: unknown) => body is T,
  onHeaders?: (headers: Headers) => void,
): Promise<T> {
  const baseUrl = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '');
  if (!baseUrl || !API_URL_PATTERN.test(baseUrl)) throw apiUrlError();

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
    isHttpsOrNull(value.iconUrl ?? null) &&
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

function isHttpsOrNull(value: unknown): value is string | null {
  return value === null || (typeof value === 'string' && value.startsWith('https://'));
}

function isIconMap(value: unknown): value is Record<number, string> {
  return isRecord(value) && Object.values(value).every((url) => url !== null && isHttpsOrNull(url));
}

function isItemInfo(value: unknown): value is ItemInfo {
  return (
    isRecord(value) &&
    isTextOrNull(value.category) &&
    isTextOrNull(value.description) &&
    isHttpsOrNull(value.sourceUrl) &&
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
    (value.id === null || typeof value.id === 'number') &&
    isTextOrNull(value.name) &&
    isTextOrNull(value.nameEn) &&
    isHttpsOrNull(value.iconUrl)
  );
}

function isItemRefList(value: unknown): value is ItemRef[] {
  return Array.isArray(value) && value.every(isItemRef);
}

function isTextList(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((text) => typeof text === 'string');
}

const SOURCE_METHODS: unknown[] = ['fishing', 'gathering', 'hunting', 'nodes', 'vendors'];

function isSourceGroup(value: unknown): value is SourceGroup {
  return (
    isRecord(value) &&
    SOURCE_METHODS.includes(value.method) &&
    typeof value.total === 'number' &&
    isTextList(value.places) &&
    (value.origin === null ||
      (isRecord(value.origin) &&
        typeof value.origin.name === 'string' &&
        typeof value.origin.nameEn === 'string'))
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
    typeof value.unnamed === 'number' &&
    (value.nextOffset === null || typeof value.nextOffset === 'number')
  );
}

function isIngredient(value: unknown): value is Ingredient {
  return (
    isRecord(value) &&
    typeof value.quantity === 'number' &&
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
