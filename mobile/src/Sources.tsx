import { useState } from 'react';
import { Text, View } from 'react-native';

import { formatNumber } from './format';
import { load, LOADING, type Loadable } from './loadable';
import {
  fetchSourcePlaces,
  type SourceGroup,
  type SourceMethod,
  type SourcePlaces,
} from './market';
import { Failure, LinkButton, Loading, SectionTitle } from './parts';
import { styles } from './styles';

// O Minério de Ferro tem 11 origens de coleta.
const ORIGINS_SHOWN = 3;

const SOURCE_METHODS: [SourceMethod, string][] = [
  ['fishing', 'Pesca'],
  ['gathering', 'Coleta'],
  ['hunting', 'Caça'],
  ['nodes', 'Produção em nodes'],
  ['vendors', 'Compra de NPC'],
];

export function ItemSources({ itemId, groups }: { itemId: number; groups: SourceGroup[] }) {
  return (
    <>
      <SectionTitle>Como conseguir</SectionTitle>
      {SOURCE_METHODS.map(([method, title]) => {
        const sameMethod = groups.filter((group) => group.method === method);
        if (sameMethod.length === 0) return null;
        return <SourceCard key={method} itemId={itemId} title={title} groups={sameMethod} />;
      })}
      <Text style={styles.note}>Dados do servidor NA/EU. Pode haver outros lugares.</Text>
    </>
  );
}

function SourceCard({
  itemId,
  title,
  groups,
}: {
  itemId: number;
  title: string;
  groups: SourceGroup[];
}) {
  const [expanded, setExpanded] = useState(false);
  return (
    <View style={styles.card}>
      <Text style={styles.cardTitle}>{title}</Text>
      {(expanded ? groups : groups.slice(0, ORIGINS_SHOWN)).map((group) => (
        <Places key={group.origin?.nameEn ?? group.method} itemId={itemId} group={group} />
      ))}
      {!expanded && groups.length > ORIGINS_SHOWN && (
        <LinkButton
          label={`Mostrar todas as ${groups.length} origens`}
          onPress={() => setExpanded(true)}
        />
      )}
    </View>
  );
}

/** Lugares de uma forma ou origem. Os que faltam carregam só a pedido, em páginas. */
function Places({ itemId, group }: { itemId: number; group: SourceGroup }) {
  const { origin, total } = group;
  const [places, setPlaces] = useState(group.places);
  const [unnamed, setUnnamed] = useState(0);
  const [next, setNext] = useState<number | null>(group.places.length < total ? 0 : null);
  const [page, setPage] = useState<Loadable<SourcePlaces> | null>(null);

  async function loadMore() {
    if (next === null || page?.status === 'loading') return;
    setPage(LOADING);
    const loaded = await load(fetchSourcePlaces(itemId, group, next));
    setPage(loaded);
    if (loaded.status !== 'success') return;
    // A primeira página repete os lugares já à mostra.
    setPlaces([...new Set([...places, ...loaded.value.places])]);
    setUnnamed(unnamed + loaded.value.unnamed);
    setNext(loaded.value.nextOffset);
  }

  return (
    <View style={styles.places}>
      {origin && <Text style={styles.message}>{origin.name}</Text>}
      {origin && origin.nameEn !== origin.name && <Text style={styles.muted}>{origin.nameEn}</Text>}
      {places.map((place) => (
        <Text key={place} style={styles.place}>
          {place}
        </Text>
      ))}
      {next === null && unnamed > 0 && (
        <Text style={styles.muted}>
          {unnamed === 1
            ? '1 ponto sem lugar informado'
            : `${formatNumber(unnamed)} pontos sem lugar informado`}
        </Text>
      )}
      {page?.status === 'loading' && <Loading label="Carregando lugares" />}
      {page?.status === 'error' && <Failure error={page.error} onRetry={() => void loadMore()} />}
      {next !== null && (page === null || page.status === 'success') && (
        <LinkButton label={morePlacesLabel(group, next)} onPress={() => void loadMore()} />
      )}
    </View>
  );
}

function morePlacesLabel({ method, total }: SourceGroup, next: number): string {
  if (next > 0) return `Mostrar mais (${formatNumber(total - next)} restantes)`;
  if (method === 'hunting') return `Ver todas (${formatNumber(total)})`;
  if (method !== 'nodes') return `Ver todos (${formatNumber(total)})`;
  return total === 1 ? 'Ver o ponto' : `Ver os ${formatNumber(total)} pontos`;
}
