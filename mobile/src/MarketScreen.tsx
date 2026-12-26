import { useState } from 'react';
import {
  ActivityIndicator,
  Keyboard,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { fetchMarketItem, MarketError, parseItemId, type Enhancement, type MarketItem } from './market';

type State =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; item: MarketItem };

export default function MarketScreen() {
  const [text, setText] = useState('');
  const [state, setState] = useState<State>({ status: 'idle' });
  const loading = state.status === 'loading';

  async function search() {
    if (loading) return;
    const id = parseItemId(text);
    if (id === null) {
      setState({ status: 'error', message: 'Digite um ID válido, só com números. Exemplo: 16001.' });
      return;
    }
    Keyboard.dismiss();
    setState({ status: 'loading' });
    try {
      setState({ status: 'success', item: await fetchMarketItem(id) });
    } catch (error) {
      setState({
        status: 'error',
        message: error instanceof MarketError ? error.message : 'Algo deu errado. Tente de novo.',
      });
    }
  }

  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <Text style={styles.title} accessibilityRole="header">
          Mercado Central
        </Text>
        <Text style={styles.muted}>Consulte preços e estoque da América do Sul pelo ID do item.</Text>

        <Text style={styles.label}>ID do item</Text>
        <View style={styles.form}>
          <TextInput
            style={styles.input}
            value={text}
            onChangeText={setText}
            onSubmitEditing={search}
            placeholder="Ex.: 16001"
            placeholderTextColor={colors.muted}
            keyboardType="number-pad"
            returnKeyType="search"
            maxLength={10}
            editable={!loading}
            accessibilityLabel="ID do item"
          />
          <Pressable
            style={({ pressed }) => [styles.button, (pressed || loading) && styles.dimmed]}
            onPress={search}
            disabled={loading}
            accessibilityRole="button"
            accessibilityState={{ disabled: loading, busy: loading }}
          >
            <Text style={styles.buttonText}>Consultar</Text>
          </Pressable>
        </View>

        <View accessibilityLiveRegion="polite" style={styles.result}>
          {loading && (
            <ActivityIndicator color={colors.accent} size="large" accessibilityLabel="Consultando" />
          )}
          {state.status === 'error' && (
            <Text style={styles.error} accessibilityRole="alert">
              {state.message}
            </Text>
          )}
          {state.status === 'success' && <ItemResult item={state.item} />}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

function ItemResult({ item }: { item: MarketItem }) {
  return (
    <>
      <View>
        <Text style={styles.itemName} accessibilityRole="header">
          {item.name ?? 'Item sem nome'}
        </Text>
        <Text style={styles.muted}>ID {item.id}</Text>
      </View>
      {item.enhancements.map((entry) => (
        <EnhancementCard key={entry.sid} entry={entry} />
      ))}
    </>
  );
}

function EnhancementCard({ entry }: { entry: Enhancement }) {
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

function Row({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <View style={styles.row} accessible accessibilityLabel={`${label}: ${value}`}>
      <Text style={styles.muted}>{label}</Text>
      <Text style={[styles.value, highlight && styles.highlight]}>{value}</Text>
    </View>
  );
}

function enhancementLabel({ minEnhance, maxEnhance }: Enhancement): string {
  return minEnhance === maxEnhance
    ? `Aprimoramento +${minEnhance}`
    : `Aprimoramento +${minEnhance} a +${maxEnhance}`;
}

const formatNumber = (value: number) => value.toLocaleString('pt-BR');
const silver = (value: number) => `${formatNumber(value)} pratas`;
const formatDate = (iso: string) =>
  new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });

const colors = {
  background: '#10141b',
  surface: '#1a212c',
  border: '#5d6b7e',
  text: '#f1f4f8',
  muted: '#a3afbf',
  accent: '#efc566',
  error: '#ff9b8f',
};

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { padding: 20, gap: 8 },
  title: { color: colors.text, fontSize: 28, fontWeight: '700' },
  muted: { color: colors.muted, fontSize: 15 },
  label: { color: colors.text, fontSize: 15, fontWeight: '600', marginTop: 16 },
  form: { flexDirection: 'row', gap: 12 },
  input: {
    flex: 1,
    minWidth: 0,
    minHeight: 48,
    paddingHorizontal: 14,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    backgroundColor: colors.surface,
    color: colors.text,
    fontSize: 17,
  },
  button: {
    minHeight: 48,
    paddingHorizontal: 20,
    justifyContent: 'center',
    borderRadius: 10,
    backgroundColor: colors.accent,
  },
  dimmed: { opacity: 0.6 },
  buttonText: { color: colors.background, fontSize: 16, fontWeight: '700' },
  result: { marginTop: 16, gap: 12 },
  error: { color: colors.error, fontSize: 16 },
  itemName: { color: colors.text, fontSize: 22, fontWeight: '700' },
  card: { padding: 16, gap: 10, borderRadius: 12, backgroundColor: colors.surface },
  cardTitle: { color: colors.text, fontSize: 17, fontWeight: '700' },
  row: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  value: { color: colors.text, fontSize: 15, flexShrink: 1, textAlign: 'right' },
  highlight: { color: colors.accent, fontWeight: '700' },
});
