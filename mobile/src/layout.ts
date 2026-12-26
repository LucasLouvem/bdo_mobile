import { useWindowDimensions } from 'react-native';

import { layout, sizes } from './theme';

/** O que muda com a largura da janela e com o tamanho da letra. */
export function useLayout() {
  const { width, fontScale } = useWindowDimensions();
  const available = Math.min(width, layout.contentWidth) - 2 * layout.margin;
  const columns = Math.floor((available + layout.gap) / (layout.columnWidth + layout.gap));
  return {
    columns: Math.max(1, columns),
    sheetInColumns: width >= layout.sheetColumns,
    stacked: width / fontScale < layout.sideBySide,
    sheetImage: width < layout.smallScreen ? sizes.smallSheetImage : sizes.sheetImage,
  };
}
