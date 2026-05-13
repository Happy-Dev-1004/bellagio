#!/usr/bin/env bash
# Backup diário do PostgreSQL (container Docker) → S3
# Retenção: 30 dias. Envia e-mail de sucesso e alerta de falha.
#
# Cron (3h todo dia):
#   0 3 * * * /opt/bellagio/scripts/backup_postgres.sh >> /var/log/bellagio_backup.log 2>&1

set -euo pipefail

# ── Configuração ──────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_DIR/.env.prod"

if [[ -f "$ENV_FILE" ]]; then
    set -a
    source <(grep -v '^#' "$ENV_FILE" | grep -v '^$')
    set +a
fi

POSTGRES_DB="${POSTGRES_DB:-corretora}"
POSTGRES_USER="${POSTGRES_USER:-bellagio}"
POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-bellagio-postgres-1}"

S3_BUCKET="${AWS_STORAGE_BUCKET_NAME:?Defina AWS_STORAGE_BUCKET_NAME no .env.prod}"
S3_PREFIX="backups/postgres"
RETENTION_DAYS=30

NOTIFY_EMAIL="${BACKUP_NOTIFY_EMAIL:-}"
SMTP_HOST="${BACKUP_SMTP_HOST:-smtp.gmail.com}"
SMTP_PORT="${BACKUP_SMTP_PORT:-587}"
SMTP_USER="${BACKUP_SMTP_USER:-}"
SMTP_PASS="${BACKUP_SMTP_PASS:-}"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILENAME="bellagio_${POSTGRES_DB}_${TIMESTAMP}.sql.gz"
TMP_FILE="/tmp/${BACKUP_FILENAME}"

# ── Funções ───────────────────────────────────────────────────────────────────
log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }

cleanup() { rm -f "$TMP_FILE"; }
trap cleanup EXIT

send_email() {
    local subject="$1"
    local body="$2"

    [[ -z "$NOTIFY_EMAIL" || -z "$SMTP_USER" || -z "$SMTP_PASS" ]] && return 0

    python3 - <<EOF
import smtplib, ssl
from email.mime.text import MIMEText

msg = MIMEText("""$body""")
msg['Subject'] = '$subject'
msg['From'] = '$SMTP_USER'
msg['To'] = '$NOTIFY_EMAIL'

ctx = ssl.create_default_context()
with smtplib.SMTP('$SMTP_HOST', $SMTP_PORT) as s:
    s.starttls(context=ctx)
    s.login('$SMTP_USER', '$SMTP_PASS')
    s.sendmail('$SMTP_USER', '$NOTIFY_EMAIL', msg.as_string())
print('E-mail enviado.')
EOF
}

on_failure() {
    log "ERRO: backup falhou."
    send_email \
        "[ALERTA] Backup Bellagio FALHOU - $(date '+%d/%m/%Y')" \
        "O backup diário do banco de dados Bellagio FALHOU em $(date '+%d/%m/%Y %H:%M').

Servidor: $(hostname)
Arquivo: $BACKUP_FILENAME

Verifique o log em /var/log/bellagio_backup.log"
}
trap on_failure ERR

# ── Backup ────────────────────────────────────────────────────────────────────
log "Iniciando backup: $BACKUP_FILENAME"

docker exec "$POSTGRES_CONTAINER" \
    pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" \
    | gzip > "$TMP_FILE"

BACKUP_SIZE=$(du -sh "$TMP_FILE" | cut -f1)
log "Dump gerado: $TMP_FILE ($BACKUP_SIZE)"

# ── Upload para S3 ────────────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" \
AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" \
AWS_DEFAULT_REGION="${AWS_S3_REGION_NAME:-us-east-1}" \
aws s3 cp "$TMP_FILE" "s3://${S3_BUCKET}/${S3_PREFIX}/${BACKUP_FILENAME}" \
    --storage-class STANDARD_IA

log "Upload concluído: s3://${S3_BUCKET}/${S3_PREFIX}/${BACKUP_FILENAME}"

# ── Retenção: remove backups com mais de 30 dias ─────────────────────────────
log "Aplicando retenção de ${RETENTION_DAYS} dias..."

CUTOFF_DATE=$(date -d "-${RETENTION_DAYS} days" +"%Y-%m-%dT%H:%M:%S" 2>/dev/null \
    || date -v "-${RETENTION_DAYS}d" +"%Y-%m-%dT%H:%M:%S")

AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" \
AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" \
AWS_DEFAULT_REGION="${AWS_S3_REGION_NAME:-us-east-1}" \
aws s3 ls "s3://${S3_BUCKET}/${S3_PREFIX}/" \
    | while read -r DATE TIME SIZE FILENAME; do
        FILE_DATE="${DATE}T${TIME}"
        if [[ "$FILE_DATE" < "$CUTOFF_DATE" ]]; then
            log "Removendo backup antigo: $FILENAME"
            AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" \
            AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" \
            AWS_DEFAULT_REGION="${AWS_S3_REGION_NAME:-us-east-1}" \
            aws s3 rm "s3://${S3_BUCKET}/${S3_PREFIX}/${FILENAME}"
        fi
    done

# ── Notificação de sucesso ────────────────────────────────────────────────────
log "Backup finalizado com sucesso."
send_email \
    "[OK] Backup Bellagio realizado - $(date '+%d/%m/%Y')" \
    "Backup diário do banco de dados Bellagio concluído com sucesso.

Data: $(date '+%d/%m/%Y %H:%M')
Arquivo: $BACKUP_FILENAME
Tamanho: $BACKUP_SIZE
Destino: s3://${S3_BUCKET}/${S3_PREFIX}/${BACKUP_FILENAME}
Retenção: ${RETENTION_DAYS} dias"
