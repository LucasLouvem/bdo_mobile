import { Platform, Pressable, type GestureResponderEvent, type PressableProps } from 'react-native';

/**
 * Leva a um endereço. No site é um link de verdade: Ctrl, Shift, Cmd e o botão do meio abrem outra
 * aba. No aparelho é um botão comum.
 */
export function AddressLink({
  address,
  external = false,
  onPress,
  ...props
}: PressableProps & { address: string; external?: boolean; onPress: () => void }) {
  if (Platform.OS !== 'web') return <Pressable accessibilityRole="button" {...props} onPress={onPress} />;

  function follow(event: GestureResponderEvent) {
    const { ctrlKey, metaKey, shiftKey } = event as unknown as MouseEvent;
    if (external || ctrlKey || metaKey || shiftKey) return;
    event.preventDefault();
    onPress();
  }

  const link = {
    href: address,
    hrefAttrs: external ? { target: '_blank', rel: 'noopener noreferrer' } : undefined,
  };
  return <Pressable {...props} {...link} onPress={follow} />;
}
