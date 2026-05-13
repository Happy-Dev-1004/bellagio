# Sistema de Agendamentos de Crawlers

Sistema robusto para execução automática e contínua de crawlers com recuperação após deploys.

## 🏗️ Arquitetura

### Componentes Principais

1. **Scheduler Daemon** (`scheduler_daemon.py`)
   - Executa continuamente verificando agendamentos
   - Recupera agendamentos perdidos no startup
   - Manejo graceful de sinais de término

2. **Scheduler Service** (`scheduler_service.py`)
   - Lógica de negócio para agendamentos
   - Estatísticas e monitoramento
   - Sistema de alertas

3. **Dashboard Web** (`scheduler_dashboard.html`)
   - Interface visual para monitoramento
   - Ações manuais de recuperação e correção
   - Estatísticas em tempo real

4. **Comandos de Management**
   - `scheduler_daemon`: Daemon principal
   - `scheduler_status`: Status detalhado
   - `executar_agendamentos`: Execução pontual
   - `corrigir_agendamentos`: Correção de problemas

## 🚀 Configuração e Instalação

### 1. Instalar Dependências

```bash
python manage.py install_dependencies
```

### 2. Executar Migrações

```bash
python manage.py migrate
```

### 3. Configurar Agendamentos

Acesse `/produto/scheduler/` para ver o dashboard e configurar agendamentos.

## 🔧 Formas de Execução

### A. Desenvolvimento Local

```bash
# Daemon contínuo
python manage.py scheduler_daemon --interval=30 --verbose

# Execução única (para testes)
python manage.py executar_agendamentos --dry-run

# Verificar status
python manage.py scheduler_status --detailed
```

### B. Produção com Systemd

1. Copiar arquivo de serviço:
```bash
sudo cp produto/systemd/crawler-scheduler.service /etc/systemd/system/
```

2. Editar caminhos no arquivo:
```bash
sudo nano /etc/systemd/system/crawler-scheduler.service
```

3. Habilitar e iniciar:
```bash
sudo systemctl daemon-reload
sudo systemctl enable crawler-scheduler
sudo systemctl start crawler-scheduler
```

4. Verificar status:
```bash
sudo systemctl status crawler-scheduler
sudo journalctl -u crawler-scheduler -f
```

### C. Produção com Docker

```bash
# Iniciar scheduler
docker-compose -f produto/docker/docker-compose.scheduler.yml up -d scheduler

# Verificar logs
docker-compose -f produto/docker/docker-compose.scheduler.yml logs -f scheduler

# Executar comandos pontuais
docker-compose -f produto/docker/docker-compose.scheduler.yml --profile tools run scheduler-tools python manage.py scheduler_status
```

### D. Produção com Cron (fallback)

Adicionar ao crontab como backup:

```bash
# Executar a cada 5 minutos
*/5 * * * * cd /path/to/project && python manage.py executar_agendamentos

# Corrigir problemas uma vez por hora
0 * * * * cd /path/to/project && python manage.py corrigir_agendamentos

# Recuperar perdidos a cada hora
30 * * * * cd /path/to/project && python manage.py scheduler_daemon --recover-only
```

## 📊 Monitoramento

### Dashboard Web

Acesse: `/produto/scheduler/`

Funcionalidades:
- Estatísticas em tempo real
- Lista de problemas detectados
- Próximas execuções agendadas
- Histórico de execuções
- Ações manuais de correção

### Comandos de Status

```bash
# Status resumido
python manage.py scheduler_status

# Status detalhado com histórico
python manage.py scheduler_status --detailed

# Apenas problemas
python manage.py scheduler_status --errors-only
```

### Logs

O sistema gera logs em diferentes níveis:

```python
# settings.py
LOGGING = {
    'loggers': {
        'crawler_scheduler': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    }
}
```

## 🔄 Recuperação Após Deploy

### Automática

O daemon automaticamente:
1. Verifica agendamentos perdidos nas últimas 24h no startup
2. Executa agendamentos em atraso
3. Corrige agendamentos sem próxima execução

### Manual

```bash
# Recuperar agendamentos perdidos
python manage.py scheduler_daemon --recover-only

# Corrigir agendamentos quebrados
python manage.py corrigir_agendamentos

# Via interface web
curl -X POST http://localhost:8000/produto/scheduler/recover/
```

## ⚡ Performance e Otimização

### Configurações Recomendadas

```python
# Intervalo de verificação (segundos)
SCHEDULER_CHECK_INTERVAL = 30  # Padrão: 30s

# Timeout para execução de crawlers
CRAWLER_TIMEOUT = 300  # 5 minutos

# Máximo de execuções simultâneas
MAX_CONCURRENT_CRAWLERS = 3
```

### Monitoramento de Performance

- Use `--verbose` para logs detalhados
- Monitor CPU/memória do processo
- Verifique logs de execução no Django admin

## 🚨 Alertas e Notificações

### Configuração de Email

```python
# settings.py
ADMIN_EMAIL = 'admin@example.com'
DEFAULT_FROM_EMAIL = 'noreply@example.com'
```

### Tipos de Alertas

1. **Taxa de erro alta** (>80% nas últimas 5 execuções)
2. **Falhas consecutivas** (5+ erros seguidos)
3. **Agendamentos em atraso** (>1 hora)

## 🛠️ Troubleshooting

### Problemas Comuns

1. **Agendamentos não executam**
   ```bash
   python manage.py scheduler_status --errors-only
   python manage.py corrigir_agendamentos
   ```

2. **Daemon não inicia**
   - Verificar permissões
   - Verificar conectividade com BD
   - Verificar logs do sistema

3. **Execuções lentas**
   - Verificar timeout dos crawlers
   - Aumentar intervalo de verificação
   - Monitorar recursos do sistema

### Logs de Debug

```bash
# Habilitar logs detalhados
python manage.py scheduler_daemon --verbose

# Verificar logs específicos
tail -f /var/log/crawler-scheduler.log
```

## 📈 Estatísticas e Métricas

### Métricas Coletadas

- Total de agendamentos por status
- Taxa de sucesso/erro
- Tempo médio de execução
- Agendamentos em atraso
- Execuções por período

### Exportação de Dados

```bash
# Exportar estatísticas
python manage.py scheduler_status --detailed > scheduler_report.txt
```

## 🔐 Segurança

### Boas Práticas

1. **Executar com usuário limitado** (www-data)
2. **Usar variáveis de ambiente** para configurações
3. **Logs em local seguro** com rotação
4. **Monitorar recursos** para evitar DoS
5. **Validar entrada** de agendamentos

### Controle de Acesso

- Dashboard requer login
- APIs protegidas por CSRF
- Filtragem por empresa/usuário