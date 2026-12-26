import { useState } from 'react';
import { Text, View } from 'react-native';

import { formatNumber } from './format';
import { load, LOADING, type Loadable } from './loadable';
import { fetchSourcePlaces, type SourceGroup, type SourcePlaces } from './market';
import { Failure, LinkButton, Loading, SectionTitle } from './parts';
import { styles } from './styles';

const SOURCE_METHODS = [
  ['gathering', 'Coleta'],
  ['nodes', 'Produção em nodes'],
  ['vendors', 'Compra de NPC'],
];

export function ItemSources({ itemId, groups }: { itemId: number; groups: SourceGroup[] }) {
  const known = SOURCE_METHODS.flatMap(([method, title]) => {
    const group = groups.find((other) => other.method === method);
    return group ? [{ title, group }] : [];
  });
  if (known.length === 0) return null;
  return (
    <>
      <SectionTitle>Como conseguir</SectionTitle>
      {known.map(({ title, group }) => (
        <View key={group.method} style={styles.card}>
          <Text style={styles.cardTitle}>{title}</Text>
          <Places itemId={itemId} group={group} />
        </View>
      ))}
      <Text style={styles.note}>Pode haver outras formas de conseguir.</Text>
    </>
  );
}

/** O que se coleta, os lugares ou os NPCs. Os que faltam carregam só a pedido, em páginas. */
function Places({ itemId, group: { method, total, places: first } }: { itemId: number; group: SourceGroup }) {
  const [places, setPlaces] = useState(first);
  const [next, setNext] = useState<number | null>(first.length < total ? 0 : null);
  const [page, setPage] = useState<Loadable<SourcePlaces> | null>(null);

  async function loadMore() {
    if (next === null || page?.status === 'loading') return;
    setPage(LOADING);
    const loaded = await load(fetchSourcePlaces(itemId, method, next));
    setPage(loaded);
    if (loaded.status !== 'success') return;
    // A primeira página repete os lugares já à mostra.
    setPlaces([...new Set([...places, ...loaded.value.places])]);
    setNext(loaded.value.nextOffset);
  }

  return (
    <>
      {places.map((place) => (
        <View key={place} style={[styles.line, styles.divided]}>
          <Text style={styles.rowText}>{place}</Text>
        </View>
      ))}
      {page?.status === 'loading' && <Loading label="Carregando lugares" />}
      {page?.status === 'error' && <Failure error={page.error} onRetry={() => void loadMore()} />}
      {next !== null && (page === null || page.status === 'success') && (
        <View style={styles.divided}>
          <LinkButton
            label={
              next > 0
                ? `Mostrar mais (${formatNumber(total - next)} restantes)`
                : `Ver todos (${formatNumber(total)})`
            }
            centered
            onPress={() => void loadMore()}
          />
        </View>
      )}
    </>
  );
}
