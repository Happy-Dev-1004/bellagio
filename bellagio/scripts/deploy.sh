#!/usr/bin/env bash
# Deploy do Bellagio em produção (VPS Hostinger).
#
# Uso (no VPS, como root):
#   cd /opt/bellagio
#   ./scripts/deploy.sh
#
# O que faz, em ordem:
#   1. Backup local do PostgreSQL (rede de proteção antes do deploy)
#   2. git pull --ff-only para atualizar o código
#   3. Rebuild da imagem bellagio:latest com o código novo
#   4. docker compose up -d (recria web + celery com a imagem nova)
#   5. Espera o web ficar healthy
#   6. Restart do nginx para invalidar o DNS cache do upstream
#   7. Smoke test externo (https://app.bellagiocafe.com.br/usuarios/login/)

set -euo pipefail

# ── Configuração ──────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_DIR/docker-compose.prod.yml"
HEALTH_URL="https://app.bellagiocafe.com.br/usuarios/login/"
WEB_CONTAINER="bellagio-web-1"
POSTGRES_CONTAINER="bellagio-postgres-1"
POSTGRES_USER="${POSTGRES_USER:-bellagio}"
POSTGRES_DB="${POSTGRES_DB:-corretora}"
BACKUP_DIR="$PROJECT_DIR/backups"
HEALTH_TIMEOUT=120  # segundos para o web ficar healthy

cd "$PROJECT_DIR"

# ── Funções ───────────────────────────────────────────────────────────────────
log()  { echo -e "[$(date '+%H:%M:%S')] \033[1;36m$*\033[0m"; }
ok()   { echo -e "[$(date '+%H:%M:%S')] \033[1;32m$*\033[0m"; }
warn() { echo -e "[$(date '+%H:%M:%S')] \033[1;33m$*\033[0m"; }
err()  { echo -e "[$(date '+%H:%M:%S')] \033[1;31m$*\033[0m" >&2; }

dc() { docker compose -f "$COMPOSE_FILE" "$@"; }

# ── 1. Backup do banco ────────────────────────────────────────────────────────
log "1/7 — Backup local do PostgreSQL..."
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/predeploy_$(date +%F_%H%M).sql.gz"
docker exec -i "$POSTGRES_CONTAINER" \
    pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" \
    | gzip > "$BACKUP_FILE"
ok "    Backup salvo: $BACKUP_FILE ($(du -h "$BACKUP_FILE" | cut -f1))"

# ── 2. Atualizar código ───────────────────────────────────────────────────────
log "2/7 — git pull..."
git pull --ff-only
COMMIT=$(git log -1 --pretty=format:'%h %s')
ok "    HEAD: $COMMIT"

# ── 3. Rebuild da imagem ──────────────────────────────────────────────────────
log "3/7 — docker build -t bellagio:latest . (pode levar 2-5 min)"
docker build -t bellagio:latest .
ok "    Imagem bellagio:latest reconstruída."

# ── 4. Recriar containers de aplicação ────────────────────────────────────────
log "4/7 — docker compose up -d (recria web/celery com a imagem nova)..."
dc up -d --remove-orphans
ok "    Containers atualizados."

# ── 5. Aguardar web ficar healthy ─────────────────────────────────────────────
log "5/7 — Aguardando web ficar healthy (máx ${HEALTH_TIMEOUT}s)..."
DEADLINE=$(( $(date +%s) + HEALTH_TIMEOUT ))
while :; do
    STATUS=$(docker inspect "$WEB_CONTAINER" --format '{{.State.Health.Status}}' 2>/dev/null || echo "missing")
    case "$STATUS" in
        healthy)
            ok "    web está healthy."
            break
            ;;
        unhealthy)
            err "    web ficou UNHEALTHY. Logs:"
            dc logs --tail=40 web
            exit 1
            ;;
    esac
    if [ "$(date +%s)" -gt "$DEADLINE" ]; then
        err "    Timeout esperando web ficar healthy (status atual: $STATUS). Logs:"
        dc logs --tail=40 web
        exit 1
    fi
    sleep 3
done

# ── 6. Restart do nginx (invalida DNS cache do upstream) ──────────────────────
log "6/7 — Restart do nginx para refrescar DNS do upstream..."
dc restart nginx
sleep 3
ok "    nginx reiniciado."

# ── 7. Smoke test externo ─────────────────────────────────────────────────────
log "7/7 — Smoke test em $HEALTH_URL..."
HTTP=$(curl -sS -o /dev/null -w "%{http_code}" "$HEALTH_URL" || echo "000")
if [ "$HTTP" = "200" ] || [ "$HTTP" = "302" ]; then
    ok "    HTTP $HTTP — deploy OK."
else
    err "    HTTP $HTTP — algo está errado. Conferir:"
    err "      dc logs --tail=80 web"
    err "      dc logs --tail=20 nginx"
    exit 1
fi

echo
ok "✅ Deploy concluído. Commit em produção: $COMMIT"
