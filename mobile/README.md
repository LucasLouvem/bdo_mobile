# Guia BDO (mobile)

App Android e site feitos do mesmo código, em React Native, Expo SDK 58, Expo Router e TypeScript. Em português, consulta itens do mercado central (SA) por categoria ou pelo nome.

O app abre com os itens mais vendidos e uma faixa de categorias. A lista cresce de 30 em 30 ao rolar e só traz itens do mercado; os não negociáveis aparecem na busca. Limpar a busca volta à categoria. Se a lista falhar, a busca continua funcionando.

O usuário digita o nome em português ou inglês, toca em Buscar, escolhe um item da lista e vê a ficha (imagem, categoria, descrição, atributos, classes e origem dos dados), a receita e o mercado. Cada parte carrega em separado: se uma falhar, as outras continuam.

Se fabricar o item pode render outro, a seção Subprodutos o mostra; na ficha do subproduto, a receita indica o item principal. Tocar em um ingrediente, subproduto ou principal abre a ficha dele. Voltar, na tela ou no Android, retorna à ficha anterior, em qualquer profundidade, e depois à lista, na mesma posição e sem consultar de novo. Na tela de resultados, o botão voltar do Android limpa a busca. O campo de busca fica no início, nas categorias e nos resultados, e rola com a lista; a ficha só tem Voltar no topo. O app não grava nada no aparelho.

O ID do item só circula entre o app e a API: não aparece na tela nem é pedido ao usuário.

## Executar

1. Inicie a API seguindo [`../api/README.md`](../api/README.md).
2. Dentro de `mobile/`:

```sh
npm install
cp .env.example .env.local
```

3. Em `.env.local`, ajuste `EXPO_PUBLIC_API_URL`:
   - Celular físico: `http://<IP da máquina na rede>:8000`
   - Navegador na mesma máquina: `http://localhost:8000`
4. Escolha onde abrir. Reinicie o comando se mudar o `.env.local`.
   - Celular: `npm start` e leia o QR Code com o Expo Go compatível com o SDK 58. O celular deve estar na mesma rede.
   - Navegador: `npm run web`, com a API iniciada com `BDO_ALLOWED_ORIGINS=http://localhost:8081`.

O app recusa a consulta se `EXPO_PUBLIC_API_URL` estiver ausente ou não for uma URL `http://` ou `https://` válida.

Variáveis `EXPO_PUBLIC_*` ficam visíveis no app publicado: não coloque segredos nelas. Builds de produção devem apontar para uma URL HTTPS.

Verificações: `npm run typecheck`, `npm run lint`, `npm test` e `npm audit`. O `npm test` roda `../tests/market-ui.cjs`. O `npm run test:site` exporta o site e o testa no Chrome sem janela, com a API simulada; se o Chrome não for encontrado, informe `CHROME_PATH`.

O `overrides` do `package.json` usa `minimatch` 11 no `@expo/fingerprint`, porque a versão 10 que ele pede tem vulnerabilidades conhecidas. Remova-o quando o Expo atualizar essa dependência.

## Endereços

| Endereço | Página |
| --- | --- |
| `/` | Início, com os mais vendidos |
| `/categoria/culinaria?tipo=...` | Categoria, com o filtro opcional |
| `/busca?q=sopa+de+peixe` | Resultados da busca |
| `/item/sopa-de-peixe-9418` | Ficha do item |

Na ficha, só o identificador do fim vale. O nome é decorativo: um link com nome antigo abre o item certo, com o nome vindo da API. Endereço, categoria ou item que não existe mostra a página não encontrada, com um caminho para o início. Em um link direto, Voltar leva ao início.

O site usa a saída `single` do Expo (`web.output` em `app.json`): um só `index.html` para todos os endereços. A saída `static` geraria uma página por item, o que exigiria consultar o catálogo inteiro durante o build. Em troca, o servidor precisa devolver o `index.html` para qualquer endereço sem arquivo, a página não encontrada responde com status 200 e o HTML inicial é igual em todos os links.

O título da aba e a descrição mudam por página, mas só depois que o JavaScript roda. Por isso a prévia de um link em redes sociais mostra apenas o nome do site: ela exigiria uma página gerada por item ou um servidor.

## Publicar o site

Na raiz do repositório:

```sh
EXPO_PUBLIC_API_URL=https://endereco-da-api npm run build:web
```

