#!/usr/bin/env bash
# WBS-10.2b: same as tests/pg_run.ps1 for Linux/macOS/Git Bash.
#   bash tests/pg_run.sh [all|sqlite|migration|integration]      (KEEP=1 keeps the container)
#   Verified only in Git Bash on Windows 11 (see tests/WBS-10.2b-RESULTS.md); not on Linux or macOS.
# Starts a throwaway PostgreSQL 16 with two marked, separate databases (cm_mig_run for the
# migration tests, cm_it_run for integration + e2e), runs the suites, removes the container.
set -u
export MSYS_NO_PATHCONV=1   # Git Bash on Windows must not rewrite /var/lib/... into a Windows path
SUITE="${1:-all}"
PORT="${PG_PORT:-55432}"
CONTAINER="cm-it-pg"
OUT="${OUT_DIR:-${TMPDIR:-/tmp}/cm-pg-results}"
MARKER="campusmatcher-disposable-test-database"   # must equal MARKER in tests/pg_support.py
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/Scripts/python.exe"; [ -x "$PY" ] || PY="$ROOT/.venv/bin/python"; [ -x "$PY" ] || PY=python

[ "$PORT" = "5432" ] && { echo "Port 5432 is the development database."; exit 2; }
unset DATABASE_URL TEST_DATABASE_URL MIGRATION_TEST_DATABASE_URL
for v in $(compgen -e | grep -E '^(STAGING_|PG(HOST|HOSTADDR|PORT|DATABASE|USER|PASSWORD|SERVICE|SERVICEFILE|PASSFILE|OPTIONS|SSLMODE)$)'); do unset "$v"; done

assert_local_docker() {  # a remote engine would run the throwaway database somewhere else
  case "${DOCKER_HOST:-}" in ""|npipe://*|unix://*) ;; *) echo "DOCKER_HOST is remote (${DOCKER_HOST}). Refusing."; exit 2 ;; esac
  ctx=$(docker context show); endpoint=$(docker context inspect "$ctx" --format '{{.Endpoints.docker.Host}}')
  case "$endpoint" in npipe://*|unix://*) ;; *) echo "Docker context '$ctx' is remote ($endpoint). Refusing."; exit 2 ;; esac
}
mkdir -p "$OUT"; cd "$ROOT" || exit 2
status=0; started=0

cleanup() { [ "$started" = 1 ] && [ -z "${KEEP:-}" ] && docker rm -f "$CONTAINER" >/dev/null && echo "Container removed."; }
trap cleanup EXIT

run() {  # label, then pytest args
  label="$1"; shift
  echo; echo "=== $label ==="
  "$PY" -m pytest "$@" "--junitxml=$OUT/$label.xml" -p no:cacheprovider 2>&1 | tee "$OUT/$label.log"
  rc=${PIPESTATUS[0]}; [ "$rc" -ne 0 ] && status=1
  echo "$label exit $rc"
}

if [ "$SUITE" != sqlite ]; then
  assert_local_docker
  if [ -n "$(docker ps -a --filter "name=^/$CONTAINER\$" --format '{{.Names}}')" ]; then
    echo "A container named $CONTAINER already exists. It is NOT removed automatically: inspect it and run 'docker rm -f $CONTAINER' yourself."
    exit 2
  fi
  docker run -d --name "$CONTAINER" --label campusmatcher.disposable=true \
    -e POSTGRES_USER=cm_it -e POSTGRES_PASSWORD=cm_it -e POSTGRES_DB=postgres \
    -p "127.0.0.1:$PORT:5432" --tmpfs /var/lib/postgresql/data postgres:16-alpine >/dev/null || exit 2
  started=1
  for _ in $(seq 60); do docker exec "$CONTAINER" pg_isready -U cm_it -d postgres >/dev/null 2>&1 && break; sleep 1; done
  for db in cm_mig_run cm_it_run; do
    docker exec "$CONTAINER" psql -U cm_it -d postgres -v ON_ERROR_STOP=1 \
      -c "CREATE DATABASE $db" -c "COMMENT ON DATABASE $db IS '$MARKER'" >/dev/null || exit 2
  done
fi

{
  echo "date:   $(date -Iseconds)"; echo "git:    $(git rev-parse HEAD) ($(git branch --show-current))"
  echo "python: $("$PY" --version)"; echo "docker: $(docker --version)"
} > "$OUT/environment.txt"

case "$SUITE" in all|sqlite) run sqlite-baseline -q -rxs ;; esac
case "$SUITE" in all|migration)
  MIGRATION_TEST_DATABASE_URL="postgresql://cm_it:cm_it@127.0.0.1:$PORT/cm_mig_run" \
    run pg-migration tests/integration/test_postgresql_migration.py tests/integration/test_postgresql_migration_head.py -q -rxs ;; esac
case "$SUITE" in all|integration)
  TEST_DATABASE_URL="postgresql://cm_it:cm_it@127.0.0.1:$PORT/cm_it_run" \
    run pg-integration-e2e tests/integration tests/e2e -q -rxs ;; esac

echo "Results in $OUT"; exit $status
