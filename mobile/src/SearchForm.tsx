import { useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import { MAX_QUERY_LENGTH } from './market';
import { useNavigate } from './navigation';
import { useSession } from './session';
import { styles } from './styles';
import { colors } from './theme';

/** Título e campo de busca, à mostra em todas as telas. */
export function SearchForm() {
  const { query, setQuery, searching } = useSession();
  const { openSearch, closeSearch } = useNavigate();
  const [emptyQuery, setEmptyQuery] = useState(false);

  function clear() {
    setEmptyQuery(false);
    closeSearch();
  }

  function changeQuery(text: string) {
    if (text === '') clear();
    else {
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
      <Text style={styles.title} accessibilityRole="header">
        Mercado Central
      </Text>
      <View style={styles.form}>
        <View style={styles.field}>
          <TextInput
            style={styles.input}
            value={query}
            onChangeText={changeQuery}
            onSubmitEditing={submit}
            placeholder="Adaga Tuvala"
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
              <Text style={styles.muted}>Limpar</Text>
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
        {emptyQuery && <Text style={styles.error}>Informe o nome de um item.</Text>}
      </View>
    </View>
  );
}
