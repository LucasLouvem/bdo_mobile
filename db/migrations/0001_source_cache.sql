-- Respostas das fontes, já validadas e reduzidas. Serve só ao ambiente local por enquanto.
CREATE TABLE source_cache (
  source text NOT NULL,
  resource text NOT NULL,
  -- json, e não jsonb: a ordem das chaves faz parte do dado.
  content json NOT NULL,
  fetched_at timestamptz NOT NULL,
  -- Nulo nas listas, que não têm retenção: há um registro por idioma.
  last_opened_at timestamptz,
  PRIMARY KEY (source, resource)
);

CREATE INDEX source_cache_last_opened_at ON source_cache (last_opened_at);

GRANT SELECT, INSERT, UPDATE, DELETE ON source_cache TO bdo_api;
