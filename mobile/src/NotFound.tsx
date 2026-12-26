import { ScrollView, Text } from 'react-native';

import { AddressLink } from './AddressLink';
import { PageHead } from './Document';
import { Icon } from './Icon';
import { useNavigate } from './navigation';
import { styles } from './styles';
import { colors } from './theme';

const TITLE = 'Página não encontrada';
const ABOUT = 'O endereço pode estar errado ou o item pode não existir.';

export function NotFound() {
  const { goHome } = useNavigate();
  return (
    <ScrollView contentContainerStyle={styles.centeredScreen}>
      <PageHead title={TITLE} description={ABOUT} missing />
      <Icon name="aviso" size={56} color={colors.gold} />
      <Text style={styles.modalTitle} accessibilityRole="header">
        {TITLE}
      </Text>
      <Text style={styles.modalText}>{ABOUT}</Text>
      <AddressLink
        style={({ pressed }) => [styles.button, pressed && styles.dimmed]}
        address="/"
        onPress={goHome}
      >
        <Text style={styles.buttonText}>Ir para o início</Text>
      </AddressLink>
    </ScrollView>
  );
}
