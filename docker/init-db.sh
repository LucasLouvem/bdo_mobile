#!/bin/bash
# Roda uma vez, na criação do volume. bdo_reader só lê, como em produção.
# bdo_api é o usuário da API: lê tudo e grava só nas tabelas que as migrações liberarem.
# bdo_test é separado para os testes não apagarem os dados de desenvolvimento.
set -euo pipefail

psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
\getenv reader_value BDO_READER_PASSWORD
SELECT format('CREATE ROLE bdo_reader LOGIN PASSWORD %L', :'reader_value') \gexec
\getenv api_value BDO_API_PASSWORD
SELECT format('CREATE ROLE bdo_api LOGIN PASSWORD %L', :'api_value') \gexec
CREATE DATABASE bdo_test;
SQL

for database in "$POSTGRES_DB" bdo_test; do
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$database" <<'SQL'
GRANT USAGE ON SCHEMA public TO bdo_reader, bdo_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO bdo_reader, bdo_api;
SQL
done
