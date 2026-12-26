export type Page = { title?: string; description?: string; missing?: boolean };

/** Título da aba e descrição. Só existem no site: veja Document.web.tsx. */
export function PageHead(_: Page) {
  return null;
}

/** Contorno de quem navega pelo teclado, só no site. */
export function FocusStyle() {
  return null;
}
