import { Text, View } from 'react-native';

import { useNavigate } from './navigation';
import { LinkButton } from './parts';
import { styles } from './styles';

export function NotFound() {
  const { goHome } = useNavigate();
  return (
    <View style={styles.content}>
      <Text style={styles.itemName} accessibilityRole="header">
        Página não encontrada
      </Text>
      <Text style={styles.message}>O endereço pode estar errado ou o item pode não existir.</Text>
      <LinkButton label="Ir para o início" onPress={goHome} />
    </View>
  );
}
