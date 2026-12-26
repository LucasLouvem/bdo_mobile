/** Endereços das telas. No aparelho ninguém os vê, mas a navegação é a mesma. */

export const ALL = 'todos';

// O maior identificador que a API aceita.
const MAX_ITEM_ID = 2_147_483_647;

/** Só para leitura: "Poção de Vida (P)" vira "pocao-de-vida-p". */
const slug = (name: string) =>
  name
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

export const itemAddress = ({ id, name }: { id: number; name: string }) =>
  `/item/${[slug(name), id].filter(Boolean).join('-')}`;

/** O identificador no fim do endereço decide a ficha; o nome antes dele é decorativo. */
export function itemIdOf(address: string | undefined): number | null {
  const id = Number(/(?:^|-)([1-9]\d{0,9})$/.exec(address ?? '')?.[1]);
  return id && id <= MAX_ITEM_ID ? id : null;
}

export const searchAddress = (name: string) => `/busca?q=${encodeURIComponent(name)}`;

export function categoryAddress(category: string, sub: string | null): string {
  if (category === ALL) return '/';
  const type = sub === null ? '' : `?tipo=${encodeURIComponent(sub)}`;
  return `/categoria/${encodeURIComponent(category)}${type}`;
}

/** Um parâmetro repetido no endereço chega como lista; vale o primeiro. */
export const single = (value: string | string[] | undefined): string | undefined =>
  Array.isArray(value) ? value[0] : value;
