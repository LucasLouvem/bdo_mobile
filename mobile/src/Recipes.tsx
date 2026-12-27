import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { formatNumber } from './format';
import { Icon } from './Icon';
import type { ItemRef, Recipe, SearchItem } from './market';
import { distinctions, itemName, methodName } from './methods';
import { ItemImage, LinkButton, TextLink } from './parts';
import { styles } from './styles';
import { sizes } from './theme';

// Há item com 262 métodos; além disto, ficam recolhidos.
const SHOWN = 5;

/** O item citado, como a ficha dele o recebe. */
export function toItem(itemRef: ItemRef): SearchItem {
  const shown = itemName(itemRef);
  return { id: itemRef.id, name: shown, nameEn: itemRef.nameEn ?? shown, iconUrl: itemRef.iconUrl };
}

/** Uma receita aparece aberta; várias viram métodos numerados, que abrem e fecham. */
export function RecipeList({
  recipes,
  onOpen,
}: {
  recipes: Recipe[];
  onOpen: (item: SearchItem) => void;
}) {
  const [all, setAll] = useState(false);
  if (recipes.length === 0) return <Text style={styles.muted}>Este item não tem receita.</Text>;
  if (recipes.length === 1) return <OnlyRecipe recipe={recipes[0]} onOpen={onOpen} />;
  const details = distinctions(recipes);
  return (
    <>
      <View style={styles.methods}>
        {recipes.slice(0, all ? undefined : SHOWN).map((recipe, index) => (
          <Method
            key={recipe.ids[0]}
            number={index + 1}
            recipe={recipe}
            detail={details[index]}
            onOpen={onOpen}
          />
        ))}
      </View>
      {!all && recipes.length > SHOWN && (
        <LinkButton
          label={`Mostrar todos os ${formatNumber(recipes.length)} métodos`}
          onPress={() => setAll(true)}
        />
      )}
    </>
  );
}

function OnlyRecipe({ recipe, onOpen }: { recipe: Recipe; onOpen: (item: SearchItem) => void }) {
  return (
    <View style={styles.recipe}>
      <Text style={styles.recipeType}>{methodName(recipe)}</Text>
      {recipe.byproductOf && (
        <Principal label="Subproduto de" itemRef={recipe.byproductOf} onOpen={onOpen} />
      )}
      {lacksQuantity(recipe) && <Text style={styles.muted}>Quantidade não informada</Text>}
      <View style={styles.ingredients}>
        <Ingredients recipe={recipe} onOpen={onOpen} />
      </View>
    </View>
  );
}

function Method({
  number,
  recipe,
  detail,
  onOpen,
}: {
  number: number;
  recipe: Recipe;
  detail: string | null;
  onOpen: (item: SearchItem) => void;
}) {
  const [open, setOpen] = useState(false);
  const { byproductOf } = recipe;
  return (
    <View style={styles.method}>
      <Pressable
        style={({ pressed }) => [styles.methodHeader, pressed && styles.dimmed]}
        accessibilityRole="button"
        aria-expanded={open}
        onPress={() => setOpen(!open)}
      >
        <View style={styles.optionText}>
          <Text style={styles.ingredientName}>{`Método ${number}`}</Text>
          <Text style={styles.methodMode}>{methodName(recipe)}</Text>
          {detail && (
            <Text style={styles.detail} numberOfLines={1}>
              {detail}
            </Text>
          )}
          {byproductOf && (
            <Text style={styles.detail}>{`Subproduto de ${itemName(byproductOf)}`}</Text>
          )}
        </View>
        <Icon name={open ? 'recolher' : 'expandir'} />
      </Pressable>
      {open && (
        <>
          {byproductOf && (
            <View style={[styles.methodLine, styles.divided]}>
              <Principal label="Abrir" itemRef={byproductOf} onOpen={onOpen} />
            </View>
          )}
          {lacksQuantity(recipe) && (
            <View style={[styles.methodLine, styles.line, styles.divided]}>
              <Text style={styles.muted}>Quantidade não informada</Text>
            </View>
          )}
          <Ingredients recipe={recipe} inside onOpen={onOpen} />
        </>
      )}
    </View>
  );
}

const lacksQuantity = ({ ingredients }: Recipe) =>
  ingredients.some(({ quantity }) => quantity === null);

function Ingredients({
  recipe,
  inside,
  onOpen,
}: {
  recipe: Recipe;
  inside?: boolean;
  onOpen: (item: SearchItem) => void;
}) {
  return recipe.ingredients.map((ingredient, index) => (
    <ItemRefRow
      key={index}
      itemRef={ingredient}
      quantity={ingredient.quantity}
      level={ingredient.level}
      inside={inside}
      onOpen={onOpen}
    />
  ));
}

function Principal({
  label,
  itemRef,
  onOpen,
}: {
  label: string;
  itemRef: ItemRef;
  onOpen: (item: SearchItem) => void;
}) {
  const item = toItem(itemRef);
  return (
    <TextLink
      label={`${label} ${item.name}`}
      address={itemAddress(item)}
      onPress={() => onOpen(item)}
    />
  );
}

export function ItemRefRow({
  itemRef,
  quantity = null,
  level = null,
  inside = false,
  onOpen,
}: {
  itemRef: ItemRef;
  quantity?: number | null;
  level?: number | null;
  /** Dentro de um cartão, uma divisória no lugar da borda. */
  inside?: boolean;
  onOpen: (item: SearchItem) => void;
}) {
  const item = toItem(itemRef);
  return (
    <AddressLink
      style={({ pressed }) => [
        inside ? styles.ingredientInside : styles.ingredient,
        pressed && styles.dimmed,
      ]}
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
