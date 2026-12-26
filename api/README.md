# Guia BDO API

API em FastAPI com duas fontes: os dados do jogo, importados para o banco local, e o Mercado Central da região SA, pela [Arsha API](https://api.arsha.io). A Arsha não exige credenciais.

## Executar

Requer Python 3.12 ou mais novo (`.python-version` indica 3.14). Dentro de `api/`:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` permite o acesso de um celular na mesma rede. Com `API_DOCS=on`, a documentação interativa fica em `http://localhost:8000/docs`. O `npm run dev` já a liga.

### Configuração

| Variável | Obrigatória | Uso |
| --- | --- | --- |
| `BDO_ALLOWED_ORIGINS` | Não | Origens de navegador que podem consultar a API, separadas por vírgula |
| `DATABASE_URL` | Não | Banco com os dados do jogo e o cache, com o usuário `bdo_api`. Sem ela, só o que vem do mercado funciona |
| `CACHE_SOURCES` | Não | Fontes guardadas no banco. Hoje só `arsha`. Vazia, nada é guardado. Com um valor desconhecido, a API não inicia |
| `CDN_CACHE` | Não | `off` impede a CDN da Vercel de guardar respostas. Sem ela, vale `on`. Veja [Cache no navegador e na CDN](#no-navegador-e-na-cdn) |
| `API_DOCS` | Não | `on` abre `/docs`, `/redoc` e `/openapi.json`. Sem ela, respondem 404. O contrato público é este arquivo; em produção, são só mais uma porta para robôs |

Cada origem segue o formato `https://dominio[:porta]` (ou `http://`), em minúsculas, sem barra final, caminho ou curinga. Com um valor inválido, a API não inicia. Sem a variável, nenhuma origem é liberada; o app nativo funciona do mesmo jeito.

Para usar o Expo Web em desenvolvimento:

```sh
BDO_ALLOWED_ORIGINS=http://localhost:8081 .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

O CORS só libera GET, sem credenciais. Um preflight recusado recebe 400 em texto simples, fora do formato de erro abaixo.

## Contratos

### `GET /health`

`200` com `{"status": "ok"}`. Indica só que a API está no ar; não consulta a Arsha nem o banco.

### `GET /game`

`200` com `{"patch": "2026-12-24"}`, o dia do patch de onde saíram os dados do jogo. Sem os dados, `503`.

### `GET /categories`

Categorias da tela inicial, na ordem de exibição: `[{"key": "materiais", "name": "Materiais", "subs": [{"key": "minerios", "name": "Minérios e gemas"}]}]`. A lista é fixa e não consulta nenhuma fonte.

### `GET /browse?category={chave}&sub={chave}&offset={n}`

Itens do Mercado Central em uma categoria, em páginas de 30: `{"total": 299, "items": [...]}`, com itens no formato de `/search`. Sem `category`, usa `todos`; `sub` é opcional.

- A ordem é por total acumulado de vendas (`totalTrades` da Arsha), do maior para o menor; no empate, pelo menor ID. Não indica o que está em alta agora.
- `todos` reúne tudo menos `outros`, que tem itens de pérola, munição e códigos desconhecidos.
- Itens de mesmo nome em português e inglês formam uma linha por filtro, a do mais vendido. Aqui `versions` conta só os negociáveis; na ficha, conta todos.
- Usa só a Arsha: funciona sem os dados do jogo. Se um idioma falhar, usa o outro.
- O mapa de códigos está em `listing.py`.

### `GET /search?q={nome}`

Busca itens do jogo pelo nome em português ou inglês, inclusive os não negociáveis. `q` tem de 1 a 100 caracteres e não pode ser só espaços.

```json
[
  {
    "id": 4001,
    "name": "Minério de Ferro",
    "nameEn": "Iron Ore",
    "iconUrl": "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/4001.png",
    "versions": 1
  }
]
```

- Aceita parte do nome e ignora acentos, caixa e espaços extras.
- Devolve todos os itens encontrados, sem limite: primeiro os de nome igual ao texto, depois os que começam com ele, depois os demais, em ordem alfabética. Sem resultado, devolve `[]`.
- O nome em português é o da Arsha, igual ao do mercado. O jogo dá o nome dos itens que ela não tem. Se os dois diferem, ambos servem de termo de busca.
- Só a Arsha tem nomes em inglês, então a busca em inglês encontra só os negociáveis. Sem o nome em um idioma, o campo repete o do outro.
- `iconUrl` é a imagem do mercado nos negociáveis e `/items/{id}/icon?v={versão}` nos demais. É `null` quando o item não tem imagem.
- Registros com os mesmos nomes, sem contar acento e caixa, formam uma linha só. O que não tem nome em inglês entra na linha se houver um único nome em inglês para aquele nome em português. `versions` diz quantos são, e `/items/{id}/versions` traz os outros.
- Os registros internos do jogo ficam de fora: os de conhecimento e os que só têm nome e texto. Veja [Dados do jogo](#dados-do-jogo-no-banco-local). O link direto da ficha deles continua abrindo.
- A linha usa o registro principal: o negociável; depois o que tem categoria; depois o de menor ID.

O cabeçalho `X-Search-Incomplete: true` avisa que podem faltar itens, porque a Arsha ou os dados do jogo falharam. Sem os dados do jogo, a busca responde só com os negociáveis, e uma busca sem resultado devolve `[]` com o cabeçalho. Ele é legível por clientes web. Veja [Cache](#cache).

### `GET /items/{id}`

Ficha de um item, negociável ou não. Não traz preços.

```json
{
  "id": 695127,
  "name": "Adaga Tuvala",
  "nameEn": "Tuvala Dagger",
  "category": "Arma secundária",
  "description": "Texto do jogo, com as quebras de linha dele.",
  "effects": [],
  "iconUrl": "/items/695127/icon",
  "grade": 3,
  "stats": { "PA": "4–6", "PD": "4", "Peso": "5 LT", "Durabilidade": "100", "Aprimoramento": "até +25" },
  "classes": ["Caçadora", "Mago", "Bruxa"],
  "source": "Dados do jogo de 24/12/2026",
  "versions": 2,
  "hasByproducts": false
}
```

- `name` e `nameEn` seguem a regra da busca: sem nome em inglês, `nameEn` repete o português.
- `description` é o texto do jogo. Sem ele, é o texto de uso; sem os dois, uma frase montada com as classes e os efeitos, ou `null`.
- `effects` traz só o que o texto do jogo não diz, como `EXP de Saúde +75`. Se o texto dá outro valor ao mesmo efeito, o texto prevalece. Veja [Termos em português](#termos-em-português).
- `iconUrl` pode ser um caminho desta API, a completar com o endereço dela, ou uma URL `https`.
- `grade` é o número do jogo, a partir de 0. A API não afirma a que cor ou nome ele corresponde. É `null` sem os dados do jogo.
- `stats` traz só os atributos informados, sem aprimoramento. Pode ser `{}`. Nada é estimado.
- Classes sem nome em português conhecido mantêm o nome do arquivo do jogo.
- `source` diz de onde veio a ficha, em texto para exibir.
- Sem os dados do jogo, a resposta traz o que a Arsha tem: nomes, categoria e imagem. Um item que ela não conhece recebe `GAME_DATA_UNAVAILABLE`.
- `hasByproducts` diz se vale consultar `/items/{id}/byproducts`.

### `GET /items/{id}/icon`

Imagem do item em WebP, tirada de `$GAME_DATA_DIR/icons`. O caminho do arquivo vem do banco, nunca do cliente, e só vale dentro da pasta. A resposta traz `ETag` e `Cache-Control: public, max-age=86400`; quem já tem a imagem recebe 304. Sem imagem, 404.

### `GET /items/{id}/recipes`

Formas de fabricar o item. Traz só o primeiro nível; para a receita de um ingrediente, consulte o ID dele. Assim, um ciclo entre itens não trava a API.

```json
[
  {
    "ids": ["1721"],
    "type": "HEAT",
    "station": null,
    "ingredients": [
      {
        "id": 4057,
        "name": "Fragmento do Cobre Derretido",
        "nameEn": "Melted Copper Shard",
        "iconUrl": "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/4057.png",
        "quantity": 5,
        "level": null,
        "alternatives": []
      }
    ],
    "byproductOf": null
  }
]
```

- `[]` só quando o jogo não traz receita. Sem os dados do jogo, a resposta é um erro, não uma lista vazia.
- `type` é o código do jogo, em inglês. Os conhecidos estão em [Termos em português](#termos-em-português). `station` é o nome da oficina, em português, ou `null`.
- `quantity` é `null` quando o jogo não informa a quantidade. Nunca a trate como 1.
- `level` é o aprimoramento que o ingrediente precisa ter, ou `null`.
- Receitas iguais viram uma, com todos os `ids`, mesmo com os ingredientes em outra ordem.
- `ids` só distingue as receitas de uma mesma resposta. Os valores mudam a cada importação: não os guarde.
- Receitas que só trocam um ingrediente, na mesma quantidade e no mesmo aprimoramento, também viram uma. `alternatives` traz as outras opções dele, com `id`, `name`, `nameEn` e `iconUrl`. O tipo, a oficina, `byproductOf` e o resto têm de ser iguais. Se uma receita varia em mais de uma posição em relação às outras, ou só tem um ingrediente, nada é juntado.
- `nameEn` é `null` nos itens fora do mercado. `name` é `null` quando nem o jogo nomeia o item.
- `byproductOf` traz `id`, `name`, `nameEn` e `iconUrl` do item principal quando este sai como subproduto da receita dele. Nas receitas comuns é `null`.
- A quantidade produzida não aparece, porque o jogo não a informa.

### `GET /items/{id}/uses?offset={n}`

O que dá para fazer com o item, em páginas de 30. Só o primeiro nível.

```json
{
  "total": 7,
  "items": [
    {
      "id": 7103,
      "name": "Farinha de Batata",
      "nameEn": "Potato Flour",
      "iconUrl": "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/7103.png",
      "methods": [{ "type": "GRIND", "station": null }],
      "quantity": 1,
      "level": null
    }
  ],
  "nextOffset": null
}
```

- Uma linha por item produzido, com todas as formas de fazê-lo em `methods`.
- `quantity` é quanto vai do item consultado, não quanto sai do produto. `level` é o aprimoramento que ele precisa ter. Os dois são nulos quando o jogo não informa em alguma das receitas ou quando o valor muda entre elas.
- Ficam de fora o subproduto, porque o item principal já aparece, e a receita que produz o próprio item, que está em `/recipes`.
- Primeiro os negociáveis, depois por nome em português. Aqui, negociável é o que o jogo marca assim, e não a lista da Arsha: a ordem não pode mudar entre duas páginas. A diferença é de cerca de 2% dos casos.

### `GET /items/{id}/byproducts`

Itens que podem sair como subproduto ao fabricar este, com `id`, `name`, `nameEn` e `iconUrl`. O item é o da saída da receita. Sem subproduto, devolve `[]`. O jogo não informa chance nem quantidade.

### `GET /items/{id}/versions?offset={n}`

Outros registros com os mesmos nomes, em páginas de 10, com `offset` a partir de 0.

`{"total": 1, "versions": [...]}`, em que cada versão tem os campos da ficha e `tradable`.

### `GET /items/{id}/sources`

Onde conseguir o item sem fabricar. `[]` quando o jogo não cita nenhuma forma.

```json
[
  { "method": "gathering", "total": 1, "places": ["Batata"] },
  { "method": "nodes", "total": 4, "places": ["Fazenda Bartali", "Fazenda Loggia", "Fazenda Finto"] }
]
```

- `method`: `gathering` (coleta), `nodes` (produção em nodes) ou `vendors` (compra de NPC), nesta ordem.
- Na coleta, `places` diz o que se coleta: planta, minério, animal ou objeto. Os arquivos do jogo não trazem o lugar.
- Nos NPCs, cada entrada é `Nome · Lugar` quando o vendedor fica em um só lugar.
- `places` traz os 3 primeiros, sem repetição, e `total` conta todos.
- Os arquivos do jogo podem estar incompletos. A API não informa ferramenta, chance nem quantidade.

### `GET /items/{id}/sources/{method}?offset={n}`

Tudo de uma forma, em páginas de 50.

```json
{ "total": 4, "places": ["Fazenda Bartali", "Fazenda Loggia", "Fazenda Finto", "Ilha de Iliya"], "nextOffset": null }
```

`nextOffset` é o `offset` da próxima página, ou `null` no fim.

### `GET /market/{id}`

Detalhes de um item escolhido em `/search`. O app não mostra o `id` ao usuário.

`id`: inteiro de 1 a 2147483647.

```json
{
  "id": 16001,
  "region": "SA",
  "name": "Pedra Negra",
  "enhancements": [
    {
      "sid": 0,
      "minEnhance": 0,
      "maxEnhance": 0,
      "basePrice": 129000,
      "currentStock": 167772,
      "totalTrades": 1124439382,
      "priceMin": 120000,
      "priceMax": 300000,
      "lastSoldPrice": 120000,
      "lastSoldAt": "2026-12-26T15:39:16Z"
    }
  ]
}
```

- `name` é `null` quando a Arsha não tem o nome do item em português.
- `enhancements` tem uma entrada por faixa de aprimoramento (no mínimo uma), em ordem de `sid`. `minEnhance` e `maxEnhance` delimitam a faixa.
- Preços são inteiros, em pratas.
- `lastSoldPrice` e `lastSoldAt` (UTC, ISO 8601) são `null` quando não há venda registrada.

### Erros

Todo erro tem este corpo, e `statusCode` repete o status HTTP. Clientes devem decidir por `type`; `message` (o que houve) e `action` (o que fazer) são para mostrar à pessoa e podem mudar. Os tipos e os textos ficam em `errors.py`; a causa real vai só para o log.

```json
{
  "type": "UPSTREAM_TIMEOUT",
  "message": "A fonte demorou demais para responder.",
  "action": "Tente de novo em instantes.",
  "statusCode": 504
}
```

| `statusCode` | `type` | Quando |
| --- | --- | --- |
| 400 | `INVALID_REQUEST` | Outra recusa da API, sem tipo próprio |
| 404 | `ITEM_NOT_FOUND` | ID inexistente; em `/market`, item não negociável; em `/icon`, item sem imagem |
| 404 | `ROUTE_NOT_FOUND` | Rota inexistente |
| 405 | `METHOD_NOT_ALLOWED` | Método diferente de GET |
| 422 | `INVALID_QUERY` | `q` ausente, em branco ou com mais de 100 caracteres |
| 422 | `INVALID_CATEGORY` | `category` desconhecida, ou `sub` que não é dela |
| 422 | `INVALID_OFFSET` | `offset` negativo, não inteiro ou acima do limite |
| 422 | `INVALID_SOURCE` | `method` desconhecido |
| 422 | `INVALID_ITEM_ID` | ID não inteiro ou fora do intervalo |
| 500 | `INTERNAL_ERROR` | Falha inesperada na API |
| 502 | `UPSTREAM_UNAVAILABLE` | Falha de conexão, ou a Arsha respondeu com status diferente de 200 e 429 |
| 502 | `UPSTREAM_INVALID_RESPONSE` | Resposta da Arsha fora do formato esperado |
| 503 | `UPSTREAM_RATE_LIMITED` | A Arsha respondeu 429 |
| 503 | `GAME_DATA_UNAVAILABLE` | O banco não respondeu, não está configurado ou não tem a importação |
| 504 | `UPSTREAM_TIMEOUT` | A Arsha não respondeu em 8 segundos, ou os nomes não carregaram em 15 na busca |

## Dados do jogo no banco local

`npm run db:import-game` grava no banco local os dados e as imagens extraídos do cliente do jogo. As fichas, as receitas e as formas de obtenção vêm deles.

1. Rode `npm run db:migrate`.
2. No `.env`, preencha `GAME_RECIPES_DIR` (pasta com `items.json` e `recipes.json`) e `GAME_DATA_DIR` (pasta com `npcs.json`, `world.json`, `item_enhancements.json`, `asset_redirects.json` e as imagens em `icons/`). As duas ficam fora do repositório: dados, textos e imagens do jogo nunca são versionados.
3. A data do patch vem do fim do nome de `GAME_RECIPES_DIR`, como `receitas-sa-2026-12-24`, ou de `GAME_PATCH`.

- Só aceita um banco em `127.0.0.1`, `::1` ou `localhost`. `bdo_api` apenas lê as tabelas `game_*`.
- Tudo é conferido antes de gravar. A troca é uma transação: em caso de falha, a importação anterior continua valendo.
- As imagens vão para `game_images`, uma linha por conteúdo, identificada pelo começo do SHA-256. Itens com a mesma imagem apontam para a mesma linha. O caminho vem de `asset_redirects.json`; só entra arquivo WebP de dentro da pasta. Depois da importação, a pasta não é mais usada.
- `game_import.names` guarda, comprimidos, os nomes de todos os itens da busca. A API lê esse registro ao iniciar, no lugar das linhas de `game_items`.
- `npm run db:import-game -- --compare` lê os arquivos, mostra o que mudaria no banco local e não grava.
- Depois de importar, não é preciso reiniciar a API: as fichas mudam na hora, e a busca, em até 5 minutos.
- `internal` marca o que não é item: o registro com a imagem de conhecimento do jogo (`_know_icon`) e o que o arquivo traz como `ghost`, só com nome e texto. Se uma receita cita um `ghost`, ele continua como item. O comando diz quantos marcou.
- `game_import` guarda região, patch, data e totais da importação em uso.
- Receita com `countsUnknown` fica com quantidade nula, mesmo que o arquivo traga um número. Um `recipes.json` sem nenhuma marcada é recusado: é a extração antiga, com quantidades erradas.
- Os lugares de produção vêm dos `products` de cada node. O `gatherNodes` do item também cita nodes que produzem outra coisa.
- As cores (`<PAColor...>`) saem dos textos. O nome de uma tecla vira `[tecla do jogo]`, e os outros marcadores são retirados, porque só o jogo sabe preenchê-los.

### Usuário da API

Em produção, a API usa `bdo_api`: lê os dados do jogo e grava só em `source_cache`. O dono do banco roda isto uma vez, antes das migrações, que dão as permissões de cada tabela. No banco local, `docker/init-db.sh` cria os usuários.

```sql
CREATE ROLE bdo_api LOGIN PASSWORD '<senha>';
GRANT CONNECT ON DATABASE <nome do banco> TO bdo_api;
GRANT USAGE ON SCHEMA public TO bdo_api;
```

### Envio para outro banco

`npm run db:send-game` leva os dados do banco local para outro. O destino vem só de `GAME_SEND_DATABASE_URL`, informada na hora: o comando não a lê do `.env`. Fora desta máquina, ela precisa de `sslmode=require`. Os dois bancos precisam das mesmas migrações.

| Opção | Efeito |
| --- | --- |
| nenhuma | Só compara: itens, receitas, NPCs e nodes novos, alterados e removidos, patches, imagens a enviar e tamanho do banco |
| `--send` | Compara, pede a data do patch e grava |
| `--restore` | Volta à versão anterior ao último envio, também com a data. Só volta uma versão |
| `--allow-older` | Aceita um patch mais antigo que o do destino |
| `--allow-drop` | Aceita uma queda de mais de 5% dos itens ou das receitas |

- Só o que mudou é enviado, em uma transação. As consultas não esperam e veem a versão anterior até o fim. Uma falha no meio não muda nada.
- Antes de concluir, um resumo de cada tabela do destino é comparado com o da origem.
- O que o envio trocou fica em `game_previous`, até o envio seguinte.

## Fontes

- **Dados do jogo:** arquivos extraídos do cliente na região SA, importados como descrito acima. Dão textos, atributos, efeitos, receitas, obtenção, imagens e os nomes em português. O patch em uso aparece na ficha.
- **Mercado:** Arsha, `GET https://api.arsha.io/v2/sa/market?lang={pt|en}` para nomes, categorias e vendas, e `GET https://api.arsha.io/v2/sa/item?id={id}&lang=pt` para preços. É a única origem de nomes em inglês.
- **Imagens do mercado:** CDN oficial (`s1.pearlcdn.com`). O app as carrega direto da origem.

Black Desert e seu conteúdo pertencem à Pearl Abyss. O projeto é de fãs, sem vínculo com ela.

Comportamento da Arsha observado em 26/12/2026:

- Devolve um objeto para itens sem aprimoramento e uma lista para os demais.
- Responde 200 para IDs inexistentes, com nome `NONAME` e valores zerados. Itens não negociáveis (ex.: ID 1) têm nome, mas também vêm zerados. Por isso a API responde 404 quando `priceMax` é zero em todas as faixas.
- Na lista do mercado, um item sem tradução vem com o nome `NONAME`.

### Termos em português

Os códigos de tipos e efeitos são em inglês nos arquivos do jogo. Os termos vêm de nomes e textos de itens do próprio jogo, conferidos em 26/12/2026.

| Tipo | Termo | Origem |
| --- | --- | --- |
| `HEAT` | Aquecimento | Aquecimento: Iniciante (36559) |
| `GRIND` | Moagem | Moagem: Iniciante (36557) |
| `DRY` | Desidratação | Desidratação - Iniciante (36555) |
| `SHAKE` | Agitação | Agitação - Profissional |
| `FIREWOOD` | Corte de Madeira | Corte de Madeira: Iniciante (36560) |
| `THINNING` | Filtragem | Filtragem: Iniciante (36556) |
| `COOK`, `ALCHEMY` | Culinária, Alquimia | EXP de Habilidade de Culinária e de Alquimia |
| `ROYALGIFT_ALCHEMY` | Alquimia Imperial | Selo de Retribuição Dourada - [Alquimia Imperial] |
| `ROYALGIFT_COOK` | Culinária Imperial | Selo de Retribuição Dourada - [Culinária Imperial] (1017) |
| `SIMPLE_COOK`, `SIMPLE_ALCHEMY` | Culinária Simples, Alquimia Simples | Textos de itens do jogo |
| `CRAFT` | Fabricação | Método de Fabricação de Papel de Heidel (Manufacturing Method) |
| `GUILD` | Fabricação da Guilda | Composto; não aparece nos textos do jogo |
| `HOUSE` | Oficina | Nomes das oficinas, como Oficina de Minérios |

Os efeitos confirmados estão em `effects.py`. Sem termo confirmado: `underwaterBreathing`, `workerStaminaRecovery`, `fishingSpeed`, `cookingTime`, `alchemyTime`, `processingSuccessRate`, `knowledgeChance`, `higherGradeKnowledgeChance`, `heatstrokeResistance`, `hypothermiaResistance`, `backAttackDamage`, `adventurerAp` e o dano fixo em ataque pelas costas, que vem sem `statId`. A lista vem de uma amostra de cerca de 30 consumíveis; podem existir outros.

### Cache

#### Na memória

A lista do mercado, em português e inglês, fica em memória por 6 horas e serve às categorias e à busca. Se a Arsha falhar, a última lista boa continua valendo, com nova tentativa após 15 segundos. Sem lista nenhuma, `/browse` devolve o erro, e a nova tentativa ocorre após 5 segundos.

A busca junta em memória os nomes do jogo e os do mercado. Uma só carga por vez os lê em paralelo. Ela é compartilhada e continua mesmo que a consulta que a iniciou termine ou desista. A cada 5 minutos a API confere se algo mudou e só então refaz o catálogo. Se uma fonte falhar, o catálogo completo anterior continua valendo; na falta dele, valem as que responderam, com nova tentativa após 15 segundos. Sem nenhuma, a busca devolve o erro, e a nova tentativa ocorre após 5 segundos.

A busca espera a carga por até 15 segundos (`catalog.SEARCH_WAIT_SECONDS`). Em uma instância nova, a primeira levou 5,4 segundos, quase tudo na Arsha. Clientes devem esperar 25 segundos. A ficha, as receitas e os subprodutos esperam no máximo 2,5 segundos (`catalog.SHEET_WAIT_SECONDS`), contados do início da carga. Depois disso saem só com os dados do jogo, sem nome em inglês nem imagem do mercado.

Com o banco dormindo, a primeira consulta o acorda. Se ele não responder em 3 segundos, ou 6 na carga dos nomes, a parte que depende dele devolve `GAME_DATA_UNAVAILABLE`, e o mercado segue. Uma conexão parada há 60 segundos é trocada, porque pode não existir mais do outro lado.

Fichas, receitas e obtenção são lidas do banco a cada consulta, em até 3 segundos. Nada delas fica em memória.

Na Vercel, a instância pode ser suspensa depois da resposta. Nesse caso, a carga para e só continua, ou recomeça, em uma consulta seguinte. Isso ainda não foi testado lá.

Os preços ficam em memória por 60 segundos, até 1.000 itens. Um preço vencido nunca é mostrado, nem com a Arsha fora. Erros não são guardados.

Consultas simultâneas ao mesmo preço fazem uma só chamada à Arsha e recebem o mesmo resultado, inclusive a falha.

Cada instância da API tem o próprio cache em memória. Na Vercel, a primeira busca de uma instância nova é mais lenta.

#### No banco

Com `CACHE_SOURCES` e `DATABASE_URL`, a leitura das listas e dos preços segue a ordem memória, banco e Arsha. Reiniciar a API não repete consultas dentro da validade, que é a mesma da memória e conta a partir da resposta da Arsha.

- Tudo fica na tabela `source_cache`, criada por `npm run db:migrate`: fonte, recurso, conteúdo reduzido ao que a API usa e comprimido, `fetched_at` e `last_opened_at`.
- Vencida, uma lista só é usada se a Arsha falhar. Preço vencido não é usado.
- Consultar um preço renova `last_opened_at`, no máximo uma vez a cada validade. O que passa de 30 dias sem abertura é apagado aos poucos, 100 registros a cada gravação.
- As listas têm um registro por idioma e não são apagadas.
- Um 404, um erro ou uma resposta inválida não é gravado.
- Cada operação tem 1,5 segundo. Se o banco falhar, a API registra um aviso sem a URL, segue pela Arsha e só tenta o cache de novo após 30 segundos.

Ao mudar o formato de um registro em `prices.py` ou `listing.py`, esvazie a tabela local com `TRUNCATE source_cache`. Sem isso, o formato antigo pode valer até vencer.

#### No navegador e na CDN

As respostas GET dizem por quanto tempo podem ser repetidas. `Vercel-CDN-Cache-Control` vale só para a CDN da Vercel. Os tempos estão em `http_cache.py`.

| Resposta | Navegador | CDN |
| --- | --- | --- |
| Imagem, no endereço com a versão | 1 ano | 1 ano |
| Ficha, receitas, o que dá para fazer, subprodutos, outras versões, obtenção, categorias e imagem sem a versão | 5 min | 11 h, mais 12 h entregando a anterior enquanto busca a nova |
| Busca e `/browse` | 1 min | 5 min, mais 5 min do mesmo modo |
| Preço | Sempre confere | O que resta dos 60 s da API |
| Erro, `/health` e resposta incompleta | Não guarda | Não guarda |

- Uma importação nova aparece em até 1 dia, sem deploy.
- Logo depois de a API iniciar, a ficha pode sair sem os dados da Arsha. Essa resposta é incompleta e não é guardada.
- `CDN_CACHE=off` desliga a CDN em todas as rotas. Mudar a variável na Vercel exige um novo deploy.

## Pontos para testes

- `npm test` não acessa a rede: `tests/no_network.py` bloqueia tudo, menos o banco de teste local, e reprova o teste que tentar. `npm run test:live` consulta a Arsha real, só a pedido.
- `tests/local_data.py` compara a API com o banco local, já com os dados do jogo importados: ficha, imagem, busca nos dois idiomas, receitas, ingredientes e obtenção de cerca de 40 itens de todas as categorias. Fica fora do `npm test`, porque depende da importação e da Arsha. Com a API no ar, na raiz do projeto:

  ```sh
  set -a; . ./.env; set +a
  BDO_API_URL=http://127.0.0.1:8000 PYTHONPATH=tests api/.venv/bin/python -B tests/local_data.py
  ```

  Com `npm run dev`, troque `127.0.0.1` pelo endereço da rede em que a API escuta.
- Os testes do cache, da importação e dos dados do jogo no banco usam o `bdo_test` de `TEST_DATABASE_URL`, apagam as tabelas dele e são pulados se a variável faltar.
- `main.get_http_client` é uma dependência do FastAPI: substitua-a em `app.dependency_overrides` por um `httpx.AsyncClient` com `MockTransport` para simular a Arsha.
- `store.now` é o relógio da validade e da retenção no banco. `cache.monotonic`, `listing.monotonic` e `catalog.monotonic` são os da memória.
- `main.catalog` guarda o cache da busca. A carga dele usa a mesma dependência de cliente HTTP. `main.prices` guarda o de preços. `main.game` lê os dados do jogo; `tests/offline.py` traz um substituto em memória, com exemplos inventados.
- `tests/test_sleeping_database.py` põe entre a API e o `bdo_test` um intermediário que atrasa, prende ou recusa as conexões.
- Duas suítes não usam o `bdo_test` ao mesmo tempo: a segunda espera a primeira terminar.
- `arsha.TIMEOUT_SECONDS`, `catalog.SHEET_WAIT_SECONDS`, `catalog.SEARCH_WAIT_SECONDS`, `catalog.TTL_SECONDS`, `catalog.PARTIAL_TTL_SECONDS` e `catalog.ERROR_TTL_SECONDS` são lidos a cada chamada e podem ser reduzidos.

## Vercel

O projeto deve ter `api/` como Root Directory. A Vercel detecta o FastAPI em `requirements.txt` e carrega `app` de `main.py`, sem `vercel.json`. Nenhum deploy foi feito.

Dados e imagens do jogo ficam só no banco, e nada deles entra no deploy. Sem o [envio](#envio-para-outro-banco), lá funcionam as categorias, os preços e a busca de negociáveis.

Para servir o site, configure `BDO_ALLOWED_ORIGINS` no projeto da Vercel, só com o endereço dele. `DATABASE_URL` usa o [usuário restrito](#usuário-da-api) e entra só no ambiente Production.
