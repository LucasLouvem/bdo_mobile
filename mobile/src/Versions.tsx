import { useState } from 'react';
import { Text, View } from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { formatNumber } from './format';
import { Icon } from './Icon';
import { load, LOADING, type Loadable } from './loadable';
import {
  fetchVersions,
  type ItemInfo,
  type ItemVersion,
  type SearchItem,
  type VersionsPage,
} from './market';
import { Failure, LinkButton, Loading, Row, SectionTitle } from './parts';
import { styles } from './styles';

/** Outros registros com os mesmos nomes. Carregam só a pedido, em páginas. */
export function Versions({ info, onOpen }: { info: ItemInfo; onOpen: (item: SearchItem) => void }) {
  const [versions, setVersions] = useState<ItemVersion[]>([]);
  const [page, setPage] = useState<Loadable<VersionsPage> | null>(null);
  const loading = page?.status === 'loading';
  const total = page?.status === 'success' ? page.value.total : (info.versions ?? 1) - 1;

  async function loadMore() {
    if (loading) return;
    setPage(LOADING);
    const next = await load(fetchVersions(info.id, versions.length));
    if (next.status === 'success') setVersions([...versions, ...next.value.versions]);
    setPage(next);
  }

  return (
    <>
      <SectionTitle>Mesmo nome no jogo</SectionTitle>
      {versions.map((version, index) => (
        <AddressLink
          key={version.id}
          style={({ pressed }) => [styles.version, pressed && styles.dimmed]}
          address={itemAddress(version)}
          onPress={() => onOpen(version)}
        >
          <View style={styles.optionText}>
            <Text style={styles.optionName}>Versão {index + 2}</Text>
            <Text style={styles.detail}>
              {version.tradable ? 'Negociada no mercado' : 'Fora do mercado'}
            </Text>
            <VersionDifferences current={info} version={version} />
          </View>
          <Icon name="seta" />
        </AddressLink>
      ))}
      {loading && <Loading label="Carregando versões" />}
      {page?.status === 'error' && (
        <Failure
          title="Versões indisponíveis no momento."
          error={page.error}
          onRetry={() => void loadMore()}
        />
      )}
      {!loading && page?.status !== 'error' && versions.length < total && (
        <LinkButton
          label={
            versions.length > 0
              ? `Mostrar mais versões (${formatNumber(total - versions.length)} restantes)`
              : `Outras versões (${formatNumber(total)})`
          }
          onPress={() => void loadMore()}
        />
      )}
    </>
  );
}

function VersionDifferences({ current, version }: { current: ItemInfo; version: ItemVersion }) {
  const before = comparable(current);
  const after = comparable(version);
  // Sem dados, ou com os de outra fonte, não dá para afirmar que é igual nem diferente.
  if (version.source !== current.source || Object.keys(after).length === 0) {
    return <Text style={styles.detail}>Sem atributos para comparar</Text>;
  }
  const labels = [...new Set([...Object.keys(after), ...Object.keys(before)])];
  const changed = labels.filter((label) => before[label] !== after[label]);
  if (changed.length === 0) return <Text style={styles.detail}>Mesmos dados desta ficha</Text>;
  return changed.map((label) => (
    <Row key={label} label={label} value={after[label] ?? 'Não informado'} />
  ));
}

function comparable({ category, stats, classes }: ItemInfo): Record<string, string> {
  return {
    ...(category !== null && { Categoria: category }),
    ...(classes.length > 0 && { Classes: classes.join(', ') }),
    ...stats,
  };
}
