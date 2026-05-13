# Circuit Breaker - Fase 3 ✅

## Visão Geral
Sistema de Circuit Breaker implementado para pausar automaticamente crawlers com falhas consecutivas, evitando loops de erro que consomem recursos desnecessários.

## Arquitetura

### Estados do Circuit Breaker
```
CLOSED (Normal)
    ↓ (3 falhas consecutivas)
OPEN (Pausado - 2 minutos)
    ↓ (timeout expirado)
HALF_OPEN (Teste de recuperação)
    ↓ (sucesso)          ↓ (falha)
CLOSED (Recuperado)    OPEN (Pausado novamente)
```

## Componentes Implementados

### 1. `produto/circuit_breaker.py`
**Classe `CircuitBreaker`**:
- Gerencia o estado de circuit breaker para cada agendamento
- Controla transições entre estados (CLOSED → OPEN → HALF_OPEN → CLOSED)
- Registra sucessos e falhas de execução
- Verifica se um agendamento pode ser executado

**Classe `CircuitBreakerManager`**:
- Gerenciador centralizado de circuit breakers
- Métodos de estatísticas e reset global
- Factory para obter circuit breakers por agendamento

### 2. Campos no Modelo `CrawlerAgendamento`
```python
# Novos campos adicionados
circuit_breaker_estado = CharField(max_length=15, default='CLOSED')
circuit_breaker_falhas_consecutivas = IntegerField(default=0)
circuit_breaker_aberto_em = DateTimeField(null=True, blank=True)
circuit_breaker_ultimo_erro = DateTimeField(null=True, blank=True)
```

### 3. Integração no `SchedulerService`
- Verificação de circuit breaker antes de executar agendamentos
- Registro automático de sucessos/falhas
- Estatísticas de circuit breakers no health check

## Configurações

### Parâmetros Padrão
```python
FALHAS_CONSECUTIVAS_LIMITE = 3  # Número de falhas para abrir circuit breaker
TIMEOUT_MINUTOS = 2             # Tempo de pausa antes de tentar novamente
MAX_TENTATIVAS_HALF_OPEN = 1    # Tentativas no estado HALF_OPEN
```

## Funcionamento

### 1. Execução Normal (CLOSED)
```python
# Crawler executa normalmente
schedule.execute() → SUCESSO
circuit_breaker.registrar_sucesso()
# Estado: CLOSED, Falhas: 0
```

### 2. Falhas Consecutivas
```python
# Primeira falha
schedule.execute() → ERRO
circuit_breaker.registrar_falha()
# Estado: CLOSED, Falhas: 1

# Segunda falha
schedule.execute() → ERRO
circuit_breaker.registrar_falha()
# Estado: CLOSED, Falhas: 2

# Terceira falha - Circuit breaker abre!
schedule.execute() → ERRO
circuit_breaker.registrar_falha()
# Estado: OPEN, Falhas: 3, Pausado por 2 minutos
```

### 3. Período de Pausa (OPEN)
```python
# Durante 2 minutos, execuções são bloqueadas
circuit_breaker.pode_executar() → False
# Log: "🚫 Circuit breaker bloqueou [nome]: estado=OPEN"
```

### 4. Tentativa de Recuperação (HALF_OPEN)
```python
# Após 2 minutos, permite uma tentativa de teste
circuit_breaker.pode_executar() → True
# Estado: HALF_OPEN

# Se sucesso: volta para CLOSED
schedule.execute() → SUCESSO
# Estado: CLOSED, Falhas: 0

# Se falha: volta para OPEN por mais 2 minutos
schedule.execute() → ERRO
# Estado: OPEN novamente
```

## Logs e Monitoramento

### Logs Gerados
```
✅ Circuit breaker [nome]: executado com sucesso
❌ Circuit breaker [nome]: Falha 1/3
❌ Circuit breaker [nome]: Falha 2/3
❌ Circuit breaker [nome]: Falha 3/3
🔴 Circuit breaker [nome]: CLOSED -> OPEN (3 falhas consecutivas, pausado por 2 min)
🚫 Circuit breaker [nome]: OPEN (aguardar 87s)
⚡ Circuit breaker [nome]: OPEN -> HALF_OPEN (timeout expirado)
🔄 Circuit breaker [nome]: HALF_OPEN (tentativa de recuperação)
✅ Circuit breaker [nome]: HALF_OPEN -> CLOSED (recuperado)
```

### Estatísticas no Health Check
```python
stats = scheduler_service.get_schedule_statistics()
# Retorna:
{
    'circuit_breaker_open': 2,          # Quantos estão pausados
    'circuit_breaker_half_open': 1,     # Quantos em teste
    'circuit_breaker_com_falhas': 3,    # Quantos têm falhas registradas
}
```

## Comandos de Gerenciamento

