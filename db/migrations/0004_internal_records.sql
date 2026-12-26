-- Registros que o jogo guarda, mas que não são itens: os de conhecimento e os que só têm nome
-- e texto. Ficam fora da busca e das outras versões. A importação seguinte os marca.
ALTER TABLE game_items ADD COLUMN internal boolean NOT NULL DEFAULT false;
