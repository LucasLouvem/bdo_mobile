import { Platform } from 'react-native';

// Toda cor, medida, fonte e raio do app e do site vem daqui.

export const colors = {
  background: '#0d0d0d',
  surface: '#181717',
  border: '#322f2c',
  priceBorder: '#776856',
  divider: '#3a3733',
  field: '#212120',
  fieldBorder: '#42403c',
  chip: '#262524',
  modal: '#171717',
  outline: '#252524',
  outlineBorder: '#acaaa7',
  backdrop: 'rgba(0, 0, 0, 0.6)',
  text: '#fefef5',
  muted: '#d9d7cf',
  gold: '#f0c860',
  /** Sobre o degradê dourado. */
  onGold: '#17120a',
};

/** De cima para baixo, nos botões e na etiqueta escolhida. */
export const goldStops = ['#e1b75e', '#cfa34c', '#b08434'];

/** Uma família por peso: no Android, só assim o peso de uma fonte embutida é respeitado. */
export const fonts = {
  regular: 'RedditSans-Regular',
  medium: 'RedditSans-Medium',
  bold: 'RedditSans-Bold',
};

// No navegador, o que aparece até a fonte chegar.
const family = (name: string) => (Platform.OS === 'web' ? `${name}, system-ui, sans-serif` : name);
const regular = { fontFamily: family(fonts.regular), color: colors.text };
const medium = { fontFamily: family(fonts.medium), color: colors.text };
const bold = { fontFamily: family(fonts.bold), color: colors.text };

export const texts = {
  brand: { ...medium, fontSize: 22 },
  hero: { ...bold, fontSize: 41 },
  sheetName: { ...bold, fontSize: 28 },
  section: { ...bold, fontSize: 35 },
  price: { ...bold, fontSize: 38, color: colors.gold },
  name: { ...bold, fontSize: 23 },
  nameEn: { ...regular, fontSize: 19, color: colors.muted },
  sheetNameEn: { ...regular, fontSize: 23, color: colors.muted },
  category: { ...medium, fontSize: 22, color: colors.gold },
  cardTitle: { ...bold, fontSize: 25, color: colors.gold },
  back: { ...medium, fontSize: 22 },
  body: { ...regular, fontSize: 21, lineHeight: 30 },
  row: { ...medium, fontSize: 21 },
  ingredient: { ...medium, fontSize: 21 },
  detail: { ...regular, fontSize: 17, color: colors.muted },
  field: { ...regular, fontSize: 19 },
  button: { ...bold, fontSize: 20, color: colors.onGold },
  chip: { ...medium, fontSize: 18 },
  chipSelected: { ...bold, fontSize: 18, color: colors.onGold },
  link: { ...medium, fontSize: 21, color: colors.gold },
  modalTitle: { ...bold, fontSize: 26 },
  modalText: { ...regular, fontSize: 20, lineHeight: 28 },
  modalButton: { ...medium, fontSize: 22 },
  note: { ...regular, fontSize: 14, color: colors.muted },
};

export const radius = {
  card: 14,
  field: 14,
  button: 18,
  chip: 24,
  modal: 18,
  modalButton: 16,
  defaultIcon: 3,
};

export const sizes = {
  /** Menor lado de um alvo de toque. */
  touch: 48,
  control: 52,
  row: 56,
  ingredient: 66,
  listImage: 72,
  ingredientImage: 58,
  sheetImage: 116,
  /** Em telas de menos de 380 px. */
  smallSheetImage: 92,
  defaultIcon: 0.4,
};

/** Espaços entre as partes e dentro delas. */
export const space = { xxs: 2, xs: 4, s: 8, m: 12, l: 16, xl: 20, xxl: 28 };

export const layout = {
  /** Largura máxima do conteúdo; daí em diante, ele fica no centro. */
  contentWidth: 1200,
  /** Largura máxima de um texto corrido. */
  textWidth: 640,
  modalWidth: 420,
  /** Da borda da tela aos cartões. */
  margin: 14,
  /** Dos cartões aos textos soltos. */
  inset: 4,
  gap: 8,
  sectionGap: 16,
  /** Menor coluna da lista. Um celular em pé sempre tem uma só. */
  columnWidth: 300,
  /** A partir daqui, a ficha usa duas colunas. */
  sheetColumns: 900,
  smallScreen: 380,
  /** Largura dividida pelo tamanho da letra: abaixo disto, a imagem da ficha e o campo de busca ficam sozinhos na linha. */
  sideBySide: 330,
};
