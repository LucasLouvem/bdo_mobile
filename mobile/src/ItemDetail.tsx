import { useState } from 'react';
import { Text, View } from 'react-native';

import { EnhancementCard, ItemFacts } from './Facts';
import type { SearchItem } from './market';
import { FanNotice, Failure, ItemImage, LARGE_TITLE, Loading, SectionTitle } from './parts';
import { ItemRefRow, RecipeList } from './Recipes';
import { useLayout } from './layout';
import { isNotTraded, type Sheet } from './sheet';
import { ItemSources } from './Sources';
import { styles } from './styles';
import { isIngredient, ItemUses } from './Uses';
import { Versions } from './Versions';

// Há item com 25 receitas; além disto, ficam recolhidas.
const RECIPES_SHOWN = 3;

export function ItemDetail({
  sheet: { item, info, sources, recipes, uses, byproducts, market },
  onOpen,
  onRetryInfo,
  onRetrySources,
  onRetryRecipes,
  onRetryUses,
  onRetryMarket,
  onRetryByproducts,
}: {
  sheet: Sheet;
  onOpen: (item: SearchItem) => void;
  onRetryInfo: () => void;
  onRetrySources: () => void;
  onRetryRecipes: () => void;
  onRetryUses: () => void;
  onRetryMarket: () => void;
  onRetryByproducts: () => void;
}) {
  const details = info.status === 'success' ? info.value : null;
  const { nameEn } = details ?? item;
  // Em um link direto, o nome só chega com a ficha.
  const name = (details ?? item).name || (info.status === 'error' ? 'Item sem nome' : '');
  const [allRecipes, setAllRecipes] = useState(false);
  const recipeCount = allRecipes ? Infinity : RECIPES_SHOWN;
  const { sheetInColumns, stacked, sheetImage } = useLayout();
  const part = sheetInColumns ? styles.sheetColumn : styles.part;
  return (
    <>
      <View style={[styles.itemHeader, stacked && styles.itemHeaderStacked]}>
        <ItemImage uri={details?.iconUrl ?? item.iconUrl ?? null} size={sheetImage} />
        <View style={stacked ? styles.itemNamesStacked : styles.itemNames}>
          {name !== '' && (
            <Text
              style={styles.itemName}
              accessibilityRole="header"
              maxFontSizeMultiplier={LARGE_TITLE}
            >
              {name}
            </Text>
          )}
          {nameEn !== '' && nameEn !== name && <Text style={styles.itemNameEn}>{nameEn}</Text>}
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
          {/* 404: o jogo não tem o item, então não há o que mostrar. */}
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

          {/* Uma API anterior a esta seção responde 404. */}
          {!(uses.status === 'error' && uses.error.statusCode === 404) && (
            <SectionTitle>O que dá para fazer</SectionTitle>
          )}
          {uses.status === 'loading' && <Loading label="Carregando o que dá para fazer" />}
          {uses.status === 'error' && uses.error.statusCode !== 404 && (
            <Failure
              title="Informação indisponível no momento."
              error={uses.error}
              onRetry={onRetryUses}
            />
          )}
          {uses.status === 'success' && (
            <ItemUses
              itemId={item.id}
              first={uses.value}
              inOwnRecipe={recipes.status === 'success' && isIngredient(item.id, recipes.value)}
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
            <View style={styles.ingredients}>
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
      <FanNotice />
    </>
  );
}
