import { Image } from 'react-native';

import { colors } from './theme';

const ICONS = {
  aviso: require('../assets/icons/aviso.png'),
  busca: require('../assets/icons/busca.png'),
  limpar: require('../assets/icons/limpar.png'),
  seta: require('../assets/icons/seta.png'),
  voltar: require('../assets/icons/voltar.png'),
};

/** Desenho branco, pintado aqui. Decorativo: quem o usa já tem texto ou rótulo. */
export function Icon({
  name,
  size = 24,
  color = colors.text,
}: {
  name: keyof typeof ICONS;
  size?: number;
  color?: string;
}) {
  return (
    <Image
      testID={`icone-${name}`}
      source={ICONS[name]}
      style={{ width: size, height: size }}
      tintColor={color}
      resizeMode="contain"
      accessible={false}
    />
  );
}
