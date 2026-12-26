# BDO Companion API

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

Cada origem segue o formato `https://dominio[:porta]` (ou `http://`), em minúsculas, sem barra final, caminho ou curinga. Com um valor inválido, a API não inicia. Sem a variável, nenhuma origem é liberada; o app nativo funciona do mesmo jeito.

Para usar o Expo Web em desenvolvimento:

```sh
BDO_ALLOWED_ORIGINS=http://localhost:8081 .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

O CORS só libera GET, sem credenciais. Um preflight recusado recebe 400 em texto simples, fora do formato de erro abaixo.

## Contratos

### `GET /health`

`200` com `{"status": "ok"}`. Indica só que a API está no ar; não consulta a Arsha.

### `GET /search?q={nome}`

Busca itens do jogo pelo nome em português ou inglês, inclusive os não negociáveis. `q` tem de 1 a 100 caracteres e não pode ser só espaços.

```json
[{ "id": 4001, "name": "Minério de Ferro", "nameEn": "Iron Ore" }]
```

- Aceita parte do nome e ignora acentos, caixa e espaços extras.
- Devolve todos os itens encontrados, sem limite: primeiro os de nome igual ao texto, depois os que começam com ele, depois os demais, em ordem alfabética. Sem resultado, devolve `[]`.
- Se a Arsha não tem o nome em um idioma, o campo repete o nome do outro.
- Itens diferentes podem ter os mesmos nomes. Só o `id` os distingue; os negociáveis vêm primeiro.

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

Todos seguem o mesmo formato. Clientes devem usar `code`; `message` pode mudar.

```json
{ "error": { "code": "ITEM_NOT_FOUND", "message": "Item não encontrado no mercado." } }
```

| Status | `code` | Quando |
| --- | --- | --- |
| 404 | `ITEM_NOT_FOUND` | ID inexistente ou item não negociável |
| 404 | `ROUTE_NOT_FOUND` | Rota inexistente |
| 405 | `METHOD_NOT_ALLOWED` | Método diferente de GET |
| 422 | `INVALID_QUERY` | `q` ausente, em branco ou com mais de 100 caracteres |
| 422 | `INVALID_ITEM_ID` | ID não inteiro ou fora do intervalo |
| 500 | `INTERNAL_ERROR` | Falha inesperada na API |
| 502 | `UPSTREAM_UNAVAILABLE` | Falha de conexão, ou a fonte respondeu com status diferente de 200 e 429 |
| 502 | `UPSTREAM_INVALID_RESPONSE` | Resposta da Arsha fora do formato esperado |
| 503 | `UPSTREAM_RATE_LIMITED` | A Arsha respondeu 429 |
| 504 | `UPSTREAM_TIMEOUT` | A fonte não concluiu a resposta no prazo: 8 segundos para a Arsha, 2 tentativas de 10 segundos para `items_all.json` |

## Fontes

- **Nomes:** [`items_all.json`](https://raw.githubusercontent.com/andreivreja/veliainn-market-resources/main/data/items_all.json), campos `locale_name.pt` e `locale_name.us`. São 40.621 itens, 1.675 deles sem nome em nenhum dos dois idiomas. Dados de [veliainn-market-resources](https://github.com/andreivreja/veliainn-market-resources), do [veliainn.com](https://veliainn.com), que os oferece a desenvolvedores no README. A API os lê em tempo de execução; não versione uma cópia. O repositório não declara licença, e a última atualização foi em maio de 2023.
- **Mercado:** Arsha, `GET https://api.arsha.io/v2/sa/item?id={id}&lang=pt`.
- **Nomes que faltam:** Arsha, `GET https://api.arsha.io/v2/sa/market?lang={pt|en}`. Preenche os itens ausentes da primeira fonte (3.777 em 26/12/2026) e a substitui se ela falhar.

Comportamento da Arsha observado em 26/12/2026:

- Devolve um objeto para itens sem aprimoramento e uma lista para os demais.
- Responde 200 para IDs inexistentes, com nome `NONAME` e valores zerados. Itens não negociáveis (ex.: ID 1) têm nome, mas também vêm zerados. Por isso a API responde 404 quando `priceMax` é zero em todas as faixas.

- Na lista do mercado, um item sem tradução vem com o nome `NONAME`.

### Cache

A busca guarda o catálogo em memória por 24 horas. Um lock garante uma só atualização por vez, que baixa as três listas em paralelo. Se alguma fonte falhar, a API mantém o catálogo anterior ou, na falta dele, usa as fontes que responderam, e tenta de novo após 15 segundos. Enquanto o catálogo estiver incompleto, uma busca sem resultado devolve o erro da fonte, e não `[]`. Sem catálogo nenhum, toda busca devolve o erro, e a nova tentativa ocorre após 5 segundos.

O download de `items_all.json` (29 MB, 4,6 MB comprimidos) pode ser lento ou travar. Ele tem prazo de 10 segundos e uma nova tentativa se o prazo estourar. Assim, a primeira busca de uma instância pode levar até cerca de 20 segundos; clientes devem esperar 25. As buscas seguintes usam o cache.

Cada instância da API tem o próprio cache. Na Vercel, a primeira busca de uma instância nova é mais lenta. `GET /market/{id}` não usa cache, para mostrar preços atuais.

## Pontos para testes

- `main.get_http_client` é uma dependência do FastAPI: substitua-a em `app.dependency_overrides` por um `httpx.AsyncClient` com `MockTransport` para simular a Arsha.
- `main.catalog` guarda o cache da busca. Substitua-o por um `catalog.Catalog()` novo para isolar um teste.
- `arsha.TIMEOUT_SECONDS`, `catalog.ITEMS_TIMEOUT_SECONDS`, `catalog.TTL_SECONDS`, `catalog.PARTIAL_TTL_SECONDS` e `catalog.ERROR_TTL_SECONDS` são lidos a cada chamada e podem ser reduzidos.

## Vercel

O projeto deve ter `api/` como Root Directory. A Vercel detecta o FastAPI em `requirements.txt` e carrega `app` de `main.py`, sem `vercel.json`. Nenhum deploy foi feito.

Para servir um cliente web, configure `BDO_ALLOWED_ORIGINS` no projeto da Vercel.
