import { Linking, Text, View } from 'react-native';

import { formatDate, formatNumber, silver } from './format';
import type { Enhancement, ItemInfo } from './market';
import { Row, TextLink } from './parts';
import { styles } from './styles';

export function ItemFacts({ info }: { info: ItemInfo }) {
  const { description, stats, classes, sourceUrl } = info;
  const rows = Object.entries(stats);
  return (
    <>
      {description && <Text style={styles.message}>{description}</Text>}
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
      {sourceUrl && (
        <TextLink
          label="Fonte: BDO Database"
          onPress={() => void Linking.openURL(sourceUrl).catch(() => undefined)}
          accessibilityRole="link"
          address={sourceUrl}
          external
        />
      )}
    </>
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
