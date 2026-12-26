import Constants from 'expo-constants';
import Head from 'expo-router/head';

import type { Page } from './Document';
import { colors } from './theme';

const SITE = Constants.expoConfig?.name ?? '';

/** Só a tela à mostra muda a aba; as cobertas continuam montadas. */
export function PageHead({ title, description, missing = false }: Page) {
  return (
    <Head>
      <title>{title ? `${title} | ${SITE}` : SITE}</title>
      {description && <meta name="description" content={description} />}
      {/* A hospedagem responde 200 para qualquer endereço; isto evita a página nos buscadores. */}
      {missing && <meta name="robots" content="noindex" />}
    </Head>
  );
}

// Para dentro, porque a faixa de categorias corta o que passa da borda. Claro e escuro, para
// aparecer sobre qualquer fundo.
const FOCUS = `:focus-visible {
  outline: 2px solid ${colors.text};
  outline-offset: -2px;
  box-shadow: inset 0 0 0 4px ${colors.background};
}`;

export function FocusStyle() {
  return (
    <style href="foco" precedence="default">
      {FOCUS}
    </style>
  );
}
