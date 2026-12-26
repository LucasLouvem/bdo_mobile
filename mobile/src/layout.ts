import { useWindowDimensions } from 'react-native';

import { layout } from './theme';

/** O que muda com a largura da janela. */
export function useLayout() {
  const { width } = useWindowDimensions();
  const available = Math.min(width, layout.contentWidth) - 2 * layout.margin;
  const columns = Math.floor((available + layout.gap) / (layout.columnWidth + layout.gap));
  return { columns: Math.max(1, columns), sheetInColumns: width >= layout.sheetColumns };
}
