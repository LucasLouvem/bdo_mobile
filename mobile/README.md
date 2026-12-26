# BDO Companion (mobile)

App em React Native, Expo SDK 58 e TypeScript. Tem uma tela, em português, que consulta itens do mercado central (SA) pelo nome.

O usuário digita o nome em português ou inglês, toca em Buscar, escolhe um item da lista e vê preços e estoque. O ID do item só circula entre o app e a API: não aparece na tela nem é pedido ao usuário.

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

Verificações: `npm run typecheck`, `npm run lint`, `npm test` e `npm audit`. O `npm test` roda `../tests/market-ui.cjs`.

O `overrides` do `package.json` usa `minimatch` 11 no `@expo/fingerprint`, porque a versão 10 que ele pede tem vulnerabilidades conhecidas. Remova-o quando o Expo atualizar essa dependência.

## Estrutura

- `src/MarketScreen.tsx`: tela e seus estados (inicial, buscando, erro, lista de resultados, detalhes do item).
- `src/market.ts`: chamadas `GET /search` e `GET /market/{id}`, validação da URL e das respostas e mensagens de erro.

O contrato da API está em [`../api/README.md`](../api/README.md#contratos). O app escolhe a mensagem pelo `error.code` e desiste após 25 segundos na busca e 12 nos detalhes. Os prazos da API são menores (cerca de 20 e 8), para que o erro dela chegue primeiro. A primeira busca é a mais lenta, porque a API baixa o catálogo.

O alvo é Android e iOS. A versão web serve para validar a interface durante o desenvolvimento.

A API devolve todos os resultados, e a tela os mostra de 30 em 30: ao chegar ao fim da lista ou ao tocar em Mostrar mais. A lista inclui itens que não são negociados no mercado; ao abrir um deles, o app avisa.

Itens diferentes podem ter nomes iguais nos dois idiomas; nesse caso aparecem como linhas iguais, com os negociáveis primeiro.