O resultado fica em `mobile/dist`, só com arquivos estáticos. O endereço da API entra no pacote durante o build: para mudá-lo, gere de novo. Sem a variável no ambiente, vale a do `.env.local`. A API precisa aceitar o endereço do site em `BDO_ALLOWED_ORIGINS`.

Na Vercel, o projeto tem `mobile/` como Root Directory, e `vercel.json` traz o resto:

- Build e pasta de saída, `dist`.
- A regra que faz link direto e recarregar funcionarem: endereço sem arquivo devolve o `index.html`. Um arquivo que falta em `/_expo/` ou `/assets/` responde 404.
- Cache de um ano nos arquivos com hash no nome.
- Cabeçalhos de segurança. A CSP só permite scripts, estilos e fontes do próprio site, consultas à API e imagens da API e de `s1.pearlcdn.com`. `'unsafe-inline'` vale só para estilos, porque o React Native Web os cria na página.

O endereço da API aparece na CSP, que é um arquivo fixo. Se ele mudar, troque nos dois lugares: `vercel.json` e `EXPO_PUBLIC_API_URL`. Se forem diferentes, o navegador bloqueia todas as consultas. Pelo mesmo motivo, o Preview do site só abre a interface: a API de produção não aceita o endereço dele.

O `npm run test:site` usa o `vercel.json` de verdade e reprova qualquer bloqueio da CSP. Em outra hospedagem, repita a regra e os cabeçalhos.

## Gerar o app Android

O endereço da API entra pelo ambiente de quem gera o APK, como no site: defina `EXPO_PUBLIC_API_URL`, em HTTPS, na máquina ou no serviço de build. Ela não é secreta. Sem ela, o app abre e avisa que o endereço falta. O repositório ainda não tem configuração de loja nem assinatura.

## Aparência

O tema é escuro, com dourado, e vale para o app e o site. Tudo sai de `src/theme.ts`. A cor de fundo se repete, por exigência das ferramentas, em `app.json` (abertura do app e tema do site) e em `public/index.html` (a página não abre em branco); um teste reprova se elas divergirem.

- Fonte: Reddit Sans, da Reddit Inc., licença SIL Open Font License 1.1, em `assets/fonts/OFL.txt`. São três pesos embutidos no app e no site; nada é baixado de terceiros. No celular, se a fonte falhar ou passar de 2 segundos, o app abre com a do sistema.
- Ícones: PNG próprios, brancos, em `assets/icons/` (1x, 2x e 3x). O app os pinta com a cor do tema.
- Degradê: `backgroundImage` do React Native, sem pacote.
- Seta à direita só no que abre uma ficha.
- Com letra grande, os textos quebram em mais linhas, a imagem da ficha vai para cima do nome e o botão Buscar desce. Títulos grandes crescem até 1,4 vez.

As imagens do jogo têm cerca de 44 px de lado; ampliadas, ficam menos nítidas.

## Tela larga, teclado e mouse

A lista usa de uma a três colunas, conforme a largura, e a ficha usa duas a partir de 900 px. O conteúdo tem até 1.200 px e fica no centro. Um celular em pé tem sempre uma coluna; um tablet largo segue a mesma regra do site.

No site, itens e categorias são links: Ctrl, Shift, Cmd ou o botão do meio abrem outra aba. O foco do teclado tem contorno, Enter busca e Esc fecha o modal. O site não grava nada no navegador.

## Estrutura

- `src/app/`: só os arquivos de rota do Expo Router. `_layout.tsx` espera a fonte e monta a pilha de telas. A tela coberta continua montada, o que preserva a posição da rolagem ao voltar.
- `src/addresses.ts`: monta e lê os endereços.
- `src/navigation.ts`: os caminhos entre as telas, como abrir uma ficha, voltar e fechar a busca.
- `src/session.tsx`: o que as telas dividem: categorias, data dos dados do jogo, texto do campo de busca e itens já vistos.
- `src/Home.tsx` e `src/Search.tsx`: o estado e a lista das categorias e da busca.
- `src/ItemScreen.tsx` e `src/sheet.ts`: a tela da ficha e a carga de cada parte dela.
- `src/NotFound.tsx`: a página não encontrada.
- `src/ItemDetail.tsx`: a ficha, com as seções em `Facts.tsx` (dados e preços), `Sources.tsx`, `Recipes.tsx`, `Uses.tsx` e `Versions.tsx`.
- `src/parts.tsx`: componentes usados por mais de uma tela.
- `src/methods.ts`: o nome do modo de fazer e o que distingue um método dos outros.
- `src/loadable.ts` e `src/format.ts`: estado de uma consulta e formatos de número e data.
- `src/market.ts`: chamadas à API, validação da URL e das respostas.
- `src/errors.ts`: o erro único do app (`type`, `message`, `action`, `statusCode`), os que nascem no aparelho, os títulos e quando vale repetir.
- `src/ErrorModal.tsx`: o modal de erro.
- `src/layout.ts`: o que muda com a largura da janela.
- `src/AddressLink.tsx`: link no site, botão no aparelho.
- `src/Document.web.tsx`: título, descrição e contorno do foco, só no site.
- `src/theme.ts`: cores, medidas, fontes e raios. Nenhum outro arquivo os define, e um teste confere isso.
- `src/styles.ts`: os estilos, feitos só com os valores do tema.
- `src/fonts.ts` e `src/Icon.tsx`: a fonte e os ícones embutidos.
- `src/SearchForm.tsx`: nome do site, título e campo de busca.

