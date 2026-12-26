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
import { Icon } from './Icon';
import { useLayout } from './layout';
import { imageAddress, type Filter, type SearchItem } from './market';
import { styles } from './styles';
import { colors, sizes } from './theme';

export function Filters({
  label,
  options,
  selected,
  address,
  onSelect,
}: {
  label: string;
  options: Filter[];
  selected: string;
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
      <View style={styles.filtersWrapped} {...group}>
        {filters}
      </View>
    );
  }
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      style={styles.filters}
      contentContainerStyle={styles.filtersContent}
      {...group}
      keyboardShouldPersistTaps="handled"
    >
      {filters}
    </ScrollView>
  );
}

export function Loading({ label }: { label: string }) {
  return <ActivityIndicator color={colors.gold} size="large" accessibilityLabel={label} />;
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
    <View style={styles.failure}>
      <Icon name="aviso" size={28} color={colors.gold} />
      <View style={styles.failureText}>
        {title && <Text style={styles.failureTitle}>{title}</Text>}
        <Text style={styles.failureMessage}>{`${error.message} ${error.action}`}</Text>
        {canRetry(error) && (
          <View style={styles.failureLink}>
            <LinkButton label="Tentar de novo" onPress={onRetry} />
          </View>
        )}
      </View>
    </View>
  );
}

export function LinkButton({
  label,
  centered = false,
  onPress,
}: {
  label: string;
  centered?: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      style={({ pressed }) => [
        styles.link,
        centered && styles.linkCentered,
        pressed && styles.dimmed,
      ]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Text style={styles.linkText}>{label}</Text>
    </Pressable>
  );
}

export function BackButton({ onPress }: { onPress: () => void }) {
  return (
    <Pressable
      style={({ pressed }) => [styles.back, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Icon name="voltar" />
      <Text style={styles.backText}>Voltar</Text>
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

/** Um título já grande não precisa dobrar de tamanho; isto evita partir palavras. */
export const LARGE_TITLE = 1.4;

export function SectionTitle({ children }: { children: string }) {
  return (
    <Text
      style={styles.section}
      accessibilityRole="header"
      maxFontSizeMultiplier={LARGE_TITLE}
    >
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
      <ItemImage uri={item.iconUrl ?? null} size={sizes.listImage} />
      <View style={styles.optionText}>
        <Text style={styles.optionName}>{item.name}</Text>
        {item.nameEn !== item.name && <Text style={styles.optionNameEn}>{item.nameEn}</Text>}
      </View>
      <Icon name="seta" />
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
          style={[styles.defaultIcon, { width: size * sizes.defaultIcon, height: size * sizes.defaultIcon }]}
        />
      )}
    </View>
  );
}

/** Nome e valor. Quando não cabem lado a lado, o valor desce. */
export function Row({
  label,
  value,
  divided = false,
}: {
  label: string;
  value: string;
  divided?: boolean;
}) {
  return (
    <View
      style={[styles.row, divided && styles.divided]}
      accessible
      accessibilityLabel={`${label}: ${value}`}
    >
      <Text style={styles.rowText}>{label}</Text>
      <Text style={styles.value}>{value}</Text>
    </View>
  );
}

export function FanNotice() {
  return (
    <Text style={styles.fanNotice}>
      Projeto de fãs, sem vínculo com a Pearl Abyss. Black Desert e seu conteúdo pertencem à Pearl
      Abyss.
    </Text>
  );
}
