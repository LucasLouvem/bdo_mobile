#!/usr/bin/env bash
# Uso: scripts/dev.sh setup | api | app | all | db-migrate | db-import-game | db-send-game | test-api | test-live
# API_PORT e APP_PORT trocam as portas. LAN_IP troca o endereço usado pelo celular.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

api_port=${API_PORT:-8000}
app_port=${APP_PORT:-8081}
python=$PWD/api/.venv/bin/python

fail() { echo "Erro: $*" >&2; exit 1; }

lan_ip() {
  local ip=${LAN_IP:-}
  [[ -n $ip ]] || ip=$(ip route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p') || true
  echo "${ip:-127.0.0.1}"
}

require_free() {
  if (exec 3<>"/dev/tcp/$(lan_ip)/$1") 2>/dev/null || (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; then
    fail "a porta $1 já está em uso. Encerre o processo ou defina $2."
  fi
}

load_env() {
  [[ -f .env ]] || fail "falta o .env. Copie .env.example e preencha."
  set -a; . ./.env; set +a
  # Os processos só recebem as URLs de conexão.
  unset BDO_DB_PASSWORD BDO_READER_PASSWORD BDO_API_PASSWORD
}

require_venv() { [[ -x $python ]] || fail "ambiente da API ausente. Rode npm run setup."; }

run_api() {
  require_venv
  require_free "$api_port" API_PORT
  load_env
  unset MIGRATION_DATABASE_URL TEST_DATABASE_URL
  export BDO_ALLOWED_ORIGINS=${BDO_ALLOWED_ORIGINS:-http://localhost:$app_port,http://127.0.0.1:$app_port,http://$(lan_ip):$app_port}
  export API_DOCS=on
  cd api
  exec "$python" -m uvicorn main:app --reload --host 0.0.0.0 --port "$api_port"
}

run_app() {
  require_free "$app_port" APP_PORT
  export EXPO_PUBLIC_API_URL=${EXPO_PUBLIC_API_URL:-http://$(lan_ip):$api_port}
  echo "App usando a API em $EXPO_PUBLIC_API_URL"
  cd mobile
  exec ./node_modules/.bin/expo start --go --lan --port "$app_port"
}

run_all() {
  require_free "$api_port" API_PORT
  require_free "$app_port" APP_PORT
  docker compose up -d --wait
  (run_api) & api_pid=$!
  trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
  (run_app)
}

db_migrate() {
  require_venv
  load_env
  exec "$python" -B db/migrate.py
}

# Só no banco local. As pastas vêm do .env ou do ambiente, que tem prioridade.
db_import_game() {
  require_venv
  local recipes=${GAME_RECIPES_DIR:-} data=${GAME_DATA_DIR:-} patch=${GAME_PATCH:-}
  load_env
  export GAME_RECIPES_DIR=${recipes:-${GAME_RECIPES_DIR:-}} GAME_DATA_DIR=${data:-${GAME_DATA_DIR:-}} GAME_PATCH=${patch:-${GAME_PATCH:-}}
  exec "$python" -B db/import_game.py "$@"
}

# O destino vem só do ambiente de quem chama, nunca do .env, que é do dia a dia.
db_send_game() {
  require_venv
  local target=${GAME_SEND_DATABASE_URL:-}
  load_env
  export GAME_SEND_DATABASE_URL=$target
  exec "$python" -B db/send_game.py "$@"
}

# Tudo simulado: a suíte falha se tentar acessar a rede. Do .env, só usa o banco de teste.
test_api() {
  require_venv
  if [[ -f .env ]]; then load_env; fi
  unset DATABASE_URL MIGRATION_DATABASE_URL CACHE_SOURCES
  exec "$python" -B -m unittest discover -s tests
}

# Consulta a Arsha real por uma API própria em porta livre. Só a pedido.
test_live() {
  require_venv
  local port log
  port=$("$python" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
  log=$(mktemp)
  (cd api && exec "$python" -B -m uvicorn main:app --host 127.0.0.1 --port "$port") >"$log" 2>&1 & api_pid=$!
  trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true; rm -f "'"$log"'"' EXIT
  curl -fsS --retry 20 --retry-delay 1 --retry-connrefused "http://127.0.0.1:$port/health" >/dev/null 2>&1 \
    || { cat "$log" >&2; fail "a API de teste não subiu."; }
  BDO_API_URL=http://127.0.0.1:$port PYTHONPATH=tests "$python" -B -m unittest live_contract
}

setup() {
  [[ -x $python ]] || python3 -m venv api/.venv
  "$python" -m pip install -q -r api/requirements-dev.txt
  (cd mobile && npm ci)
  if [[ ! -f .env ]]; then
    cp .env.example .env
    chmod 600 .env
    echo "Preencha o .env antes de rodar npm run up."
  fi
}

case ${1:-} in
  setup) setup ;;
  api) run_api ;;
  app) run_app ;;
  all) run_all ;;
  db-migrate) db_migrate ;;
  db-import-game) db_import_game "${@:2}" ;;
  db-send-game) db_send_game "${@:2}" ;;
  test-api) test_api ;;
  test-live) test_live ;;
  *) fail "use setup, api, app, all, db-migrate, db-import-game, db-send-game, test-api ou test-live." ;;
esac