O contrato da API está em [`../api/README.md`](../api/README.md#contratos). O app desiste após 25 segundos na busca, na ficha, na receita e nas versões, e 12 nos preços. Os prazos da API são menores (cerca de 20 e 8), para que o erro dela chegue primeiro. A primeira busca é a mais lenta, porque a API baixa as listas do mercado.

O app mostra `message` e `action` da API. Sem conexão, prazo esgotado, resposta inválida e URL ausente usam o mesmo formato, com `statusCode` nulo. Um erro fora do formato vira o genérico; o texto recebido nunca aparece.

O modal abre quando a falha impede o que a pessoa pediu: a busca, a lista inicial, uma categoria ou a ficha inteira. Falha em uma parte da ficha, nas categorias ou ao carregar mais itens fica como aviso no local. Só a tela à mostra abre o modal, por isso há no máximo um, e uma resposta atrasada de outra tela não o abre.

Na busca, a API devolve todos os resultados, e a tela os mostra de 30 em 30: ao chegar ao fim da lista ou ao tocar em Mostrar mais. A lista inclui itens que não são negociados no mercado; ao abrir um deles, o app avisa. Se a API sinalizar um resultado incompleto, a lista traz um aviso com Tentar de novo.

A descrição é o texto do jogo. Se for longa, aparece o começo com Ver mais. O que o texto não diz fica em Outros efeitos.

A seção Como conseguir mostra coleta, produção em nodes e compra de NPC. O que passa dos primeiros carrega só a pedido, em páginas. Ela some quando não há dados. Uma forma que o app não conhece fica de fora.

Com uma só receita, os ingredientes aparecem direto. Com mais de uma, cada uma é um cartão fechado, Método 1, Método 2, na ordem da API, que abre e fecha ao toque; vários podem ficar abertos. Aparecem 5, e Mostrar todos traz o resto. O cartão fechado mostra o modo de fazer e, se for subproduto, o item principal. Quando o modo se repete, mostra também o que muda, como “com Óleo de Gergelim”: só os ingredientes que não estão em todos os métodos daquele modo, ou a quantidade, se for só ela que muda. Dois ingredientes diferentes com o mesmo nome no jogo dão cartões iguais.

A seção O que dá para fazer, logo abaixo da Receita, lista os itens que usam o da ficha. Começa com 5; Ver todos mostra a primeira página, e o resto vem de 30 em 30. “Usa 3” é a quantidade do item da ficha; sem número, o jogo não informa ou ela muda entre as receitas. Tocar abre a ficha do produto. Com uma API sem essa rota, a seção não aparece.

Registros com os mesmos nomes formam uma linha. A ficha dá acesso aos outros em Outras versões, que mostra só o que difere da ficha aberta.

Um `iconUrl` que começa com `/` é completado com o endereço da API. Sem imagem, ou se ela falhar, aparece um ícone padrão. Um ingrediente sem quantidade conhecida mostra “Quantidade não informada”, e o aprimoramento exigido fica ao lado do nome. Os tipos de receita usam os termos listados em [`../api/README.md`](../api/README.md#termos-em-português); um tipo desconhecido aparece como Produção. A receita feita em oficina mostra o nome dela no lugar do tipo.

O aviso de projeto de fãs fica no fim da lista Todos e no fim de cada ficha.

“Dados do jogo de DD/MM/AAAA” aparece no início, nas categorias e na fonte da ficha. A data vem da API. Se ela falhar no início, a linha não aparece, sem aviso de erro.
