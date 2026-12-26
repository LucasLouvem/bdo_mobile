import { createContext, Fragment, use, useEffect, useEffectEvent, useRef, useState } from 'react';
import { Text, View } from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { formatNumber } from './format';
import { load } from './loadable';
import { fetchIcons, MAX_ICONS, type ItemRef, type Recipe, type SearchItem } from './market';
import { ItemImage, LinkButton, TextLink } from './parts';
import { styles } from './styles';

// Cada imagem que falta custa uma leitura na fonte.
const ICONS_PER_SHEET = 60;

/** Imagens que chegam depois da receita, por ID. */
export const Icons = createContext<Record<number, string>>({});

/** Pede, uma única vez, as imagens dos itens à mostra que vieram sem. */
export function useMissingIcons(refs: ItemRef[]): Record<number, string> {
  const [icons, setIcons] = useState<Record<number, string>>({});
  const asked = useRef(new Set<number>());
  const missing = refs.flatMap(({ id, iconUrl }) => (id !== null && !iconUrl ? [id] : []));

  const ask = useEffectEvent(() => {
    const ids = [...new Set(missing)]
      .filter((id) => !asked.current.has(id))
      .slice(0, ICONS_PER_SHEET - asked.current.size);
    for (let start = 0; start < ids.length; start += MAX_ICONS) {
      const batch = ids.slice(start, start + MAX_ICONS);
      batch.forEach((id) => asked.current.add(id));
      // Sem a imagem, fica o ícone padrão.
      void load(fetchIcons(batch)).then((found) => {
        if (found.status === 'success') setIcons((current) => ({ ...current, ...found.value }));
      });
    }
  });
  const key = missing.join();
  useEffect(() => ask(), [key]);
  return icons;
}

export const recipeRefs = ({ ingredients, byproductOf }: Recipe): ItemRef[] => [
  ...(byproductOf ? [byproductOf] : []),
  ...ingredients.flatMap((ingredient) => [ingredient, ...(ingredient.alternatives ?? [])]),
];

/** O item citado, com a imagem que tiver chegado. */
function useItemRef(itemRef: ItemRef) {
  const icons = use(Icons);
  const { id, name, nameEn } = itemRef;
  const shown = name ?? nameEn ?? 'Item sem nome';
  const iconUrl = itemRef.iconUrl ?? (id === null ? null : (icons[id] ?? null));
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
  THINNING: 'Diluição',
  GUILD: 'Fabricação da Guilda',
  ROYALGIFT_COOK: 'Culinária Imperial',
  ROYALGIFT_ALCHEMY: 'Alquimia Imperial',
};

/** Numera só os títulos que se repetem, como Culinária 1 e Culinária 2. */
function recipeTitles(recipes: Recipe[]): string[] {
  const names = recipes.map(({ type }) => RECIPE_TYPES[type] ?? 'Produção');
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
        <View key={recipe.ids[0]} style={styles.card}>
          <Text style={styles.cardTitle}>{titles[position]}</Text>
          {recipe.byproductOf && <Principal itemRef={recipe.byproductOf} onOpen={onOpen} />}
          {recipe.ingredients.map((ingredient, index) => (
            <Fragment key={index}>
              {[ingredient, ...(ingredient.alternatives ?? [])].map((option, choice) => (
                <Fragment key={choice}>
                  {choice > 0 && <Text style={styles.or}>ou</Text>}
                  <ItemRefRow itemRef={option} quantity={ingredient.quantity} onOpen={onOpen} />
                </Fragment>
              ))}
            </Fragment>
          ))}
        </View>
      ))}
      {recipes.length > shown && (
        <LinkButton label={`Mostrar todas as ${recipes.length} receitas`} onPress={onShowAll} />
      )}
    </>
  );
}

function Principal({ itemRef, onOpen }: { itemRef: ItemRef; onOpen: (item: SearchItem) => void }) {
  const { id, ...shown } = useItemRef(itemRef);
  const label = `Subproduto de ${shown.name}`;
  if (id === null) return <Text style={styles.message}>{label}</Text>;
  const item = { id, ...shown };
  return <TextLink label={label} address={itemAddress(item)} onPress={() => onOpen(item)} />;
}

export function ItemRefRow({
  itemRef,
  quantity,
  onOpen,
}: {
  itemRef: ItemRef;
  quantity?: number;
  onOpen: (item: SearchItem) => void;
}) {
  const { id, name, nameEn, iconUrl } = useItemRef(itemRef);
  const content = (
    <>
      <ItemImage uri={iconUrl} size={36} />
      <View style={styles.optionText}>
        <Text style={id === null ? styles.message : styles.linkText}>{name}</Text>
        {nameEn !== name && <Text style={styles.muted}>{nameEn}</Text>}
      </View>
      {quantity !== undefined && <Text style={styles.value}>{formatNumber(quantity)}×</Text>}
    </>
  );
  if (id === null) return <View style={styles.ingredient}>{content}</View>;
  return (
    <AddressLink
      style={({ pressed }) => [styles.ingredient, pressed && styles.dimmed]}
      address={itemAddress({ id, name })}
      onPress={() => onOpen({ id, name, nameEn, iconUrl })}
    >
      {content}
    </AddressLink>
  );
}
