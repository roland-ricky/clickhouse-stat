#!/usr/bin/env bash
set -euo pipefail

# Optional: load environment variables from a local .env file if present.
if [ -f .env ]; then
  # shellcheck disable=SC2046
  export $(grep -v '^#' .env | xargs)
fi

DATABASE=${CLICKHOUSE_DATABASE:-analytics}
TABLE=${CLICKHOUSE_TABLE:-big_analytics_table}
HOST=${CLICKHOUSE_HOST:-127.0.0.1}
PORT=${CLICKHOUSE_PORT:-9000}
USER=${CLICKHOUSE_USER:-default}
PASSWORD_ENV_VAR=${CLICKHOUSE_PASSWORD_ENV_VAR:-CLICKHOUSE_PASSWORD}

python -m clickhouse_stat.cli \
  analyze \
  --host "$HOST" \
  --port "$PORT" \
  --user "$USER" \
  --database "$DATABASE" \
  --table "$TABLE" \
  --password-env-var "$PASSWORD_ENV_VAR" \
  --format table
