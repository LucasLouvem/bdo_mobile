import { useState, type ComponentProps, type Ref } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Image,
  Platform,
  Pressable,
  ScrollView,
  Text,
  View,
  type FlatListInstance,
} from 'react-native';

import { AddressLink } from './AddressLink';
import { itemAddress } from './addresses';
import { canRetry, type AppError } from './errors';
import { useLayout } from './layout';
import { imageAddress, type Filter, type SearchItem } from './market';
import { styles } from './styles';
import { colors } from './theme';

export function Filters({
  label,
  options,
  selected,
  inset = true,
  address,
  onSelect,
}: {
  label: string;
  options: Filter[];
  selected: string;
  /** Falso dentro da lista, que já tem a própria margem. */
  inset?: boolean;
  address: (key: string) => string;
  onSelect: (key: string) => void;
}) {
  const wrapped = useLayout().columns > 1;
  const web = Platform.OS === 'web';
  // No site são links para outras páginas; no aparelho, abas da mesma tela.
  const group = { role: web ? 'navigation' : 'tablist', 'aria-label': label } as const;
  const filters = options.map(({ key, name }) => {
    const current = key === selected;
    return (
      <AddressLink
        key={key}
        style={({ pressed }) => [
          styles.filter,
          current && styles.filterSelected,
          pressed && styles.dimmed,
        ]}
        address={address(key)}
        onPress={() => onSelect(key)}
        {...(web
          ? { 'aria-current': current ? 'page' : undefined }
          : { role: 'tab', 'aria-selected': current })}
      >
        <Text style={current ? styles.filterTextSelected : styles.filterText}>{name}</Text>
      </AddressLink>
    );
  });
  if (wrapped) {
    return (
      <View style={[styles.filtersContent, styles.filtersWrapped, inset && styles.inset]} {...group}>
        {filters}
      </View>
    );
  }
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      style={styles.filters}
      contentContainerStyle={[styles.filtersContent, inset && styles.inset]}
      {...group}
      keyboardShouldPersistTaps="handled"
    >
      {filters}
    </ScrollView>
  );
}

export function Loading({ label }: { label: string }) {
  return <ActivityIndicator color={colors.accent} size="large" accessibilityLabel={label} />;
}

/** Aviso no local da falha. O botão só aparece quando repetir pode resolver. */
export function Failure({
  title,
  error,
  onRetry,
}: {
  title?: string;
  error: AppError;
  onRetry: () => void;
}) {
  return (
    <View>
      {title && <Text style={styles.error}>{title}</Text>}
      <Text style={title ? styles.muted : styles.error}>{`${error.message} ${error.action}`}</Text>
      {canRetry(error) && <LinkButton label="Tentar de novo" onPress={onRetry} />}
    </View>
  );
}

export function LinkButton({
  label,
  onPress,
}: {
  label: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      style={({ pressed }) => [styles.link, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Text style={styles.linkText}>{label}</Text>
    </Pressable>
  );
}

/** Com a aparência de `LinkButton`, para o que tem endereço. */
export function TextLink({
  label,
  ...link
}: { label: string } & Omit<ComponentProps<typeof AddressLink>, 'style' | 'children'>) {
  return (
    <AddressLink {...link} style={({ pressed }) => [styles.link, pressed && styles.dimmed]}>
      <Text style={styles.linkText}>{label}</Text>
    </AddressLink>
  );
}

export function SectionTitle({ children }: { children: string }) {
  return (
    <Text style={styles.section} accessibilityRole="header">
      {children}
    </Text>
  );
}

type ItemListProps = Omit<
  ComponentProps<typeof FlatList<SearchItem>>,
  'data' | 'renderItem' | 'numColumns'
> & {
  ref?: Ref<FlatListInstance>;
  items: SearchItem[];
  onOpen: (item: SearchItem) => void;
};

/** Itens de uma categoria ou busca, em tantas colunas quantas couberem. */
export function ItemList({ items, onOpen, ...list }: ItemListProps) {
  const { columns } = useLayout();
  const missing = (columns - (items.length % columns)) % columns;
  return (
    <FlatList
      // A quantidade de colunas não pode mudar em uma lista montada.
      key={columns}
      data={items}
      keyExtractor={(item) => String(item.id)}
      numColumns={columns}
      columnWrapperStyle={columns > 1 ? styles.columns : undefined}
      renderItem={({ item, index }) => {
        const row = <ResultRow item={item} onPress={() => onOpen(item)} />;
        if (columns === 1) return row;
        return (
          <>
            <View style={styles.column}>{row}</View>
            {/* Completa a última linha, para o item não ocupar a largura toda. */}
            {index === items.length - 1 &&
              Array.from({ length: missing }, (_, empty) => (
                <View key={empty} style={styles.column} />
              ))}
          </>
        );
      }}
      style={styles.keepScroll}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      {...list}
    />
  );
}

function ResultRow({ item, onPress }: { item: SearchItem; onPress: () => void }) {
  return (
    <AddressLink
      style={({ pressed }) => [styles.option, pressed && styles.dimmed]}
      address={itemAddress(item)}
      onPress={onPress}
    >
      <ItemImage uri={item.iconUrl ?? null} size={44} />
      <View style={styles.optionText}>
        <Text style={styles.cardTitle}>{item.name}</Text>
        {item.nameEn !== item.name && <Text style={styles.muted}>{item.nameEn}</Text>}
      </View>
    </AddressLink>
  );
}

/** Imagem decorativa; o nome ao lado já identifica o item. Sem imagem, mostra o ícone padrão. */
export function ItemImage({ uri, size }: { uri: string | null; size: number }) {
  const [failedUri, setFailedUri] = useState<string | null>(null);
  return (
    <View style={[styles.image, { width: size, height: size }]}>
      {uri !== null && uri !== failedUri ? (
        <Image
          source={{ uri: imageAddress(uri) }}
          style={{ width: size, height: size }}
          resizeMode="contain"
          onError={() => setFailedUri(uri)}
          accessible={false}
        />
      ) : (
        <View
          testID="icone-padrao"
          style={[styles.defaultIcon, { width: size * 0.4, height: size * 0.4 }]}
        />
      )}
    </View>
  );
}

export function Row({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <View style={styles.row} accessible accessibilityLabel={`${label}: ${value}`}>
      <Text style={styles.muted}>{label}</Text>
      <Text style={[styles.value, highlight && styles.highlight]}>{value}</Text>
    </View>
  );
}
