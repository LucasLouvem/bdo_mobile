import { useState } from 'react';
import { Text, View } from 'react-native';

import { formatDate, formatNumber, silver } from './format';
import type { Enhancement, ItemInfo } from './market';
import { LinkButton, Row } from './parts';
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
            <Text key={effect} style={styles.message}>
              {effect}
            </Text>
          ))}
        </View>
      )}
      {rows.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Atributos</Text>
          {rows.map(([label, value]) => (
            <Row key={label} label={label} value={value} />
          ))}
        </View>
      )}
      {classes.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Classes</Text>
          <Text style={styles.message}>{classes.join(', ')}</Text>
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
  return (
    <View style={styles.card}>
      {entry.maxEnhance > 0 && <Text style={styles.cardTitle}>{enhancementLabel(entry)}</Text>}
      <Row label="Preço base" value={silver(entry.basePrice)} highlight />
      <Row label="Em estoque" value={formatNumber(entry.currentStock)} />
      <Row label="Preço mínimo" value={silver(entry.priceMin)} />
      <Row label="Preço máximo" value={silver(entry.priceMax)} />
      <Row label="Total de vendas" value={formatNumber(entry.totalTrades)} />
      <Row
        label="Última venda"
        value={entry.lastSoldPrice === null ? 'Sem registro' : silver(entry.lastSoldPrice)}
      />
      {entry.lastSoldAt !== null && <Row label="Vendido em" value={formatDate(entry.lastSoldAt)} />}
    </View>
  );
}

function enhancementLabel({ minEnhance, maxEnhance }: Enhancement): string {
  return minEnhance === maxEnhance
    ? `Aprimoramento +${minEnhance}`
    : `Aprimoramento +${minEnhance} a +${maxEnhance}`;
}
