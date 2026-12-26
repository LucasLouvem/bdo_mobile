import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Keyboard,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type FlatListInstance,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import {
  fetchMarketItem,
  MarketError,
  MAX_QUERY_LENGTH,
  searchItems,
  type Enhancement,
  type SearchItem,
} from './market';

// A API devolve todos os resultados; a lista cresce de página em página.
const PAGE_SIZE = 30;

type State =
  | { status: 'idle' }
  | { status: 'searching' }
  | { status: 'searchError'; message: string }
  | { status: 'results'; results: SearchItem[]; visible: number }
  | { status: 'detail'; list: ListState; item: SearchItem; detail: Detail };

type ListState = Extract<State, { status: 'results' }>;

type Detail =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; enhancements: Enhancement[] };

export default function MarketScreen() {
  const [query, setQuery] = useState('');
  const [state, setState] = useState<State>({ status: 'idle' });
  const scroll = useRef<FlatListInstance>(null);
  // Só a ação mais recente pode mudar a tela; respostas antigas são ignoradas.
  const lastAction = useRef(0);
  const searching = state.status === 'searching';

  function show(next: State) {
    lastAction.current += 1;
    setState(next);
    scroll.current?.scrollToOffset({ offset: 0, animated: false });
    return lastAction.current;
  }

  async function search() {
    if (searching) return;
    const name = query.trim();
    if (!name) {
      show({ status: 'searchError', message: 'Digite o nome de um item para buscar.' });
      return;
    }
    Keyboard.dismiss();
    const action = show({ status: 'searching' });
    let next: State;
    try {
      next = { status: 'results', results: await searchItems(name), visible: PAGE_SIZE };
    } catch (error) {
      next = { status: 'searchError', message: errorMessage(error) };
    }
    if (action === lastAction.current) setState(next);
  }

  async function select(item: SearchItem, list: ListState) {
    Keyboard.dismiss();
    const action = show({ status: 'detail', list, item, detail: { status: 'loading' } });
    let detail: Detail;
    try {
      const { enhancements } = await fetchMarketItem(item.id);
      detail = { status: 'success', enhancements };
    } catch (error) {
      detail = { status: 'error', message: errorMessage(error) };
    }
    if (action === lastAction.current) setState({ status: 'detail', list, item, detail });
  }

  const list = state.status === 'results' ? state : null;

  function showMore() {
    if (list && list.visible < list.results.length) {
      setState({ ...list, visible: list.visible + PAGE_SIZE });
    }
  }

  const header = (
    <View style={styles.header}>
      <Text style={styles.title} accessibilityRole="header">
        Mercado Central
      </Text>
      <Text style={styles.muted}>Consulte preços e estoque da América do Sul pelo nome do item.</Text>

      <Text style={styles.label}>Nome do item</Text>
      <View style={styles.form}>
        <TextInput
          style={styles.input}
          value={query}
          onChangeText={setQuery}
          onSubmitEditing={search}
          placeholder="Em português ou inglês"
          placeholderTextColor={colors.muted}
          autoCapitalize="none"
          autoCorrect={false}
          returnKeyType="search"
          maxLength={MAX_QUERY_LENGTH}
          editable={!searching}
          accessibilityLabel="Nome do item, em português ou inglês"
        />
        <Pressable
          style={({ pressed }) => [styles.button, (pressed || searching) && styles.dimmed]}
          onPress={search}
          disabled={searching}
          accessibilityRole="button"
          accessibilityState={{ disabled: searching, busy: searching }}
        >
          <Text style={styles.buttonText}>Buscar</Text>
        </Pressable>
      </View>

      <View accessibilityLiveRegion="polite" style={styles.result}>
        {searching && <Loading label="Buscando itens" />}
        {state.status === 'searchError' && <ErrorText message={state.message} />}
        {list && <Text style={styles.message}>{resultsMessage(list.results.length)}</Text>}
        {state.status === 'detail' && (
          <ItemDetail item={state.item} detail={state.detail} onBack={() => show(state.list)} />
        )}
      </View>
    </View>
  );

  return (
    <SafeAreaView style={styles.screen}>
      <FlatList
        ref={scroll}
        data={list ? list.results.slice(0, list.visible) : []}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => (
          <ResultRow item={item} onPress={() => list && select(item, list)} />
        )}
        ListHeaderComponent={header}
        ListFooterComponent={
          list && list.visible < list.results.length ? (
            <Pressable
              style={({ pressed }) => [styles.link, pressed && styles.dimmed]}
              onPress={showMore}
              accessibilityRole="button"
            >
              <Text style={styles.linkText}>
                Mostrar mais ({formatNumber(list.results.length - list.visible)} restantes)
              </Text>
            </Pressable>
          ) : undefined
        }
        onEndReached={showMore}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
      />
    </SafeAreaView>
  );
}

