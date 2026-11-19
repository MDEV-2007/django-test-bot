#!/bin/sh
# Read-only production facts for a deployment decision. Run on the VPS as root:
#   sh /opt/ilmildizi/deploy/scripts/predeploy_facts.sh > /root/predeploy-facts.txt
# It changes nothing, prints no secrets (only booleans for keys), no student rows.
# Review the output before sharing it.
set -u
cd /opt/ilmildizi || exit 1
BACKUP_DIR="${BACKUP_DIR:-/opt/ilmildizi-backups}"
psql_ro() {
    docker compose exec -T db sh -c 'psql -X -q -A -F" | " -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
        -v ON_ERROR_STOP=1 -c "SET default_transaction_read_only = on;" -c "$0"' "$1"
}

echo "== host"; date -Iseconds; uname -srm; . /etc/os-release 2>/dev/null && echo "$PRETTY_NAME"
echo "cpus: $(nproc)"; free -h | sed -n 1,2p; df -h / /var/lib/docker 2>/dev/null | sort -u
echo "== docker"; docker --version; docker compose version --short; docker compose ps --format '{{.Service}} {{.Status}}'
echo "== app version"; git log -1 --format='%h %cd %s' --date=iso; echo "local changes: $(git status --porcelain | wc -l)"
echo "== postgres"
psql_ro "SELECT version();"
psql_ro "SELECT pg_size_pretty(pg_database_size(current_database())) AS database_size;"
psql_ro "SELECT relname, n_live_tup, pg_size_pretty(pg_total_relation_size(relid)) FROM pg_stat_user_tables WHERE relname IN ('tests_app_attempt','tests_app_attemptanswer','tests_app_question','tests_app_testset','tests_app_answeroption','battles_battleround','battles_battleplayeranswer') ORDER BY 1;"
psql_ro "SELECT count(*) AS sessions, max(now()-xact_start) AS longest_open_transaction, count(*) FILTER (WHERE state LIKE 'idle in transaction%') AS idle_in_tx FROM pg_stat_activity WHERE datname = current_database();"
psql_ro "SELECT name, setting FROM pg_settings WHERE name IN ('lock_timeout','idle_in_transaction_session_timeout','statement_timeout','max_connections');"
echo "== migrations"
docker compose exec -T web python manage.py showmigrations tests_app eduexport battles 2>/dev/null | grep -E '^\w|\[ \]|004[0-9]|000[0-9]_' | tail -25
echo "== export configuration (booleans only)"
docker compose exec -T web python -c "
from django.conf import settings as s
print('EDUEXPORT_KEYS set:', bool(s.EDUEXPORT_KEYS))
print('EDUEXPORT_PSEUDONYM_SECRET set:', bool(s.EDUEXPORT_PSEUDONYM_SECRET))
print('EDUEXPORT_ALLOWED_IPS set:', bool(s.EDUEXPORT_ALLOWED_IPS))
print('EDUEXPORT_IS_SYNTHETIC:', s.EDUEXPORT_IS_SYNTHETIC)
print('ADMIN_MFA_REQUIRED:', getattr(s, 'ADMIN_MFA_REQUIRED', None))
" 2>/dev/null
echo "== backups"
crontab -l 2>/dev/null | grep -E 'backup.sh|eduexport_prune' || echo "no backup/prune cron line"
ls -lt "$BACKUP_DIR" 2>/dev/null | head -6
LATEST=$(ls -t "$BACKUP_DIR"/db-*.dump* 2>/dev/null | grep -v '\.sha256$' | head -1)
if [ -n "$LATEST" ] && [ -f "$LATEST.sha256" ]; then
    (cd "$BACKUP_DIR" && sha256sum -c "$(basename "$LATEST").sha256" 2>&1 | tail -1)
else
    echo "no checksum found for latest dump: ${LATEST:-none}"
fi
tail -n 5 /var/log/ilmildizi-backup.log 2>/dev/null
echo "== done (read-only)"
