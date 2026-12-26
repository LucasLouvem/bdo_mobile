import { useState } from 'react';
import { Text, View } from 'react-native';

import { EnhancementCard, ItemFacts } from './Facts';
import type { SearchItem } from './market';
import { Failure, ItemImage, LinkButton, Loading, SectionTitle } from './parts';
import { Icons, ItemRefRow, RecipeList, recipeRefs, useMissingIcons } from './Recipes';
import { useLayout } from './layout';
import { isNotTraded, type Sheet } from './sheet';
import { ItemSources } from './Sources';
import { styles } from './styles';
import { Versions } from './Versions';

// Há item com 25 receitas; além disto, ficam recolhidas.
const RECIPES_SHOWN = 3;

export function ItemDetail({
  sheet: { item, info, sources, recipes, byproducts, market },
  onBack,
  onOpen,
  onRetryInfo,
  onRetrySources,
  onRetryRecipes,
  onRetryMarket,
  onRetryByproducts,
}: {
  sheet: Sheet;
  onBack: () => void;
  onOpen: (item: SearchItem) => void;
  onRetryInfo: () => void;
  onRetrySources: () => void;
  onRetryRecipes: () => void;
  onRetryMarket: () => void;
  onRetryByproducts: () => void;
}) {
  const details = info.status === 'success' ? info.value : null;
  const { nameEn } = details ?? item;
  // Em um link direto, o nome só chega com a ficha.
  const name = (details ?? item).name || (info.status === 'error' ? 'Item sem nome' : '');
  const [allRecipes, setAllRecipes] = useState(false);
  const recipeCount = allRecipes ? Infinity : RECIPES_SHOWN;
  const { sheetInColumns } = useLayout();
  const part = sheetInColumns ? styles.sheetColumn : styles.part;
  const icons = useMissingIcons([
    ...(recipes.status === 'success' ? recipes.value.slice(0, recipeCount).flatMap(recipeRefs) : []),
    ...(byproducts?.status === 'success' ? byproducts.value : []),
  ]);
  return (
    <Icons value={icons}>
      <LinkButton label="Voltar" onPress={onBack} />

      <View style={styles.itemHeader}>
        <ItemImage uri={details?.iconUrl ?? item.iconUrl ?? null} size={72} />
        <View style={styles.optionText}>
          {name !== '' && (
            <Text style={styles.itemName} accessibilityRole="header">
              {name}
            </Text>
          )}
          {nameEn !== '' && nameEn !== name && <Text style={styles.muted}>{nameEn}</Text>}
          {details?.category && <Text style={styles.category}>{details.category}</Text>}
        </View>
      </View>

      <View style={sheetInColumns ? styles.sheetColumns : styles.part}>
        <View style={part}>
          {info.status === 'loading' && <Loading label="Carregando detalhes" />}
          {info.status === 'error' && (
            <Failure
              title="Detalhes do item indisponíveis no momento."
              error={info.error}
              onRetry={onRetryInfo}
            />
          )}
          {details && <ItemFacts info={details} />}

          {sources.status === 'success' && sources.value.length > 0 && (
            <ItemSources itemId={item.id} groups={sources.value} />
          )}
          {/* 404: a fonte não tem o item, então não há o que mostrar. */}
          {sources.status === 'error' && sources.error.statusCode !== 404 && (
            <>
              <SectionTitle>Como conseguir</SectionTitle>
              <Failure
                title="Informação indisponível no momento."
                error={sources.error}
                onRetry={onRetrySources}
              />
            </>
          )}
        </View>

        <View style={part}>
          <SectionTitle>Receita</SectionTitle>
          {recipes.status === 'loading' && <Loading label="Carregando receita" />}
          {recipes.status === 'error' && (
            <Failure
              title="Receita indisponível no momento."
              error={recipes.error}
              onRetry={onRetryRecipes}
            />
          )}
          {recipes.status === 'success' && (
            <RecipeList
              recipes={recipes.value}
              shown={recipeCount}
              onShowAll={() => setAllRecipes(true)}
              onOpen={onOpen}
            />
          )}

          {byproducts && <SectionTitle>Subprodutos</SectionTitle>}
          {byproducts?.status === 'loading' && <Loading label="Carregando subprodutos" />}
          {byproducts?.status === 'error' && (
            <Failure
              title="Subprodutos indisponíveis no momento."
              error={byproducts.error}
              onRetry={onRetryByproducts}
            />
          )}
          {byproducts?.status === 'success' && (
            <View style={styles.card}>
              {byproducts.value.map((byproduct, index) => (
                <ItemRefRow key={index} itemRef={byproduct} onOpen={onOpen} />
              ))}
            </View>
          )}

          <SectionTitle>Mercado</SectionTitle>
          {market.status === 'loading' && <Loading label="Carregando preços" />}
          {market.status === 'error' &&
            (isNotTraded(market.error) ? (
              <Text style={styles.muted}>{market.error.message}</Text>
            ) : (
              <Failure
                title="Preços indisponíveis no momento."
                error={market.error}
                onRetry={onRetryMarket}
              />
            ))}
          {market.status === 'success' &&
            market.value.map((entry) => <EnhancementCard key={entry.sid} entry={entry} />)}

          {details && (details.versions ?? 1) > 1 && <Versions info={details} onOpen={onOpen} />}
        </View>
      </View>
    </Icons>
  );
}