### Resetar Circuit Breakers
```python
from produto.circuit_breaker import CircuitBreakerManager

# Resetar todos os circuit breakers
count = CircuitBreakerManager.resetar_todos()
print(f"🔄 {count} circuit breakers resetados")

# Resetar um específico
from produto.models import CrawlerAgendamento
agendamento = CrawlerAgendamento.objects.get(nome="...")
circuit_breaker = CircuitBreakerManager.get_circuit_breaker(agendamento)
circuit_breaker.resetar()
```

### Obter Status
```python
circuit_breaker = CircuitBreakerManager.get_circuit_breaker(agendamento)
status = circuit_breaker.get_status()
# Retorna:
{
    'estado': 'OPEN',
    'falhas_consecutivas': 3,
    'limite_falhas': 3,
    'pode_executar': False,
    'aberto_em': datetime(...),
    'tempo_restante_segundos': 87,
    'ultimo_erro': datetime(...)
}
```

### Estatísticas Globais
```python
stats = CircuitBreakerManager.get_estatisticas()
# Retorna:
{
    'total': 10,
    'closed': 7,
    'open': 2,
    'half_open': 1,
    'com_falhas': 3
}
```

## Migração

### Aplicar Migração
```bash
python manage.py migrate produto
```

A migração `0033_add_circuit_breaker` adiciona os 4 campos necessários ao modelo `CrawlerAgendamento`.

## Benefícios

### 1. Economia de Recursos
- ❌ **ANTES**: Crawler com erro executa a cada 30s = 120 tentativas/hora = 120 drivers criados
- ✅ **DEPOIS**: Após 3 falhas, pausa por 2 min = Máximo 30 tentativas/hora (~75% redução)

### 2. Detecção Automática de Problemas
```python
# Identificação imediata de crawlers com problemas
if stats['circuit_breaker_open'] > 0:
    print(f"⚠️ {stats['circuit_breaker_open']} crawlers pausados por falhas")
```

### 3. Recuperação Inteligente
- Tenta recuperar automaticamente após timeout
- Se continuar falhando, pausa novamente
- Não requer intervenção manual

### 4. Visibilidade Completa
- Logs detalhados de transições de estado
- Estatísticas em tempo real
- Histórico de falhas e recuperações

## Testes

### Testar Circuit Breaker
```python
from produto.models import CrawlerAgendamento
from produto.circuit_breaker import CircuitBreakerManager

agendamento = CrawlerAgendamento.objects.first()
cb = CircuitBreakerManager.get_circuit_breaker(agendamento)

# Simular 3 falhas
for i in range(3):
    cb.registrar_falha(f"Erro de teste {i+1}")
    print(f"Falha {i+1}: {cb.get_status()}")

# Verificar se está bloqueado
assert cb.pode_executar() == False
print("✅ Circuit breaker aberto após 3 falhas")

# Resetar
cb.resetar()
assert cb.pode_executar() == True
print("✅ Circuit breaker resetado com sucesso")
```

## Compatibilidade

### Sistemas Existentes
- ✅ Mantém 100% da funcionalidade existente
- ✅ Compatível com scheduler_thread.py
- ✅ Compatível com scheduler_render.py
- ✅ Compatível com health checks existentes
- ✅ Não afeta crawlers que nunca falharam

### Retrocompatibilidade
- Agendamentos existentes iniciam com `circuit_breaker_estado='CLOSED'`
- Não requer reconfiguração de agendamentos
- Funciona imediatamente após migração

## Próximos Passos (Opcionais)

### 1. Configurações Customizáveis
```python
# Permitir configurar limites por agendamento
agendamento.circuit_breaker_limite_falhas = 5  # Personalizado
agendamento.circuit_breaker_timeout_minutos = 5  # Personalizado
```

### 2. Notificações
```python
# Enviar email/webhook quando circuit breaker abrir
if estado == 'OPEN':
    notify_admin(f"Circuit breaker aberto: {agendamento.nome}")
```

### 3. Dashboard Web
- Visualização gráfica de estados
- Botão para resetar circuit breakers
- Histórico de transições

## Observações Importantes

⚠️ **O circuit breaker NÃO pausa o agendamento permanentemente**
- Ele apenas bloqueia execuções temporariamente
- Após o timeout, tenta recuperar automaticamente
- O status do agendamento permanece 'ATIVO'

✅ **Para pausar permanentemente um agendamento**
```python
agendamento.status = 'PAUSADO'
agendamento.save()
```

🔧 **Reset manual vs. Automático**
- Reset automático: Ocorre após timeout (2 min) → estado HALF_OPEN
- Reset manual: `circuit_breaker.resetar()` → estado CLOSED imediatamente

## Resultado Final

**Sistema resiliente e inteligente que:**
- ✅ Detecta falhas automaticamente
- ✅ Pausa crawlers problemáticos
- ✅ Tenta recuperar sozinho
- ✅ Economiza 75% de recursos em crawlers com erro
- ✅ Mantém 100% da funcionalidade original
- ✅ Não requer configuração adicional

**Status: ✅ Implementado e Pronto para Produção**