function resultsMessage(count: number): string {
  if (count === 0) {
    return 'Nenhum item encontrado com esse nome. Confira a escrita ou use só parte do nome.';
  }
  return count === 1
    ? '1 item encontrado. Toque nele para ver preços e estoque.'
    : `${formatNumber(count)} itens encontrados. Toque em um para ver preços e estoque.`;
}

function errorMessage(error: unknown): string {
  return error instanceof MarketError ? error.message : 'Algo deu errado. Tente de novo.';
}

function Loading({ label }: { label: string }) {
  return <ActivityIndicator color={colors.accent} size="large" accessibilityLabel={label} />;
}

function ErrorText({ message }: { message: string }) {
  return (
    <Text style={styles.error} accessibilityRole="alert">
      {message}
    </Text>
  );
}

function ResultRow({ item, onPress }: { item: SearchItem; onPress: () => void }) {
  return (
    <Pressable
      style={({ pressed }) => [styles.option, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Text style={styles.cardTitle}>{item.name}</Text>
      {item.nameEn !== item.name && <Text style={styles.muted}>{item.nameEn}</Text>}
    </Pressable>
  );
}

function ItemDetail({
  item,
  detail,
  onBack,
}: {
  item: SearchItem;
  detail: Detail;
  onBack: () => void;
}) {
  return (
    <>
      <Pressable
        style={({ pressed }) => [styles.link, pressed && styles.dimmed]}
        onPress={onBack}
        accessibilityRole="button"
      >
        <Text style={styles.linkText}>Voltar aos resultados</Text>
      </Pressable>
      <View>
        <Text style={styles.itemName} accessibilityRole="header">
          {item.name}
        </Text>
        {item.nameEn !== item.name && <Text style={styles.muted}>{item.nameEn}</Text>}
      </View>
      {detail.status === 'loading' && <Loading label="Carregando preços" />}
      {detail.status === 'error' && <ErrorText message={detail.message} />}
      {detail.status === 'success' &&
        detail.enhancements.map((entry) => <EnhancementCard key={entry.sid} entry={entry} />)}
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
  content: { padding: 20, gap: 12 },
  header: { gap: 8 },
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
  message: { color: colors.text, fontSize: 16 },
  option: {
    minHeight: 48,
    padding: 16,
    gap: 4,
    justifyContent: 'center',
    borderRadius: 12,
    backgroundColor: colors.surface,
  },
  link: { minHeight: 48, justifyContent: 'center', alignSelf: 'flex-start' },
  linkText: { color: colors.accent, fontSize: 16, fontWeight: '600' },
  itemName: { color: colors.text, fontSize: 22, fontWeight: '700' },
  card: { padding: 16, gap: 10, borderRadius: 12, backgroundColor: colors.surface },
  cardTitle: { color: colors.text, fontSize: 17, fontWeight: '700' },
  row: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  value: { color: colors.text, fontSize: 15, flexShrink: 1, textAlign: 'right' },
  highlight: { color: colors.accent, fontWeight: '700' },
});
