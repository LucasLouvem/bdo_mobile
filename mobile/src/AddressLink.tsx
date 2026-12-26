import { Platform, Pressable, type GestureResponderEvent, type PressableProps } from 'react-native';

/**
 * Leva a um endereço. No site é um link de verdade: Ctrl, Shift, Cmd e o botão do meio abrem outra
 * aba. No aparelho é um botão comum.
 */
export function AddressLink({
  address,
  onPress,
  ...props
}: PressableProps & { address: string; onPress: () => void }) {
  if (Platform.OS !== 'web') return <Pressable accessibilityRole="button" {...props} onPress={onPress} />;

  function follow(event: GestureResponderEvent) {
    const { ctrlKey, metaKey, shiftKey } = event as unknown as MouseEvent;
    if (ctrlKey || metaKey || shiftKey) return;
    event.preventDefault();
    onPress();
  }

  const link = { href: address };
  return <Pressable {...props} {...link} onPress={follow} />;
}
