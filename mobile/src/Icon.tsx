import { Image } from 'react-native';

import { colors } from './theme';

const ICONS = {
  aviso: require('../assets/icons/aviso.png'),
  busca: require('../assets/icons/busca.png'),
  limpar: require('../assets/icons/limpar.png'),
  seta: require('../assets/icons/seta.png'),
  voltar: require('../assets/icons/voltar.png'),
  // A seta de abrir uma ficha, virada para baixo e para cima.
  expandir: require('../assets/icons/seta.png'),
  recolher: require('../assets/icons/seta.png'),
};

const TURNS: Partial<Record<keyof typeof ICONS, string>> = { expandir: '90deg', recolher: '-90deg' };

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
  const turn = TURNS[name];
  return (
    <Image
      testID={`icone-${name}`}
      source={ICONS[name]}
      style={[{ width: size, height: size }, turn !== undefined && { transform: [{ rotate: turn }] }]}
      tintColor={color}
      resizeMode="contain"
      accessible={false}
    />
  );
}
