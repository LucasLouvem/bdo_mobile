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
};

/** Limite do GET /search. */
export const MAX_QUERY_LENGTH = 100;

// Maiores que os prazos da API, para que o erro dela chegue antes do nosso.
// A primeira busca pode esperar o download do catálogo (até 20 s).
const SEARCH_TIMEOUT_MS = 25_000;
const DETAIL_TIMEOUT_MS = 12_000;

const API_URL_PATTERN = /^https?:\/\/[a-z0-9.-]+(:\d{1,5})?(\/[^\s?#]*)?$/i;

const CONFIG_MESSAGE = 'O endereço da API está ausente ou é inválido (EXPO_PUBLIC_API_URL).';
const NETWORK_MESSAGE = 'Não foi possível conectar. Verifique sua internet e tente de novo.';
const TIMEOUT_MESSAGE = 'A consulta demorou demais. Tente de novo.';
const GENERIC_MESSAGE = 'Algo deu errado na consulta. Tente de novo em instantes.';

const MESSAGES: Record<string, string> = {
  INVALID_QUERY: 'Digite o nome de um item para buscar.',
  ITEM_NOT_FOUND: 'Este item não é negociado no Mercado Central.',
  UPSTREAM_TIMEOUT: 'O mercado demorou demais para responder. Tente de novo.',
  UPSTREAM_RATE_LIMITED: 'Muitas consultas ao mercado. Aguarde um pouco e tente de novo.',
  UPSTREAM_UNAVAILABLE: 'O mercado está indisponível agora. Tente de novo em instantes.',
  UPSTREAM_INVALID_RESPONSE: 'O mercado está indisponível agora. Tente de novo em instantes.',
};

/** Erro cuja mensagem pode ser mostrada ao usuário. */
export class MarketError extends Error {}

export function searchItems(query: string): Promise<SearchItem[]> {
  return request(`/search?q=${encodeURIComponent(query)}`, SEARCH_TIMEOUT_MS, isSearchResult);
}

export function fetchMarketItem(id: number): Promise<MarketItem> {
  return request(`/market/${id}`, DETAIL_TIMEOUT_MS, isMarketItem);
}

async function request<T>(
  path: string,
  timeoutMs: number,
  isValid: (body: unknown) => body is T,
): Promise<T> {
  const baseUrl = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '');
  if (!baseUrl || !API_URL_PATTERN.test(baseUrl)) throw new MarketError(CONFIG_MESSAGE);

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${baseUrl}${path}`, { signal: controller.signal });
    const body: unknown = await response.json().catch((error: unknown) => {
      if (controller.signal.aborted) throw error;
      return null;
    });
    if (!response.ok) throw new MarketError(MESSAGES[errorCode(body)] ?? GENERIC_MESSAGE);
    if (!isValid(body)) throw new MarketError(GENERIC_MESSAGE);
    return body;
  } catch (error) {
    if (error instanceof MarketError) throw error;
    throw new MarketError(controller.signal.aborted ? TIMEOUT_MESSAGE : NETWORK_MESSAGE);
  } finally {
    clearTimeout(timer);
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function errorCode(body: unknown): string {
  return isRecord(body) && isRecord(body.error) ? String(body.error.code) : '';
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

function isSearchResult(value: unknown): value is SearchItem[] {
  return (
    Array.isArray(value) &&
    value.every(
      (item) =>
        isRecord(item) &&
        typeof item.id === 'number' &&
        typeof item.name === 'string' &&
        typeof item.nameEn === 'string',
    )
  );
}
