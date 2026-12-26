import { useState, type ReactNode } from 'react';
import { ActivityIndicator, Image, Pressable, ScrollView, Text, View } from 'react-native';

import { canRetry, type AppError } from './errors';
import type { Filter, SearchItem } from './market';
import { styles } from './styles';
import { colors } from './theme';

/** Continua montada quando coberta, para guardar a posição da rolagem. */
export function Layer({ visible, children }: { visible: boolean; children: ReactNode }) {
  return (
    <View
      style={[styles.layer, !visible && styles.covered]}
      aria-hidden={!visible}
      importantForAccessibility={visible ? 'auto' : 'no-hide-descendants'}
    >
      {children}
    </View>
  );
}

export function Filters({
  label,
  options,
  selected,
  inset = true,
  onSelect,
}: {
  label: string;
  options: Filter[];
  selected: string;
  /** Falso dentro da lista, que já tem a própria margem. */
  inset?: boolean;
  onSelect: (key: string) => void;
}) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      style={styles.filters}
      contentContainerStyle={[styles.filtersContent, inset && styles.inset]}
      role="tablist"
      aria-label={label}
      keyboardShouldPersistTaps="handled"
    >
      {options.map(({ key, name }) => (
        <Pressable
          key={key}
          style={({ pressed }) => [
            styles.filter,
            key === selected && styles.filterSelected,
            pressed && styles.dimmed,
          ]}
          onPress={() => onSelect(key)}
          role="tab"
          aria-selected={key === selected}
        >
          <Text style={key === selected ? styles.filterTextSelected : styles.filterText}>
            {name}
          </Text>
        </Pressable>
      ))}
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
  role = 'button',
}: {
  label: string;
  onPress: () => void;
  role?: 'button' | 'link';
}) {
  return (
    <Pressable
      style={({ pressed }) => [styles.link, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole={role}
    >
      <Text style={styles.linkText}>{label}</Text>
    </Pressable>
  );
}

export function SectionTitle({ children }: { children: string }) {
  return (
    <Text style={styles.section} accessibilityRole="header">
      {children}
    </Text>
  );
}

export function ResultRow({ item, onPress }: { item: SearchItem; onPress: () => void }) {
  return (
    <Pressable
      style={({ pressed }) => [styles.option, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <ItemImage uri={item.iconUrl ?? null} size={44} />
      <View style={styles.optionText}>
        <Text style={styles.cardTitle}>{item.name}</Text>
        {item.nameEn !== item.name && <Text style={styles.muted}>{item.nameEn}</Text>}
      </View>
    </Pressable>
  );
}

/** Imagem decorativa; o nome ao lado já identifica o item. Sem imagem, mostra o ícone padrão. */
export function ItemImage({ uri, size }: { uri: string | null; size: number }) {
  const [failedUri, setFailedUri] = useState<string | null>(null);
  return (
    <View style={[styles.image, { width: size, height: size }]}>
      {uri !== null && uri !== failedUri ? (
        <Image
          source={{ uri }}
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
