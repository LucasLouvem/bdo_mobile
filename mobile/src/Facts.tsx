import { useState } from 'react';
import { Text, View } from 'react-native';

import { formatDate, formatNumber, silver } from './format';
import type { Enhancement, ItemInfo } from './market';
import { LARGE_TITLE, LinkButton, Row } from './parts';
import { styles } from './styles';

export function ItemFacts({ info }: { info: ItemInfo }) {
  const { description, effects = [], stats, classes, source } = info;
  const rows = Object.entries(stats);
  return (
    <>
      {description && <Description text={description} />}
      {effects.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Outros efeitos</Text>
          {effects.map((effect) => (
            <View key={effect} style={[styles.line, styles.divided]}>
              <Text style={styles.rowText}>{effect}</Text>
            </View>
          ))}
        </View>
      )}
      {rows.length > 0 && (
        <View style={styles.rows}>
          {rows.map(([label, value]) => (
            <Row key={label} label={label} value={value} divided />
          ))}
        </View>
      )}
      {classes.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Classes</Text>
          <Text style={[styles.classes, styles.divided]}>{classes.join(', ')}</Text>
        </View>
      )}
      {source && <Text style={styles.note}>{`Fonte: ${source}`}</Text>}
    </>
  );
}

// Um texto pouco maior que o começo aparece inteiro: esconder duas linhas não ajuda.
const WHOLE = { characters: 320, lines: 8 };
const BEGINNING = { characters: 240, lines: 6 };

/** O começo de um texto longo, sem cortar palavra; nulo se ele couber inteiro. */
function beginningOf(text: string): string | null {
  const lines = text.split('\n');
  if (text.length <= WHOLE.characters && lines.length <= WHOLE.lines) return null;
  let start = lines.slice(0, BEGINNING.lines).join('\n');
  if (start.length > BEGINNING.characters) {
    start = start.slice(0, BEGINNING.characters).replace(/\s+\S*$/, '');
  }
  return `${start.replace(/[\s.,;:]+$/, '')}…`;
}

function Description({ text }: { text: string }) {
  const [expanded, setExpanded] = useState(false);
  const beginning = expanded ? null : beginningOf(text);
  return (
    <View>
      <Text style={styles.message}>{beginning ?? text}</Text>
      {beginning && <LinkButton label="Ver mais" onPress={() => setExpanded(true)} />}
    </View>
  );
}

export function EnhancementCard({ entry }: { entry: Enhancement }) {
  const rows: [string, string][] = [
    ['Em estoque', formatNumber(entry.currentStock)],
    ['Preço mínimo', silver(entry.priceMin)],
    ['Preço máximo', silver(entry.priceMax)],
    ['Total de vendas', formatNumber(entry.totalTrades)],
    ['Última venda', entry.lastSoldPrice === null ? 'Sem registro' : silver(entry.lastSoldPrice)],
  ];
  if (entry.lastSoldAt !== null) rows.push(['Vendido em', formatDate(entry.lastSoldAt)]);
  const price = silver(entry.basePrice);
  return (
    <View style={styles.enhancement}>
      {entry.maxEnhance > 0 && <Text style={styles.recipeType}>{enhancementLabel(entry)}</Text>}
      <View style={styles.priceCard} accessible accessibilityLabel={`Preço base: ${price}`}>
        <Text style={styles.priceLabel}>Preço base</Text>
        <Text style={styles.price} maxFontSizeMultiplier={LARGE_TITLE}>
          {price}
        </Text>
      </View>
      <View style={styles.card}>
        {rows.map(([label, value], index) => (
          <Row key={label} label={label} value={value} divided={index > 0} />
        ))}
      </View>
    </View>
  );
}

function enhancementLabel({ minEnhance, maxEnhance }: Enhancement): string {
  return minEnhance === maxEnhance
    ? `Aprimoramento +${minEnhance}`
    : `Aprimoramento +${minEnhance} a +${maxEnhance}`;
}
