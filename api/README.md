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

### `GET /market/{id}`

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
| 422 | `INVALID_ITEM_ID` | ID não inteiro ou fora do intervalo |
| 500 | `INTERNAL_ERROR` | Falha inesperada na API |
| 502 | `UPSTREAM_UNAVAILABLE` | Falha de conexão, ou a Arsha respondeu com status diferente de 200 e 429 |
| 502 | `UPSTREAM_INVALID_RESPONSE` | Resposta da Arsha fora do formato esperado |
| 503 | `UPSTREAM_RATE_LIMITED` | A Arsha respondeu 429 |
| 504 | `UPSTREAM_TIMEOUT` | A Arsha não concluiu a resposta em 8 segundos |

## Comportamento da Arsha

Origem: `GET https://api.arsha.io/v2/sa/item?id={id}&lang=pt`. Observado em 26/12/2026:

- Devolve um objeto para itens sem aprimoramento e uma lista para os demais.
- Responde 200 para IDs inexistentes, com nome `NONAME` e valores zerados. Itens não negociáveis (ex.: ID 1) têm nome, mas também vêm zerados. Por isso a API responde 404 quando `priceMax` é zero em todas as faixas.

A API não repete chamadas que falham e não guarda cache.

## Pontos para testes

- `main.get_http_client` é uma dependência do FastAPI: substitua-a em `app.dependency_overrides` por um `httpx.AsyncClient` com `MockTransport` para simular a Arsha.
- `arsha.TIMEOUT_SECONDS` é lido a cada chamada e pode ser reduzido.

## Vercel

O projeto deve ter `api/` como Root Directory. A Vercel detecta o FastAPI em `requirements.txt` e carrega `app` de `main.py`, sem `vercel.json`. Nenhum deploy foi feito.

Para servir um cliente web, configure `BDO_ALLOWED_ORIGINS` no projeto da Vercel.
