-- As fontes passam a ser só os dados do jogo e a Arsha. O cache da Arsha continua.
DELETE FROM source_cache WHERE source IN ('wiki', 'velia');

-- Caminho da imagem dentro da pasta icons da extração. Nulo quando o item não tem imagem.
ALTER TABLE game_items ADD COLUMN icon text;

CREATE INDEX game_recipes_byproduct_of ON game_recipes (byproduct_of);
