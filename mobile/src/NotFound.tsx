import { Text, View } from 'react-native';

import { PageHead } from './Document';
import { useNavigate } from './navigation';
import { TextLink } from './parts';
import { styles } from './styles';

const TITLE = 'Página não encontrada';
const ABOUT = 'O endereço pode estar errado ou o item pode não existir.';

export function NotFound() {
  const { goHome } = useNavigate();
  return (
    <View style={styles.content}>
      <PageHead title={TITLE} description={ABOUT} missing />
      <Text style={styles.itemName} accessibilityRole="header">
        {TITLE}
      </Text>
      <Text style={styles.message}>{ABOUT}</Text>
      <TextLink label="Ir para o início" address="/" onPress={goHome} />
    </View>
  );
}
