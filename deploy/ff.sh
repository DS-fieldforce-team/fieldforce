#!/usr/bin/env bash
# ff — the ONLY way to manage FieldForce on the shared server.
# Always targets the "fieldforce" Compose project in this repo, so it can never
# touch containers, networks or volumes of any other project on the host.
#
#   ./deploy/ff.sh up        build and start (or update) FieldForce
#   ./deploy/ff.sh ps        show FieldForce containers
#   ./deploy/ff.sh logs api  follow logs of one service
#   ./deploy/ff.sh restart   restart FieldForce
#   ./deploy/ff.sh stop      stop FieldForce (keeps data)
#   ./deploy/ff.sh health    check the API is ready
#   ./deploy/ff.sh backup    dump the FieldForce database to ./backups/
#   ./deploy/ff.sh demo-data load a month of demo jobs (re-runnable; only touches "DEMO " jobs)
#   ./deploy/ff.sh destroy   remove FieldForce AND its data (asks twice)
set -euo pipefail

PROJECT="fieldforce"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
[[ -f docker-compose.yml && -f docker-compose.prod.yml ]] || { echo "ff: run inside the FieldForce repo"; exit 1; }
[[ -f .env ]] || { echo "ff: missing .env (copy .env.example and fill it in)"; exit 1; }

# The running version is the git tag (or short commit) checked out on the server.
export APP_VERSION="$(git describe --tags --always 2>/dev/null || echo dev)"

dc() { docker compose -p "$PROJECT" -f docker-compose.yml -f docker-compose.prod.yml "$@"; }

case "${1:-help}" in
  up)       dc up -d --build --remove-orphans ;;
  ps)       dc ps ;;
  logs)     shift; dc logs -f --tail=200 "$@" ;;
  restart)  dc restart ;;
  stop)     dc stop ;;
  health)   curl -fsS http://127.0.0.1:8081/api/health/ready && echo " ok" ;;
  backup)   mkdir -p backups
            set -a; source .env; set +a
            dc exec -T db sh -c 'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction "$MYSQL_DATABASE"' \
              > "backups/fieldforce-$(date +%Y%m%d-%H%M).sql"
            echo "ff: backup written to backups/" ;;
  demo-data) set -a; source .env; set +a
            dc exec -T db sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' < deploy/demo-data.sql
            echo "ff: demo data loaded" ;;
  destroy)  echo "This deletes FieldForce containers AND its database/uploads volumes (project: $PROJECT only)."
            read -rp "Type 'fieldforce' to continue: " a; [[ "$a" == "$PROJECT" ]] || exit 1
            read -rp "Really? Type 'delete my data': " b; [[ "$b" == "delete my data" ]] || exit 1
            dc down -v ;;
  *)        sed -n '2,16p' "$0" ;;
esac
