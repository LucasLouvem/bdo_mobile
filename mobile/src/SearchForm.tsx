import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { Pressable, Text, TextInput, View, type TextInputInstance } from 'react-native';

import { Icon } from './Icon';
import { useLayout } from './layout';
import { MAX_QUERY_LENGTH } from './market';
import { useNavigate } from './navigation';
import { LARGE_TITLE } from './parts';
import { useSession } from './session';
import { styles } from './styles';
import { colors } from './theme';

/** Nome do site, título e campo de busca, no topo do início, das categorias e da busca. */
export function SearchForm() {
  const { query, setQuery, searching, typingRef } = useSession();
  const { openSearch, closeSearch } = useNavigate();
  const { stacked } = useLayout();
  const [emptyQuery, setEmptyQuery] = useState(false);
  const input = useRef<TextInputInstance>(null);

  // Quem apaga o texto de uma busca volta à tela de baixo e continua digitando nela.
  useFocusEffect(
    useCallback(() => {
      if (!typingRef.current) return;
      typingRef.current = false;
      input.current?.focus();
    }, [typingRef]),
  );

  function clear() {
    setEmptyQuery(false);
    closeSearch();
  }

  function changeQuery(text: string) {
    if (text === '') {
      typingRef.current = true;
      clear();
    } else {
      setQuery(text);
      setEmptyQuery(false);
    }
  }

  function submit() {
    if (searching) return;
    const name = query.trim();
    setEmptyQuery(!name);
    if (name) openSearch(name);
  }

  return (
    <View style={styles.top}>
      <View style={styles.titles}>
        <Text style={styles.brand}>Guia BDO</Text>
        <Text
          style={styles.hero}
          accessibilityRole="header"
          maxFontSizeMultiplier={LARGE_TITLE}
        >
          Mercado Central
        </Text>
      </View>
      <View style={[styles.form, stacked && styles.formStacked]}>
        <View style={[styles.field, stacked && styles.fieldStacked]}>
          <Icon name="busca" />
          <TextInput
            ref={input}
            style={styles.input}
            value={query}
            onChangeText={changeQuery}
            onSubmitEditing={submit}
            placeholder="Nome do item"
            placeholderTextColor={colors.muted}
            autoCapitalize="none"
            autoCorrect={false}
            returnKeyType="search"
            maxLength={MAX_QUERY_LENGTH}
            editable={!searching}
            accessibilityLabel="Nome do item"
          />
          {query !== '' && (
            <Pressable
              style={({ pressed }) => [styles.clear, pressed && styles.dimmed]}
              onPress={clear}
              accessibilityRole="button"
              accessibilityLabel="Limpar busca"
            >
              <Icon name="limpar" size={18} color={colors.muted} />
            </Pressable>
          )}
        </View>
        <Pressable
          style={({ pressed }) => [styles.button, (pressed || searching) && styles.dimmed]}
          onPress={submit}
          disabled={searching}
          accessibilityRole="button"
          accessibilityState={{ disabled: searching, busy: searching }}
        >
          <Text style={styles.buttonText}>Buscar</Text>
        </Pressable>
      </View>
      <View accessibilityLiveRegion="polite" style={!emptyQuery && styles.emptyNotice}>
        {emptyQuery && <Text style={styles.muted}>Informe o nome de um item.</Text>}
      </View>
    </View>
  );
}
