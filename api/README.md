# Guia BDO API

API em FastAPI que consulta o mercado central do Black Desert (região SA) pela [Arsha API](https://api.arsha.io). Não usa credenciais.

## Executar

Requer Python 3.12 ou mais novo (`.python-version` indica 3.14). Dentro de `api/`:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` permite o acesso de um celular na mesma rede. A documentação interativa fica em `http://localhost:8000/docs`.

### Configuração

| Variável | Obrigatória | Uso |
| --- | --- | --- |
| `BDO_ALLOWED_ORIGINS` | Não | Origens de navegador que podem consultar a API, separadas por vírgula |
| `CACHE_SOURCES` | Não | Fontes guardadas no banco: `arsha`, `velia` e `wiki`, separadas por vírgula. Vazia, nada é guardado. Com um valor desconhecido, a API não inicia |
| `DATABASE_URL` | Não | Banco do cache, com o usuário `bdo_api`. Só é usada se `CACHE_SOURCES` tiver alguma fonte |

Fora do ambiente local, deixe `CACHE_SOURCES` vazia: a Velia Inn e o BDO Database não autorizaram guardar os dados deles.

Cada origem segue o formato `https://dominio[:porta]` (ou `http://`), em minúsculas, sem barra final, caminho ou curinga. Com um valor inválido, a API não inicia. Sem a variável, nenhuma origem é liberada; o app nativo funciona do mesmo jeito.

Para usar o Expo Web em desenvolvimento:

```sh
BDO_ALLOWED_ORIGINS=http://localhost:8081 .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

O CORS só libera GET, sem credenciais. Um preflight recusado recebe 400 em texto simples, fora do formato de erro abaixo.

## Contratos

### `GET /health`

`200` com `{"status": "ok"}`. Indica só que a API está no ar; não consulta a Arsha.

### `GET /categories`

Categorias da tela inicial, na ordem de exibição: `[{"key": "materiais", "name": "Materiais", "subs": [{"key": "minerios", "name": "Minérios e gemas"}]}]`. A lista é fixa e não consulta nenhuma fonte.

### `GET /browse?category={chave}&sub={chave}&offset={n}`

Itens do Mercado Central em uma categoria, em páginas de 30: `{"total": 299, "items": [...]}`, com itens no formato de `/search`. Sem `category`, usa `todos`; `sub` é opcional.

- A ordem é por total acumulado de vendas (`totalTrades` da Arsha), do maior para o menor; no empate, pelo menor ID. Não indica o que está em alta agora.
- `todos` reúne tudo menos `outros`, que tem itens de pérola, munição e códigos desconhecidos.
- Itens de mesmo nome em português e inglês formam uma linha por filtro, a do mais vendido. Aqui `versions` conta só os negociáveis; na ficha, conta todos.
- Usa só a Arsha: não espera a Velia Inn nem o BDO Database. Se um idioma falhar, usa o outro.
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
- O nome em português é o da Arsha, igual ao do mercado. A Velia Inn só preenche o que a Arsha não tem. Um nome da Velia diferente do exibido continua servindo de termo de busca: "Lingote de Bronze" encontra a Barra de Bronze.
- Sem o nome em um idioma, o campo repete o do outro.
- `iconUrl` é `null` nos itens não negociáveis, exceto na Adaga Tuvala 695127: a lista não consulta a ficha de cada item.
- Registros com os mesmos nomes em português e inglês, sem contar acento e caixa, formam uma linha só. `versions` diz quantos são, e `/items/{id}/versions` traz os outros. Se só um dos nomes coincide, as linhas ficam separadas.
- A linha usa o registro principal: o negociável; depois o que tem categoria; depois o de menor ID. Exceção: nos pares Tuvala 694xxx e 695xxx, o 695xxx vem antes do 694xxx. A exceção se apoia em dois pares conferidos na fonte (694105 e 694127 não têm atributos, categoria nem imagem), de 52 existentes.

O cabeçalho `X-Search-Incomplete: true` avisa que podem faltar itens, porque uma fonte de nomes falhou ou ainda carrega. Ele é legível por clientes web. Veja [Cache](#cache).

### `GET /items/{id}`

Ficha de um item, negociável ou não. Não traz preços.

```json
{
  "id": 695127,
  "name": "Adaga Tuvala",
  "nameEn": "Tuvala Dagger",
  "category": "Arma secundária",
  "description": "Adaga de temporada para Caçadora, Mago e Bruxa, com um corvo gravado. Não aceita Pedras de Caphras.",
  "iconUrl": "https://bdodb.wiki/assets/game/icons/new_icon/06_pc_equipitem/00_common/08_subweapon/00694127.webp",
  "stats": { "PA": "4–6", "PD": "4", "Precisão": "1", "Evasão": "2", "Redução de dano": "2", "Peso": "5 LT", "Durabilidade": "100" },
  "classes": ["Caçadora", "Mago", "Bruxa"],
  "sourceUrl": "https://bdodb.wiki/items/tuvala-dagger",
  "versions": 2,
  "hasByproducts": false
}
```

- `name` segue a regra da busca. `nameEn` é o do BDO Database e, se ele falhar, o do catálogo.

- `stats` traz só os atributos que a fonte informa, sem aprimoramento. Pode ser `{}`.
- `category`, `description`, `iconUrl` e `sourceUrl` são `null` quando a fonte não tem o dado; `classes` pode ser `[]`. Nada é estimado.
- `description` é um texto próprio, montado com campos estruturados. O texto original em inglês não é copiado.
- Classes sem nome em português conhecido mantêm o nome em inglês.
- Se o BDO Database falhar, a resposta traz só nomes, categoria e ícone do catálogo.
- Em consumíveis, `description` traz efeitos, duração e recarga, montados com `data.effects`: "Efeitos: EXP de Saúde +75; Acerto Crítico +1. Duração de 60 min. Recarga de 30 min." Efeito sem termo confirmado em português não aparece pelo nome, mas o texto avisa que ele existe. Veja [Termos em português](#termos-em-português).
- `hasByproducts` diz se vale consultar `/items/{id}/byproducts`.
- A raridade não aparece. A fonte traz `grade` como número de 0 a 4, sem prova da correspondência com os nomes do jogo.

### `GET /items/{id}/recipes`

Formas de fabricar o item. Traz só o primeiro nível; para a receita de um ingrediente, consulte o ID dele. Assim, um ciclo entre itens não trava a API.

```json
[
  {
    "ids": ["4067-0"],
    "type": "HEAT",
    "station": null,
    "ingredients": [
      {
        "id": 4057,
        "name": "Fragmento do Cobre Derretido",
        "nameEn": "Melted Copper Shard",
        "iconUrl": "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/4057.png",
        "quantity": 5,
        "alternatives": []
      }
    ],
    "byproductOf": null
  }
]
```

- `[]` só quando a fonte confirma que não há receita. Falha em qualquer receita listada devolve erro, para não omitir dados em silêncio.
- `type` e `station` vêm da fonte, em inglês. Os tipos conhecidos estão em [Termos em português](#termos-em-português).
- A fonte repete receitas iguais. Elas viram uma, com todos os `ids`, mesmo com os ingredientes em outra ordem.
- Receitas que só trocam um ingrediente, na mesma quantidade, também viram uma. `alternatives` traz as outras opções dele, com `id`, `name`, `nameEn` e `iconUrl`. O tipo, a oficina, `byproductOf` e o resto têm de ser iguais. Se uma receita varia em mais de uma posição em relação às outras, ou só tem um ingrediente, nada é juntado.
- `id` é `null` quando a fonte pede algo que não é um item. `name` e `nameEn` são `null` quando nenhuma fonte tem o nome. Sem nome em português, `name` repete o inglês: é o caso do Cottonseed Oil (9022), que falta na Arsha e na Velia.
- `byproductOf` traz `id`, `name`, `nameEn` e `iconUrl` do item principal quando este sai como subproduto da receita dele. Nas receitas comuns é `null`.
- A quantidade produzida não aparece, porque a fonte não a informa nas receitas conferidas.

### `GET /items/{id}/byproducts`

Itens que podem sair como subproduto ao fabricar este, com `id`, `name`, `nameEn` e `iconUrl`. O item é o da saída da receita. Sem subproduto, devolve `[]`. A fonte não informa chance nem quantidade.

### `GET /icons?ids={id},{id}`

Imagens, por ID, de itens que a receita ou os subprodutos trouxeram com `iconUrl` nulo. Aceita até 20 IDs.

```json
{ "8201": "https://bdodb.wiki/assets/..." }
```

- A receita não espera por elas. O cliente as pede depois, e só para o que está à mostra.
- Traz só as encontradas. Falha da fonte não vira erro: o item fica de fora.
- Usa o mesmo registro da ficha, com o mesmo cache. Abrir o item depois não repete a leitura.

### `GET /items/{id}/versions?offset={n}`

Outros registros com os mesmos nomes, em páginas de 10, com `offset` a partir de 0. Cada um exige uma leitura do BDO Database.

`{"total": 1, "versions": [...]}`, em que cada versão tem os campos da ficha e `tradable`. Sem `sourceUrl`, a fonte não tem o registro ou falhou.

### `GET /items/{id}/sources`

Onde conseguir o item sem fabricar. `[]` quando a fonte não cita nenhuma forma.

```json
[
  { "method": "gathering", "origin": { "name": "Batata", "nameEn": "Potato" }, "total": 32, "places": ["Fazenda Bartali", "Fazenda Finto", "Ilha de Iliya"] },
  { "method": "nodes", "origin": null, "total": 4, "places": [] }
]
```

- `method`: `fishing` (pesca), `gathering` (coleta), `hunting` (caça), `nodes` (produção em nodes) ou `vendors` (compra de NPC), nesta ordem.
- `origin` só existe na coleta, com um grupo para cada planta, minério, animal ou objeto. `total` pode ser 0, porque a fonte lista muitos animais sem lugar.
- `places` traz no máximo 3 nomes, sem repetição. Nos nodes vem vazio, porque cada lugar exige uma leitura.
- Na caça, cada lugar é uma zona, como `Ruínas Cadry · Nível 55`. O nível é um dado da zona; a fonte não diz se é o recomendado.
- Os nomes ficam em inglês quando não há um único nome em português para eles. Nomes de NPCs nunca são traduzidos.
- A fonte é o catálogo NA/EU e pode estar incompleta. A API não informa ferramenta, chance nem quantidade.

### `GET /items/{id}/sources/{method}?origin={nameEn}&offset={n}`

Todos os lugares de uma forma, em páginas de 50, ou de 10 nos nodes. Em `gathering`, `origin` é obrigatório e recebe o `nameEn` do grupo.

```json
{ "total": 4, "places": ["Fazenda Bartali", "Fazenda Loggia"], "unnamed": 0, "nextOffset": null }
```

- `nextOffset` é o `offset` da próxima página, ou `null` no fim.
- Nos nodes, `total` conta pontos de produção. Dois pontos no mesmo lugar viram um nome, e `unnamed` conta os que a fonte não localiza.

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
| 404 | `ITEM_NOT_FOUND` | ID inexistente ou, em `/market`, item não negociável |
| 404 | `ROUTE_NOT_FOUND` | Rota inexistente |
| 405 | `METHOD_NOT_ALLOWED` | Método diferente de GET |
| 422 | `INVALID_QUERY` | `q` ausente, em branco ou com mais de 100 caracteres |
| 422 | `INVALID_CATEGORY` | `category` desconhecida, ou `sub` que não é dela |
| 422 | `INVALID_OFFSET` | `offset` negativo, não inteiro ou acima do limite |
| 422 | `INVALID_SOURCE` | `method` desconhecido, ou `origin` ausente ou que não é do item |
| 422 | `INVALID_ITEM_ID` | ID não inteiro ou fora do intervalo. Em `/icons`, também lista vazia ou com mais de 20 |
| 500 | `INTERNAL_ERROR` | Falha inesperada na API |
| 502 | `UPSTREAM_UNAVAILABLE` | Falha de conexão, ou a fonte respondeu com status diferente de 200 e 429 |
| 502 | `UPSTREAM_INVALID_RESPONSE` | Resposta da fonte fora do formato esperado, ou receita listada que não existe |
| 503 | `UPSTREAM_RATE_LIMITED` | A fonte respondeu 429 |
| 504 | `UPSTREAM_TIMEOUT` | A fonte não concluiu a resposta no prazo: 8 segundos para a Arsha, 5 por leitura do BDO Database, 20 para o conjunto de receitas, 10 na busca pelos nomes |

## Dados do jogo no banco local

`npm run db:import-game` grava no banco local os dados extraídos do cliente do jogo. A API ainda não os usa.

1. Rode `npm run db:migrate`.
2. No `.env`, preencha `GAME_RECIPES_DIR` (pasta com `items.json` e `recipes.json`) e `GAME_DATA_DIR` (pasta com `npcs.json`, `world.json` e `item_enhancements.json`). As duas ficam fora do repositório: dados, textos e imagens do jogo nunca são versionados.
3. A data do patch vem do fim do nome de `GAME_RECIPES_DIR`, como `receitas-sa-2026-12-24`, ou de `GAME_PATCH`.

- Só aceita um banco em `127.0.0.1`, `::1` ou `localhost`. `bdo_api` apenas lê as tabelas `game_*`.
- Tudo é conferido antes de gravar. A troca é uma transação: em caso de falha, a importação anterior continua valendo.
- `game_import` guarda região, patch, data e totais da importação em uso.
- Receita com `countsUnknown` fica com quantidade nula, mesmo que o arquivo traga um número. Um `recipes.json` sem nenhuma marcada é recusado: é a extração antiga, com quantidades erradas.
- Os lugares de produção vêm dos `products` de cada node. O `gatherNodes` do item também cita nodes que produzem outra coisa.
- As cores (`<PAColor...>`) saem dos textos. O nome de uma tecla vira `[tecla do jogo]`, e os outros marcadores são retirados, porque só o jogo sabe preenchê-los.

## Fontes

- **Nomes:** Arsha, `GET https://api.arsha.io/v2/sa/market?lang={pt|en}`, só itens negociáveis.
- **Nomes dos não negociáveis e categorias:** [`items_all.json`](https://raw.githubusercontent.com/andreivreja/veliainn-market-resources/main/data/items_all.json), campos `locale_name.pt` e `locale_name.us`. São 40.621 itens, 1.675 deles sem nome em nenhum dos dois idiomas. Dados de [veliainn-market-resources](https://github.com/andreivreja/veliainn-market-resources), do [veliainn.com](https://veliainn.com), que os oferece a desenvolvedores no README. A API os lê em tempo de execução; não versione uma cópia. O repositório não declara licença, e a última atualização foi em maio de 2023.
- **Fichas e receitas:** [BDO Database](https://bdodb.wiki), JSON público `GET https://bdodb.wiki/api/catalogue/{items|recipes|nodes}/{id}?locale=en`, consultado sob demanda, com prazo de 5 segundos e no máximo 5 leituras simultâneas por instância. Os [termos](https://bdodb.wiki/terms) liberam a leitura dos JSON públicos por programas, mas pedem para não reproduzir o conteúdo em outro lugar. Por isso a API usa só dados estruturados e o link da fonte. A ficha da Adaga Tuvala 695127 fica em `items.py`, com texto próprio. A 694127 mostra só o que o registro dela tem: nomes e link.
- **Imagens:** CDN do mercado oficial para negociáveis (`s1.pearlcdn.com`) e BDO Database nas fichas. O app carrega as imagens direto da origem; nenhuma é copiada.
- **Mercado:** Arsha, `GET https://api.arsha.io/v2/sa/item?id={id}&lang=pt`.

Comportamento da Arsha observado em 26/12/2026:

- Devolve um objeto para itens sem aprimoramento e uma lista para os demais.
- Responde 200 para IDs inexistentes, com nome `NONAME` e valores zerados. Itens não negociáveis (ex.: ID 1) têm nome, mas também vêm zerados. Por isso a API responde 404 quando `priceMax` é zero em todas as faixas.

- Na lista do mercado, um item sem tradução vem com o nome `NONAME`.

### Obtenção no BDO Database

Conferido em 26/12/2026 em cerca de 20 itens:

- Os nodes vêm de `producedAt`: nos registros conferidos, o node lista o item entre os próprios `products`. `gatherNodes` não serve, porque também cita nodes que produzem outra coisa (ex.: 175, de cobre, no Minério de Ferro).
- A origem da coleta sai do nome do ponto, `Origem (Lugar)`. `gatheredFrom` a completa, mas pode faltar (ex.: Repolho, 7318).
- As zonas de caça vêm de `foundIn`. Em 20 conferências, 10 zonas para cada um dos itens 16001 e 721003, o item estava no `loot` da zona. A API não lê as zonas.
- As missões relacionadas não são usadas.
- Lugares, plantas e animais recebem o nome em português do item de mesmo nome em inglês nas fontes de nomes, se houver só um.

### Termos em português

A fonte dos tipos e efeitos só existe em inglês. Os termos vêm de nomes de itens do próprio jogo no `items_all.json`, conferidos em 26/12/2026.

| Tipo | Termo | Origem |
| --- | --- | --- |
| `HEAT` | Aquecimento | Aquecimento: Iniciante (36559) |
| `GRIND` | Moagem | Moagem: Iniciante (36557) |
| `DRY` | Desidratação | Desidratação - Iniciante (36555) |
| `SHAKE` | Agitação | Agitação - Profissional |
| `FIREWOOD` | Corte de Madeira | Corte de Madeira: Iniciante (36560) |
| `THINNING` | Diluição | A fonte o chama de Filtering; no jogo, Diluição: Iniciante (36556) |
| `COOK`, `ALCHEMY` | Culinária, Alquimia | EXP de Habilidade de Culinária e de Alquimia |
| `ROYALGIFT_ALCHEMY` | Alquimia Imperial | Selo de Retribuição Dourada - [Alquimia Imperial] |
| `ROYALGIFT_COOK` | Culinária Imperial | Composto, por analogia com o anterior |
| `SIMPLE_COOK`, `SIMPLE_ALCHEMY` | Culinária Simples, Alquimia Simples | Tradução de Simple Cooking e Simple Alchemy, do guia oficial, que só existe em inglês |
| `CRAFT` | Fabricação | Método de Fabricação de Papel de Heidel (Manufacturing Method) |
| `GUILD` | Fabricação da Guilda | Composto; a fonte o chama de Guild crafting |
| `HOUSE` | Oficina | Tradução de Workshop, nome usado pela fonte |

Os efeitos confirmados estão em `effects.py`. Sem termo confirmado: `underwaterBreathing`, `workerStaminaRecovery`, `fishingSpeed`, `cookingTime`, `alchemyTime`, `processingSuccessRate`, `knowledgeChance`, `higherGradeKnowledgeChance`, `heatstrokeResistance`, `hypothermiaResistance`, `backAttackDamage`, `adventurerAp` e o dano fixo em ataque pelas costas, que vem sem `statId`. A lista vem de uma amostra de cerca de 30 consumíveis; podem existir outros.

### Cache

A lista do mercado, em português e inglês, fica em memória por 6 horas e serve às categorias e à busca. Se a Arsha falhar, a última lista boa continua valendo, com nova tentativa após 15 segundos. Sem lista nenhuma, `/browse` devolve o erro, e a nova tentativa ocorre após 5 segundos. A primeira consulta de uma instância levou cerca de 3,5 segundos.

A busca guarda o catálogo em memória por 24 horas. Uma só carga por vez baixa as três listas em paralelo. Ela é compartilhada e continua mesmo que a consulta que a iniciou termine ou desista. Se alguma fonte falhar, a API mantém o catálogo anterior ou, na falta dele, usa as fontes que responderam, e tenta de novo após 15 segundos. Enquanto o catálogo estiver incompleto, uma busca sem resultado devolve o erro da fonte, ou `UPSTREAM_TIMEOUT` se a carga não terminou, e não `[]`. Durante a atualização diária, o catálogo anterior continua valendo. Sem catálogo nenhum, toda busca devolve o erro, e a nova tentativa ocorre após 5 segundos.

O download de `items_all.json` (29 MB, 4,6 MB comprimidos) pode ser lento ou travar. A carga faz uma tentativa de até 60 segundos. A busca espera no máximo 10 (`catalog.SEARCH_WAIT_SECONDS`) e depois responde com os itens da Arsha e o cabeçalho `X-Search-Incomplete: true`. O cabeçalho também aparece quando alguma fonte de nomes falhou. Clientes devem esperar 25 segundos.

Na Vercel, a instância pode ser suspensa depois da resposta. Nesse caso, a carga para e só continua, ou recomeça, em uma consulta seguinte. Isso ainda não foi testado lá. As buscas seguintes usam o cache.

Ficha, receitas e subprodutos não dependem desse download. Eles esperam pela Velia no máximo 2,5 segundos, contados do início da carga (`catalog.VELIA_WAIT_SECONDS`). Depois disso, usam os nomes da Arsha e os da fonte, e um item não negociável pode sair em inglês. A resposta incompleta não fica em cache: a consulta seguinte ao fim da carga já traz o português. A ficha só espera mais, pelo mesmo prazo da busca, quando nem a Arsha nem o BDO Database têm o item.

Os registros do BDO Database, de itens, receitas e nodes, ficam em memória por 24 horas, até 1.000. Das relações de um item, o cache guarda só as receitas e os nomes de lugares e NPCs. Se a fonte falhar, um registro vencido que ainda esteja em memória cobre a falha.

Os preços ficam em memória por 60 segundos, até 1.000 itens. Um preço vencido nunca é mostrado, nem com a Arsha fora. Erros nunca entram nesses dois caches.

Consultas simultâneas ao mesmo preço ou registro fazem uma só chamada à fonte e recebem o mesmo resultado, inclusive a falha.

Cada instância da API tem o próprio cache em memória. Na Vercel, a primeira busca de uma instância nova é mais lenta.

#### No banco

Com `CACHE_SOURCES` e `DATABASE_URL`, a leitura segue a ordem memória, banco e fonte. Reiniciar a API não repete consultas dentro da validade, que é a mesma da memória e conta a partir da resposta da fonte.

- Tudo fica na tabela `source_cache`, criada por `npm run db:migrate`: fonte, recurso, conteúdo reduzido ao que a API usa, `fetched_at` e `last_opened_at`.
- Vencido, o registro só é usado se a fonte falhar. Preço vencido não é usado.
- Abrir uma ficha, uma receita ou o que elas mostram renova `last_opened_at`. Quando a memória atende, a renovação ocorre no máximo uma vez por hora. O que passa de 30 dias sem abertura é apagado aos poucos, 100 registros a cada gravação.
- As listas da Arsha e da Velia Inn têm um registro por idioma e não são apagadas. Pesquisar e navegar pelas categorias só grava essas listas.
- Um 404, um erro ou uma resposta inválida não é gravado.
- Cada operação tem 1 segundo. Se o banco falhar, a API registra um aviso sem a URL, segue pelas fontes e só tenta o banco de novo após 30 segundos.

Ao mudar o formato de um registro em `wiki.py`, `listing.py` ou `catalog.py`, esvazie a tabela local com `TRUNCATE source_cache`. Sem isso, o formato antigo pode valer até vencer.

## Pontos para testes

- `npm test` não acessa a rede: `tests/no_network.py` bloqueia tudo, menos o banco de teste local, e reprova o teste que tentar. `npm run test:live` consulta a Arsha real, só a pedido.
- Os testes do cache no banco usam o `bdo_test` de `TEST_DATABASE_URL`, apagam as tabelas dele e são pulados se a variável faltar.

- `main.get_http_client` é uma dependência do FastAPI: substitua-a em `app.dependency_overrides` por um `httpx.AsyncClient` com `MockTransport` para simular a Arsha.
- `store.now` é o relógio da validade e da retenção no banco. `cache.monotonic`, `listing.monotonic` e `catalog.monotonic` são os da memória.
- `main.catalog` guarda o cache da busca. A carga dele usa a mesma dependência de cliente HTTP. `main.wiki` guarda o de fichas e receitas, e `main.prices`, o de preços.
- `arsha.TIMEOUT_SECONDS`, `catalog.ITEMS_TIMEOUT_SECONDS`, `catalog.VELIA_WAIT_SECONDS`, `catalog.SEARCH_WAIT_SECONDS`, `catalog.TTL_SECONDS`, `catalog.PARTIAL_TTL_SECONDS` e `catalog.ERROR_TTL_SECONDS` são lidos a cada chamada e podem ser reduzidos.

## Vercel

O projeto deve ter `api/` como Root Directory. A Vercel detecta o FastAPI em `requirements.txt` e carrega `app` de `main.py`, sem `vercel.json`. Nenhum deploy foi feito.

Para servir um cliente web, configure `BDO_ALLOWED_ORIGINS` no projeto da Vercel.
