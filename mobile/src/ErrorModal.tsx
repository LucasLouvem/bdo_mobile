import { useRef } from 'react';
import {
  AccessibilityInfo,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type HostInstance,
} from 'react-native';

import { canRetry, errorTitle, type AppError } from './errors';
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
        <View style={styles.card} accessibilityViewIsModal>
          <ScrollView style={styles.scroll}>
            <View ref={alert} style={styles.texts} accessible accessibilityRole="alert">
              <Text style={styles.title}>{errorTitle(error)}</Text>
              <Text style={styles.message}>{error.message}</Text>
              <Text style={styles.message}>{error.action}</Text>
            </View>
          </ScrollView>
          <View style={styles.buttons}>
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
      style={({ pressed }) => [styles.button, primary && styles.primary, pressed && styles.dimmed]}
      onPress={onPress}
      accessibilityRole="button"
    >
      <Text style={[styles.buttonText, primary && styles.primaryText]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    padding: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(0, 0, 0, 0.7)',
  },
  card: {
    width: '100%',
    maxWidth: 420,
    maxHeight: '100%',
    padding: 20,
    gap: 20,
    borderRadius: 16,
    backgroundColor: colors.surface,
  },
  // Com letra grande, o texto rola e os botões continuam à vista.
  scroll: { flexGrow: 0, flexShrink: 1 },
  texts: { gap: 8 },
  title: { color: colors.text, fontSize: 20, fontWeight: '700' },
  message: { color: colors.text, fontSize: 16 },
  buttons: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  button: {
    minHeight: 48,
    flexGrow: 1,
    paddingHorizontal: 20,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
  },
  primary: { borderColor: colors.accent, backgroundColor: colors.accent },
  dimmed: { opacity: 0.6 },
  buttonText: { color: colors.text, fontSize: 16, fontWeight: '700' },
  primaryText: { color: colors.background },
  code: { color: colors.muted, fontSize: 12 },
});
