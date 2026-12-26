import { Platform, StyleSheet, type ViewStyle } from 'react-native';

import { colors, goldStops, layout, radius, sizes, space, texts } from './theme';

const centered = {
  width: '100%',
  maxWidth: layout.contentWidth,
  alignSelf: 'center',
  paddingHorizontal: layout.margin,
} as const;

const gold: ViewStyle = {
  // Para onde o degradê não existir.
  backgroundColor: goldStops[1],
  backgroundImage: `linear-gradient(180deg, ${goldStops.join(', ')})`,
};

const card = {
  borderWidth: 1,
  borderColor: colors.border,
  borderRadius: radius.card,
  backgroundColor: colors.surface,
} as const;

// A linha de um ingrediente: cartão próprio na receita única, divisória dentro de um método.
const ingredientRow = {
  minHeight: sizes.ingredient,
  paddingVertical: space.xxs,
  paddingLeft: space.m,
  paddingRight: space.m,
  gap: space.m,
  flexDirection: 'row',
  alignItems: 'center',
} as const;

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  content: { ...centered, paddingTop: space.xl, paddingBottom: space.xxl, gap: layout.gap },
  sheet: { ...centered, paddingTop: space.s, paddingBottom: space.xxl, gap: layout.sectionGap },
  centeredScreen: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: space.xl, gap: space.l },
  // No site, a tela coberta some e reaparece; sem isto o navegador desloca a rolagem ao voltar.
  keepScroll: Platform.OS === 'web' ? ({ overflowAnchor: 'none' } as ViewStyle) : {},
  dimmed: { opacity: 0.6 },

  // Listas e fichas em colunas, só em tela larga.
  columns: { flexDirection: 'row', gap: layout.gap },
  column: { flex: 1, minWidth: 0 },
  sheetColumns: { flexDirection: 'row', gap: space.xxs * space.xl },
  sheetColumn: { flex: 1, minWidth: 0, gap: layout.sectionGap },
  part: { gap: layout.sectionGap },

  // Título e busca
  top: { gap: space.xl },
  titles: { paddingHorizontal: layout.inset, gap: space.xxl },
  brand: texts.brand,
  hero: texts.hero,
  form: { flexDirection: 'row', gap: layout.gap, maxWidth: layout.textWidth },
  // Com letra grande, o botão desce.
  formStacked: { flexDirection: 'column' },
  fieldStacked: { flexGrow: 0, flexShrink: 0, flexBasis: 'auto' },
  field: {
    flex: 1,
    minWidth: 0,
    flexDirection: 'row',
    alignItems: 'center',
    paddingLeft: space.m,
    borderWidth: 1,
    borderColor: colors.fieldBorder,
    borderRadius: radius.field,
    backgroundColor: colors.field,
  },
  input: { ...texts.field, flex: 1, minWidth: 0, minHeight: sizes.control, paddingHorizontal: space.m },
  clear: {
    minHeight: sizes.touch,
    minWidth: sizes.touch,
    alignItems: 'center',
    justifyContent: 'center',
  },
  button: {
    ...gold,
    minHeight: sizes.control,
    paddingHorizontal: space.l,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.button,
  },
  buttonText: { ...texts.button, textAlign: 'center' },
  // Sempre montado, para o leitor de tela notar a mudança; vazio, anula o espaço de `top`.
  emptyNotice: { marginTop: -space.xl },

  // Etiquetas
  listHeader: { gap: space.xl, paddingBottom: space.xs },
  // De ponta a ponta da tela, para a faixa sumir na borda.
  filters: { flexGrow: 0, flexShrink: 0, marginHorizontal: -layout.margin },
  filtersContent: { gap: space.m, paddingHorizontal: layout.margin },
  filtersWrapped: { flexDirection: 'row', flexWrap: 'wrap', gap: space.m },
  filter: {
    minHeight: sizes.touch,
    minWidth: sizes.touch,
    paddingHorizontal: space.l,
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.chip,
    backgroundColor: colors.chip,
  },
  filterSelected: { ...gold, borderColor: goldStops[1] },
  filterText: texts.chip,
  filterTextSelected: texts.chipSelected,

  // Listas
  option: {
    ...card,
    flexGrow: 1,
    minHeight: sizes.touch,
    paddingVertical: space.m,
    paddingHorizontal: space.l,
    gap: space.xl,
    flexDirection: 'row',
    alignItems: 'center',
  },
  optionText: { flex: 1, minWidth: 0, gap: space.xxs },
  optionName: texts.name,
  optionNameEn: texts.nameEn,
  image: { alignItems: 'center', justifyContent: 'center' },
  defaultIcon: {
    borderWidth: 2,
    borderColor: colors.fieldBorder,
    borderRadius: radius.defaultIcon,
    transform: [{ rotate: '45deg' }],
  },
  footer: { gap: layout.sectionGap, paddingTop: space.s },
  centeredNote: { ...texts.detail, textAlign: 'center' },
  fanNotice: { ...texts.note, textAlign: 'center', paddingTop: space.m, paddingHorizontal: space.m },

  // Textos soltos
  muted: { ...texts.detail, paddingHorizontal: layout.inset },
  message: { ...texts.body, maxWidth: layout.textWidth, paddingHorizontal: layout.inset },
  note: { ...texts.note, paddingHorizontal: layout.inset },
  section: { ...texts.section, paddingHorizontal: layout.inset, marginTop: space.s },
  link: {
    minHeight: sizes.touch,
    minWidth: sizes.touch,
    paddingHorizontal: layout.inset,
    justifyContent: 'center',
    alignSelf: 'flex-start',
  },
  linkText: texts.link,
  linkCentered: { alignSelf: 'stretch', alignItems: 'center' },
  failure: { flexDirection: 'row', gap: space.m, paddingHorizontal: layout.inset },
  failureText: { flex: 1, minWidth: 0, gap: space.xs },
  failureLink: { marginLeft: -layout.inset },
  failureTitle: { ...texts.row, maxWidth: layout.textWidth },
  failureMessage: { ...texts.detail, maxWidth: layout.textWidth },

  // Ficha
  topBar: { ...centered, paddingTop: space.m, paddingBottom: space.xs },
  back: {
    minHeight: sizes.touch,
    minWidth: sizes.touch,
    paddingHorizontal: layout.inset,
    gap: space.m,
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
  },
  backText: texts.back,
  itemHeader: { flexDirection: 'row', alignItems: 'center', gap: space.xl, paddingHorizontal: layout.inset },
  itemHeaderStacked: { flexDirection: 'column', alignItems: 'flex-start' },
  itemNames: { flex: 1, minWidth: 0, gap: space.xs },
  itemNamesStacked: { alignSelf: 'stretch', gap: space.xs },
  itemName: texts.sheetName,
  itemNameEn: texts.sheetNameEn,
  category: texts.category,
  // Linhas soltas: divisória em cima, embaixo e entre elas.
  rows: {
    marginHorizontal: layout.inset,
    borderBottomWidth: 1,
    borderColor: colors.divider,
  },
  row: {
    minHeight: sizes.row,
    paddingVertical: space.m,
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    columnGap: space.l,
    rowGap: space.xxs,
  },
  divided: { borderTopWidth: 1, borderColor: colors.divider },
  rowText: { ...texts.row, flexShrink: 1 },
  value: { ...texts.row, flexShrink: 1, textAlign: 'right' },
  card: { ...card, paddingHorizontal: space.l, paddingVertical: space.xs },
  cardTitle: { ...texts.cardTitle, paddingVertical: space.m },
  line: { minHeight: sizes.row, paddingVertical: space.m, justifyContent: 'center' },
  classes: { ...texts.body, paddingVertical: space.m },
  enhancement: { gap: space.m },
  priceCard: { ...card, borderColor: colors.priceBorder, padding: space.l, gap: space.xs },
  priceLabel: texts.row,
  price: texts.price,

  // Receita
  // Colado ao título da seção.
  recipe: { gap: space.xs, marginTop: -space.m },
  recipeType: { ...texts.category, paddingHorizontal: layout.inset },
  ingredients: { gap: space.xxs, marginTop: space.xs },
  ingredient: { ...card, ...ingredientRow },
  ingredientInside: { ...ingredientRow, borderTopWidth: 1, borderColor: colors.divider },
  ingredientName: texts.ingredient,
  detail: texts.detail,
  quantity: texts.ingredient,
  methods: { gap: layout.gap },
  method: { ...card, overflow: 'hidden' },
  methodHeader: {
    minHeight: sizes.ingredient,
    paddingVertical: space.m,
    paddingHorizontal: space.m,
    gap: space.m,
    flexDirection: 'row',
    alignItems: 'center',
  },
  methodMode: { ...texts.detail, color: colors.gold },
  // O texto e o link já trazem o recuo de layout.inset.
  methodLine: { paddingHorizontal: space.m - layout.inset },

  // Versões
  version: {
    ...card,
    minHeight: sizes.touch,
    padding: space.l,
    gap: space.m,
    flexDirection: 'row',
    alignItems: 'center',
  },

  // Aviso de erro e página não encontrada
  backdrop: {
    flex: 1,
    padding: space.xl,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.backdrop,
  },
  modal: {
    width: '100%',
    maxWidth: layout.modalWidth,
    maxHeight: '100%',
    padding: space.xl,
    gap: space.l,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.modal,
    backgroundColor: colors.modal,
  },
  // Com letra grande, o texto rola e os botões continuam à vista.
  modalScroll: { flexGrow: 0, flexShrink: 1 },
  modalTexts: { alignItems: 'center', gap: space.s },
  modalTitle: { ...texts.modalTitle, textAlign: 'center' },
  modalText: { ...texts.modalText, textAlign: 'center', maxWidth: layout.textWidth },
  modalButtons: { gap: space.m },
  modalButton: {
    minHeight: sizes.control,
    paddingHorizontal: space.xl,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.outlineBorder,
    borderRadius: radius.modalButton,
    backgroundColor: colors.outline,
  },
  modalPrimary: { ...gold, borderColor: goldStops[1] },
  modalButtonText: { ...texts.modalButton, textAlign: 'center' },
  modalPrimaryText: { color: colors.onGold },
  code: { ...texts.note, textAlign: 'center' },
});
