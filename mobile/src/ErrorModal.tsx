import { useRef } from 'react';
import {
  AccessibilityInfo,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  Text,
  View,
  type HostInstance,
} from 'react-native';

import { canRetry, errorTitle, type AppError } from './errors';
import { Icon } from './Icon';
import { styles } from './styles';
import { colors } from './theme';

/** Falha que impede o que a pessoa pediu. O voltar do Android chega por onRequestClose. */
export function ErrorModal({
  error,
  onRetry,
  onClose,
}: {
  error: AppError;
  onRetry: () => void;
  onClose: () => void;
}) {
  const alert = useRef<HostInstance>(null);
  const retry = canRetry(error);

  // Na web, o próprio Modal leva o foco para dentro.
  function focus() {
    if (Platform.OS === 'web' || !alert.current) return;
    AccessibilityInfo.sendAccessibilityEvent(alert.current, 'focus');
  }

  return (
    <Modal
      visible
      transparent
      animationType="fade"
      statusBarTranslucent
      onShow={focus}
      onRequestClose={onClose}
    >
      <View style={styles.backdrop}>
        <View style={styles.modal} accessibilityViewIsModal>
          <ScrollView style={styles.modalScroll}>
            <View ref={alert} style={styles.modalTexts} accessible accessibilityRole="alert">
              <Icon name="aviso" size={56} color={colors.gold} />
              <Text style={styles.modalTitle}>{errorTitle(error)}</Text>
              <Text style={styles.modalText}>{error.message}</Text>
              <Text style={styles.modalText}>{error.action}</Text>
            </View>
          </ScrollView>
          <View style={styles.modalButtons}>
            {retry ? (
              <>
                <ModalButton label="Tentar de novo" primary onPress={onRetry} />
                <ModalButton label="Fechar" onPress={onClose} />
              </>
            ) : (
              <ModalButton label="Entendi" primary onPress={onClose} />
            )}
          </View>
          <Text style={styles.code}>
            {`Código: ${[error.type, error.statusCode].filter((part) => part !== null).join(' · ')}`}
          </Text>
        </View>
      </View>
    </Modal>
  );
}

function ModalButton({
  label,
  primary = false,
  onPress,
}: {
  label: string;
  primary?: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      style={({ pressed }) => [
        styles.modalButton,
        primary && styles.modalPrimary,
        pressed && styles.dimmed,
      ]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Text style={[styles.modalButtonText, primary && styles.modalPrimaryText]}>{label}</Text>
    </Pressable>
  );
}
