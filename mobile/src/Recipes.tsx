import { Fragment } from 'react';
import { Text, View } from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { formatNumber } from './format';
import { Icon } from './Icon';
import type { ItemRef, Recipe, SearchItem } from './market';
import { ItemImage, LinkButton, TextLink } from './parts';
import { styles } from './styles';
import { sizes } from './theme';

/** O item citado, como a ficha dele o recebe. */
export function toItem({ id, name, nameEn, iconUrl }: ItemRef): SearchItem {
  const shown = name ?? nameEn ?? 'Item sem nome';
  return { id, name: shown, nameEn: nameEn ?? shown, iconUrl };
}

// Termos do jogo em português; a origem de cada um está no README.
const RECIPE_TYPES: Record<string, string> = {
  HEAT: 'Aquecimento',
  GRIND: 'Moagem',
  HOUSE: 'Oficina',
  COOK: 'Culinária',
  SIMPLE_ALCHEMY: 'Alquimia Simples',
  SIMPLE_COOK: 'Culinária Simples',
  ALCHEMY: 'Alquimia',
  CRAFT: 'Fabricação',
  DRY: 'Desidratação',
  FIREWOOD: 'Corte de Madeira',
  SHAKE: 'Agitação',
  THINNING: 'Filtragem',
  GUILD: 'Fabricação da Guilda',
  ROYALGIFT_COOK: 'Culinária Imperial',
  ROYALGIFT_ALCHEMY: 'Alquimia Imperial',
};

/** O nome da oficina ou o tipo. */
export const methodName = ({ type, station }: { type: string; station: string | null }) =>
  station ?? RECIPE_TYPES[type] ?? 'Produção';

/** Numera só os que se repetem, como Culinária 1 e Culinária 2. */
function recipeTitles(recipes: Recipe[]): string[] {
  const names = recipes.map(methodName);
  return names.map((name, index) => {
    if (names.indexOf(name) === names.lastIndexOf(name)) return name;
    return `${name} ${names.slice(0, index + 1).filter((other) => other === name).length}`;
  });
}

export function RecipeList({
  recipes,
  shown,
  onShowAll,
  onOpen,
}: {
  recipes: Recipe[];
  shown: number;
  onShowAll: () => void;
  onOpen: (item: SearchItem) => void;
}) {
  if (recipes.length === 0) return <Text style={styles.muted}>Este item não tem receita.</Text>;
  const titles = recipeTitles(recipes);
  return (
    <>
      {recipes.slice(0, shown).map((recipe, position) => (
        <View key={recipe.ids[0]} style={[styles.recipe, position === 0 && styles.firstRecipe]}>
          <Text style={styles.recipeType}>{titles[position]}</Text>
          {recipe.byproductOf && <Principal itemRef={recipe.byproductOf} onOpen={onOpen} />}
          {recipe.ingredients.some(({ quantity }) => quantity === null) && (
            <Text style={styles.muted}>Quantidade não informada</Text>
          )}
          <View style={styles.ingredients}>
            {recipe.ingredients.map((ingredient, index) => (
              <Fragment key={index}>
                {[ingredient, ...(ingredient.alternatives ?? [])].map((option, choice) => (
                  <Fragment key={choice}>
                    {choice > 0 && <Text style={styles.or}>ou</Text>}
                    <ItemRefRow
                      itemRef={option}
                      quantity={ingredient.quantity}
                      level={ingredient.level}
                      onOpen={onOpen}
                    />
                  </Fragment>
                ))}
              </Fragment>
            ))}
          </View>
        </View>
      ))}
      {recipes.length > shown && (
        <LinkButton label={`Mostrar todas as ${recipes.length} receitas`} onPress={onShowAll} />
      )}
    </>
  );
}

function Principal({ itemRef, onOpen }: { itemRef: ItemRef; onOpen: (item: SearchItem) => void }) {
  const item = toItem(itemRef);
  return (
    <TextLink
      label={`Subproduto de ${item.name}`}
      address={itemAddress(item)}
      onPress={() => onOpen(item)}
    />
  );
}

export function ItemRefRow({
  itemRef,
  quantity = null,
  level = null,
  onOpen,
}: {
  itemRef: ItemRef;
  quantity?: number | null;
  level?: number | null;
  onOpen: (item: SearchItem) => void;
}) {
  const item = toItem(itemRef);
  return (
    <AddressLink
      style={({ pressed }) => [styles.ingredient, pressed && styles.dimmed]}
      address={itemAddress(item)}
      onPress={() => onOpen(item)}
    >
      <ItemImage uri={item.iconUrl ?? null} size={sizes.ingredientImage} />
      <View style={styles.optionText}>
        <Text style={styles.ingredientName}>{item.name}</Text>
        {item.nameEn !== item.name && <Text style={styles.detail}>{item.nameEn}</Text>}
        {level !== null && <Text style={styles.detail}>{`Aprimoramento +${level}`}</Text>}
      </View>
      {quantity !== null && <Text style={styles.quantity}>{formatNumber(quantity)}×</Text>}
      <Icon name="seta" />
    </AddressLink>
  );
}
