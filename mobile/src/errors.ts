/** Único erro do app, com os campos da API. Sem statusCode, a falha nasceu no aparelho. */
export class AppError extends Error {
  readonly type: string;
  readonly action: string;
  readonly statusCode: number | null;

  constructor(type: string, message: string, action: string, statusCode: number | null = null) {
    super(message);
    this.type = type;
    this.action = action;
    this.statusCode = statusCode;
  }
}

export const networkError = () =>
  new AppError('NETWORK_ERROR', 'Não foi possível conectar.', 'Verifique sua internet e tente de novo.');

export const timeoutError = () =>
  new AppError('CLIENT_TIMEOUT', 'A consulta demorou demais.', 'Tente de novo em instantes.');

export const invalidResponseError = () =>
  new AppError('INVALID_RESPONSE', 'O app não entendeu a resposta.', 'Tente de novo em instantes.');

export const apiUrlError = () =>
  new AppError(
    'API_URL_INVALID',
    'O endereço da API está ausente ou é inválido.',
    'Confira a variável EXPO_PUBLIC_API_URL e abra o app de novo.',
  );

export const unknownError = (statusCode: number | null = null) =>
  new AppError(
    'UNKNOWN_ERROR',
    'A consulta não funcionou.',
    'Tente de novo em instantes.',
    statusCode,
  );

const isText = (value: unknown) => typeof value === 'string' && value !== '';

/** Fora do formato combinado, vira o erro genérico: o texto recebido nunca chega à tela. */
export function apiError(body: unknown, status: number): AppError {
  const { type, message, action, statusCode } = (body ?? {}) as Record<string, unknown>;
  if (!isText(type) || !isText(message) || !isText(action) || statusCode !== status) {
    return unknownError(status);
  }
  return new AppError(type as string, message as string, action as string, status);
}

export function canRetry({ type, statusCode }: AppError): boolean {
  if (statusCode === null) return type !== 'API_URL_INVALID';
  return statusCode >= 500 || statusCode === 429;
}

const TITLES: Record<string, string> = {
  NETWORK_ERROR: 'Sem conexão',
  CLIENT_TIMEOUT: 'Demorou demais',
  API_URL_INVALID: 'App sem configuração',
  UPSTREAM_TIMEOUT: 'Demorou demais',
  UPSTREAM_RATE_LIMITED: 'Muitas consultas',
  UPSTREAM_UNAVAILABLE: 'Fonte indisponível',
  UPSTREAM_INVALID_RESPONSE: 'Fonte indisponível',
  GAME_DATA_UNAVAILABLE: 'Dados do jogo indisponíveis',
  ITEM_NOT_FOUND: 'Item não encontrado',
  INVALID_QUERY: 'Nome inválido',
  INVALID_CATEGORY: 'Categoria inválida',
};

export const errorTitle = ({ type }: AppError): string => TITLES[type] ?? 'Algo deu errado';
