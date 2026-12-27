-- As imagens passam a morar no banco: a API não depende mais da pasta da extração.
-- Uma linha por conteúdo, porque itens diferentes usam a mesma imagem.
CREATE TABLE game_images (
  -- Começo do SHA-256 do conteúdo.
  hash text PRIMARY KEY,
  -- WebP.
  content bytea NOT NULL
);
-- O que já vem comprimido não ganha nada com a compressão do banco.
ALTER TABLE game_images ALTER COLUMN content SET STORAGE EXTERNAL;

-- game_images.hash. Nula quando o item não tem imagem. A importação seguinte a preenche.
ALTER TABLE game_items DROP COLUMN icon;
ALTER TABLE game_items ADD COLUMN image text;

-- Nomes de todos os itens da busca, em um registro só: JSON em colunas, com gzip. A API o lê ao
-- iniciar, no lugar de 66 mil linhas. Nulo até a importação seguinte.
ALTER TABLE game_import ADD COLUMN names bytea;
ALTER TABLE game_import ALTER COLUMN names SET STORAGE EXTERNAL;

-- O que o último envio trocou, para db/send_game.py --restore. Vazia no banco local.
CREATE TABLE game_previous (
  table_name text NOT NULL,
  key text NOT NULL,
  -- A linha como era. Nula se ela não existia.
  content json,
  PRIMARY KEY (table_name, key)
);

-- O cache passa a guardar gzip. O que havia é descartável: a Arsha tem tudo.
DELETE FROM source_cache;
ALTER TABLE source_cache DROP COLUMN content;
ALTER TABLE source_cache ADD COLUMN content bytea NOT NULL;
ALTER TABLE source_cache ALTER COLUMN content SET STORAGE EXTERNAL;

GRANT SELECT ON game_images TO bdo_api;
