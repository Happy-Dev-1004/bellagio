# Setup de Backup PostgreSQL → S3

## Pré-requisitos no VPS

### 1. Instalar AWS CLI
```bash
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o /tmp/awscliv2.zip
unzip /tmp/awscliv2.zip -d /tmp
sudo /tmp/aws/install
aws --version
```

### 2. Verificar nome do container Postgres em produção
```bash
docker ps --filter "name=postgres" --format "{{.Names}}"
```
Se o nome for diferente de `bellagio-postgres-1`, defina no `.env.prod`:
```
POSTGRES_CONTAINER=nome-correto-aqui
```

### 3. Tornar o script executável
```bash
chmod +x ~/bellagio/scripts/backup_postgres.sh
```

### 4. Testar manualmente
```bash
~/bellagio/scripts/backup_postgres.sh
```
Deve aparecer no S3 em: `s3://<bucket>/backups/postgres/`

## Configurar o Cron

```bash
crontab -e
```

Adicionar a linha (executa todo dia às 3h da manhã):
```
0 3 * * * /home/deploy/bellagio/scripts/backup_postgres.sh >> /var/log/bellagio_backup.log 2>&1
```

> Ajuste `/home/deploy/bellagio` para o caminho real do projeto no VPS.

## Verificar logs

```bash
tail -f /var/log/bellagio_backup.log
```

## Restaurar um backup

```bash
# Baixar o arquivo desejado
aws s3 cp s3://<bucket>/backups/postgres/bellagio_corretora_20260422_030000.sql.gz /tmp/restore.sql.gz

# Restaurar no container
gunzip -c /tmp/restore.sql.gz | docker exec -i bellagio-postgres-1 psql -U bellagio -d corretora
```
