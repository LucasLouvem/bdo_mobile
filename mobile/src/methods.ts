import { formatNumber } from './format';
import type { Ingredient, Recipe } from './market';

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

export const itemName = ({ name, nameEn }: { name: string | null; nameEn: string | null }) =>
  name ?? nameEn ?? 'Item sem nome';

/** O que distingue cada receita das outras de mesmo modo; nulo quando o modo já basta. */
export function distinctions(recipes: Recipe[]): (string | null)[] {
  const sameMode = groupBy(recipes, methodName);
  const sameItems = groupBy(recipes, (recipe) => `${methodName(recipe)} ${itemsOf(recipe)}`);
  return recipes.map((recipe) => {
    const others = sameMode.get(methodName(recipe)) ?? [];
    if (others.length < 2) return null;
    // As que levam os mesmos itens só diferem em quantidade ou aprimoramento.
    const twins = sameItems.get(`${methodName(recipe)} ${itemsOf(recipe)}`) ?? [];
    const terms = recipe.ingredients.flatMap((ingredient) => {
      const inTwins = twins.map((twin) => find(twin, ingredient.id));
      const amount = inTwins.some((twin) => twin?.quantity !== ingredient.quantity);
      const level = inTwins.some((twin) => (twin?.level ?? null) !== (ingredient.level ?? null));
      const own = others.some((other) => !find(other, ingredient.id));
      return own || amount || level ? [describe(ingredient, amount, level)] : [];
    });
    if (terms.length > 0) return `com ${terms.join(', ')}`;
    return twins.length < others.length ? 'só com os ingredientes em comum' : null;
  });
}

function describe(ingredient: Ingredient, amount: boolean, level: boolean): string {
  let text = itemName(ingredient);
  if (level && ingredient.level != null) text += ` +${ingredient.level}`;
  if (!amount) return text;
  return ingredient.quantity === null
    ? `${text} em quantidade não informada`
    : `${formatNumber(ingredient.quantity)}× ${text}`;
}

const find = (recipe: Recipe, id: number) => recipe.ingredients.find((other) => other.id === id);

const itemsOf = ({ ingredients }: Recipe) => ingredients.map(({ id }) => id).sort().join(' ');

function groupBy<T>(values: T[], keyOf: (value: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const value of values) {
    const group = groups.get(keyOf(value));
    if (group) group.push(value);
    else groups.set(keyOf(value), [value]);
  }
  return groups;
}
