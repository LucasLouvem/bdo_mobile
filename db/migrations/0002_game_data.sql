-- Dados extraídos do cliente do jogo. Só o ambiente local os importa (npm run db:import-game);
-- em qualquer outro lugar as tabelas ficam vazias e a API usa as outras fontes.
-- Os IDs de itens, NPCs e nodes são os do jogo.

-- Uma linha só: a importação em uso.
CREATE TABLE game_import (
  only_row boolean PRIMARY KEY DEFAULT true CHECK (only_row),
  region text NOT NULL,
  patch date NOT NULL,
  imported_at timestamptz NOT NULL DEFAULT now(),
  items integer NOT NULL,
  recipes integer NOT NULL
);

CREATE TABLE game_items (
  id integer PRIMARY KEY,
  -- Nulo em registros que o próprio jogo não nomeia.
  name text,
  description text,
  use_text text,
  grade smallint NOT NULL,
  category text,
  market_category text,
  market_subcategory text,
  marketable boolean NOT NULL,
  weight double precision,
  classes text[] NOT NULL,
  max_durability integer,
  max_enhance integer,
  -- Atributos sem aprimoramento e efeitos, com os nomes de campo da extração.
  base_stats json,
  effects json,
  gathered_from text[] NOT NULL,
  -- game_npcs e game_nodes, na ordem da extração.
  vendor_ids integer[] NOT NULL,
  node_ids integer[] NOT NULL
);

CREATE TABLE game_recipes (
  -- Posição na extração. Muda a cada importação: não serve de referência fora daqui.
  id integer PRIMARY KEY,
  output_id integer NOT NULL,
  type text NOT NULL,
  station text,
  -- Item principal, quando a saída é um subproduto dele.
  byproduct_of integer,
  -- [{"id", "count", "level"?}]. count nulo: o jogo não informa a quantidade.
  inputs json NOT NULL
);

CREATE INDEX game_recipes_output_id ON game_recipes (output_id);

CREATE TABLE game_npcs (
  id integer PRIMARY KEY,
  name text,
  title text,
  places text[] NOT NULL
);

-- Só os que produzem algum item.
CREATE TABLE game_nodes (
  id integer PRIMARY KEY,
  -- O node principal, que dá nome ao lugar.
  place text NOT NULL
);

GRANT SELECT ON game_import, game_items, game_recipes, game_npcs, game_nodes TO bdo_api;
