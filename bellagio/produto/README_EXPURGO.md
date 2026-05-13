# Sistema de Expurgo de Dados

Sistema automático para limpeza de dados antigos das tabelas de cotações e logs de execução.

## Visão Geral

O expurgo remove automaticamente:
- **Cotações de Dólar**: registros com mais de 30 dias
- **Cotações de Bolsa**: registros com mais de 30 dias  
- **Logs de Execução de Crawlers**: registros com mais de 7 dias

## Uso Manual

### Comando de Expurgo

```bash
# Ver o que seria deletado (dry-run)
python manage.py expurgo_cotacoes --dry-run

# Executar expurgo com confirmação
python manage.py expurgo_cotacoes

# Executar sem confirmação (para scripts)
python manage.py expurgo_cotacoes --force

# Customizar dias de retenção
python manage.py expurgo_cotacoes --dias 60

# Expurgar apenas dólar ou bolsa
python manage.py expurgo_cotacoes --tipo dolar
python manage.py expurgo_cotacoes --tipo bolsa
```

### Opções do Comando

| Opção | Descrição | Padrão |
|-------|-----------|--------|
| `--dias N` | Quantidade de dias para manter | 30 |
| `--dry-run` | Apenas mostra o que seria deletado | False |
| `--force` | Executa sem pedir confirmação | False |
| `--tipo` | Tipo de cotação: dolar, bolsa ou ambos | ambos |

## Expurgo Automático

O expurgo é executado automaticamente pelo **scheduler daemon**:

```bash
# Iniciar scheduler com expurgo automático (padrão)
python manage.py scheduler_daemon

# Desabilitar expurgo automático
python manage.py scheduler_daemon --no-expurgo

# Executar apenas expurgo e sair
python manage.py scheduler_daemon --expurgo-only
```

### Frequência

- O expurgo automático roda **a cada 6 horas**
- Também é executado na inicialização do daemon

## Configuração via Settings

Você pode customizar os dias de retenção no `settings.py`:

```python
# Dias para manter cotações (dólar e bolsa)
EXPURGO_DIAS_COTACOES = 30

# Dias para manter logs de execução de crawlers
EXPURGO_DIAS_EXECUCOES = 7
```

## Uso Programático

O serviço pode ser usado diretamente em código:

```python
from produto.services import ExpurgoService

# Executar expurgo completo
resultados = ExpurgoService.executar_expurgo_completo()

# Expurgar apenas cotações de dólar
count = ExpurgoService.expurgar_cotacoes_dolar(dias=30)

# Expurgar apenas cotações de bolsa
count = ExpurgoService.expurgar_cotacoes_bolsa(dias=30)

# Ver estatísticas antes do expurgo
stats = ExpurgoService.get_estatisticas()
```

## Agendamento via Cron

Para ambientes sem o scheduler daemon, use cron:

```bash
# Executar diariamente às 3h da manhã
0 3 * * * cd /path/to/project && python manage.py expurgo_cotacoes --force >> /var/log/expurgo.log 2>&1
```

## Segurança

- O comando pede confirmação antes de deletar (use `--force` para scripts)
- Modo `--dry-run` permite verificar antes de executar
- Todas as operações são logadas
- Operações são transacionais (rollback em caso de erro)

## Logs

O expurgo registra suas atividades no logger padrão:

```
🗑️ Expurgo Dólar: 150 registros removidos (> 30 dias)
🗑️ Expurgo Bolsa: 120 registros removidos (> 30 dias)
🗑️ Expurgo Execuções: 500 logs removidos (> 7 dias)
✅ Expurgo concluído: 770 registros removidos em 2.35s
```
