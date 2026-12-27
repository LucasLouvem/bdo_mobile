import { useState } from 'react';
import { Text, View } from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { formatNumber } from './format';
import { Icon } from './Icon';
import { load, LOADING, type Loadable } from './loadable';
import { fetchUses, type Recipe, type SearchItem, type Use, type UsesPage } from './market';
import { methodName } from './methods';
import { Failure, ItemImage, LinkButton, Loading } from './parts';
import { toItem } from './Recipes';
import { styles } from './styles';
import { sizes } from './theme';

// Quantos aparecem antes de Ver todos.
const SHOWN = 5;

export const isIngredient = (itemId: number, recipes: Recipe[]) =>
  recipes.some(({ ingredients }) => ingredients.some(({ id }) => id === itemId));

/** O que se faz com o item. Os que faltam carregam só a pedido, em páginas. */
export function ItemUses({
  itemId,
  first,
  inOwnRecipe,
  onOpen,
}: {
  itemId: number;
  first: UsesPage;
  /** A API deixa de fora a receita que produz o próprio item. */
  inOwnRecipe: boolean;
  onOpen: (item: SearchItem) => void;
}) {
  const [items, setItems] = useState(first.items);
  const [next, setNext] = useState(first.nextOffset);
  const [page, setPage] = useState<Loadable<UsesPage> | null>(null);
  const [open, setOpen] = useState(first.items.length <= SHOWN);

  async function loadMore() {
    if (next === null || page?.status === 'loading') return;
    setPage(LOADING);
    const loaded = await load(fetchUses(itemId, next));
    setPage(loaded);
    if (loaded.status !== 'success') return;
    // Se os dados forem reimportados entre duas páginas, um item pode voltar a aparecer.
    const known = new Set(items.map(({ id }) => id));
    setItems([...items, ...loaded.value.items.filter(({ id }) => !known.has(id))]);
    setNext(loaded.value.nextOffset);
  }

  if (first.total === 0) {
    return (
      <Text style={styles.muted}>
        {inOwnRecipe ? 'Só a própria receita, acima, usa este item.' : 'Nenhuma receita usa este item.'}
      </Text>
    );
  }
  return (
    <>
      <View style={styles.ingredients}>
        {(open ? items : items.slice(0, SHOWN)).map((use) => (
          <UseRow key={use.id} use={use} onOpen={onOpen} />
        ))}
      </View>
      {page?.status === 'loading' && <Loading label="Carregando itens" />}
      {page?.status === 'error' && <Failure error={page.error} onRetry={() => void loadMore()} />}
      {!open && (
        <LinkButton label={`Ver todos (${formatNumber(first.total)})`} onPress={() => setOpen(true)} />
      )}
      {open && next !== null && (page === null || page.status === 'success') && (
        <LinkButton
          label={`Mostrar mais (${formatNumber(first.total - next)} restantes)`}
          onPress={() => void loadMore()}
        />
      )}
    </>
  );
}

function UseRow({ use, onOpen }: { use: Use; onOpen: (item: SearchItem) => void }) {
  const item = toItem(use);
  const { quantity, level } = use;
  return (
    <AddressLink
      style={({ pressed }) => [styles.ingredient, pressed && styles.dimmed]}
      address={itemAddress(item)}
      onPress={() => onOpen(item)}
    >
      <ItemImage uri={item.iconUrl ?? null} size={sizes.ingredientImage} />
      <View style={styles.optionText}>
        <Text style={styles.ingredientName}>{item.name}</Text>
        <Text style={styles.detail}>{use.methods.map(methodName).join(', ')}</Text>
        {level !== null && <Text style={styles.detail}>{`Exige este item no +${level}`}</Text>}
      </View>
      {quantity !== null && (
        <Text style={styles.detail} accessibilityLabel={`usa ${formatNumber(quantity)} deste item`}>
          {`usa ${formatNumber(quantity)}`}
        </Text>
      )}
      <Icon name="seta" />
    </AddressLink>
  );
}
