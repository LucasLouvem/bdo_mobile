import { useLocalSearchParams } from 'expo-router';
import { ScrollView, View } from 'react-native';

import { itemIdOf, single } from './addresses';
import { PageHead } from './Document';
import { ItemDetail } from './ItemDetail';
import { useNavigate } from './navigation';
import { NotFound } from './NotFound';
import { BackButton } from './parts';
import { ScreenFailure } from './ScreenFailure';
import { useSession } from './session';
import { sheetFailure, useSheet } from './sheet';
import { styles } from './styles';

// Buscadores mostram pouco mais que isto.
const DESCRIPTION_LENGTH = 200;

export function ItemScreen() {
  const { item } = useLocalSearchParams<{ item: string }>();
  const id = itemIdOf(single(item));
  return id === null ? <NotFound /> : <Item key={id} id={id} />;
}

function Item({ id }: { id: number }) {
  const known = useSession().known(id);
  const { sheet, retry, retryAll } = useSheet(id, known);
  const { goBack, openItem } = useNavigate();
  const { info } = sheet;
  // Quem veio de uma lista mantém a ficha com o aviso; um link direto não tem o que mostrar.
  if (!known && info.status === 'error' && info.error.type === 'ITEM_NOT_FOUND') {
    return <NotFound />;
  }
  const { name } = info.status === 'success' ? info.value : sheet.item;
  const facts = (info.status === 'success' && info.value.description) || '';
  const summary = `${name}: ficha, receita e preços no Mercado Central. ${facts}`.replace(/\s+/g, ' ');
  const about = name && summary.slice(0, DESCRIPTION_LENGTH).trim();
  return (
    <>
      <PageHead title={name} description={about} />
      <View style={styles.topBar}>
        <BackButton onPress={goBack} />
      </View>
      <ScrollView
        style={styles.keepScroll}
        contentContainerStyle={styles.sheet}
      >
        <ItemDetail
          sheet={sheet}
          onOpen={openItem}
          onRetryInfo={() => retry('info')}
          onRetrySources={() => retry('sources')}
          onRetryRecipes={() => retry('recipes')}
          onRetryUses={() => retry('uses')}
          onRetryMarket={() => retry('market')}
          onRetryByproducts={() => retry('byproducts')}
        />
      </ScrollView>
      <ScreenFailure failure={sheetFailure(sheet)} onRetry={retryAll} />
    </>
  );
}
