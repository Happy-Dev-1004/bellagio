"""
Serviço de auto-recuperação para sistema de agendamentos.
Monitora e corrige problemas automaticamente sem intervenção manual.
"""

import logging
from datetime import datetime, timedelta
from django.utils import timezone
from django.db import transaction

from .models import CrawlerAgendamento, CrawlerExecucao
from .circuit_breaker import CircuitBreakerManager, CircuitBreaker

logger = logging.getLogger(__name__)


class AutoRecoveryConfig:
    """Configurações para auto-recuperação."""
    
    # Circuit Breaker - auto-reset após este período
    CIRCUIT_BREAKER_AUTO_RESET_HOURS = 2
    
    # Retry progressivo antes de abrir circuit breaker
    RETRY_BEFORE_OPEN = 3
    RETRY_DELAY_SECONDS = [30, 120, 300]  # 30s, 2min, 5min
    
    # Watchdog - verifica sistema a cada X minutos
    WATCHDOG_CHECK_INTERVAL_MINUTES = 10
    
    # Considera agendamento "perdido" se não executou há X minutos além do esperado
    MISSED_SCHEDULE_THRESHOLD_MINUTES = 30
    
    # Auto-recuperação máxima por ciclo (evitar sobrecarga)
    MAX_AUTO_RECOVERY_PER_CYCLE = 5
    
    # Limpar circuit breakers órfãos (sem falhas recentes)
    CLEAR_ORPHAN_CB_HOURS = 6


class AutoRecoveryService:
    """Serviço de auto-recuperação automática."""
    
    def __init__(self):
        self.config = AutoRecoveryConfig()
        self.last_watchdog_run = None
        self.recovery_stats = {
            'circuit_breakers_reset': 0,
            'schedules_recovered': 0,
            'schedules_fixed': 0,
            'last_run': None
        }
    
    def run_watchdog(self, force=False):
        """
        Executa verificação completa de saúde e recuperação automática.
        
        Args:
            force: Força execução mesmo se já rodou recentemente
            
        Returns:
            dict: Estatísticas das ações realizadas
        """
        now = timezone.now()
        
        # Verificar se já rodou recentemente (evitar overhead)
        if not force and self.last_watchdog_run:
            elapsed = (now - self.last_watchdog_run).total_seconds() / 60
            if elapsed < self.config.WATCHDOG_CHECK_INTERVAL_MINUTES:
                logger.debug(f"🐕 Watchdog: aguardando intervalo ({elapsed:.1f}/{self.config.WATCHDOG_CHECK_INTERVAL_MINUTES} min)")
                return None
        
        logger.info("🐕 Watchdog: iniciando verificação de saúde do sistema")
        self.last_watchdog_run = now
        
        actions = {
            'timestamp': now,
            'circuit_breakers_reset': 0,
            'orphan_cbs_cleared': 0,
            'schedules_recovered': 0,
            'schedules_fixed': 0,
            'warnings': []
        }
        
        try:
            # 1. Auto-reset de circuit breakers antigos
            reset_count = self._auto_reset_old_circuit_breakers()
            actions['circuit_breakers_reset'] = reset_count
            
            # 2. Limpar circuit breakers órfãos (sem falhas recentes)
            cleared = self._clear_orphan_circuit_breakers()
            actions['orphan_cbs_cleared'] = cleared
            
            # 3. Recuperar agendamentos perdidos
            recovered = self._recover_missed_schedules()
            actions['schedules_recovered'] = recovered
            
            # 4. Corrigir agendamentos quebrados
            fixed = self._fix_broken_schedules()
            actions['schedules_fixed'] = fixed
            
            # 5. Verificar alertas críticos
            warnings = self._check_critical_issues()
            actions['warnings'] = warnings
            
            # Log resumo
            if any([reset_count, cleared, recovered, fixed]):
                logger.info(
                    f"🐕 Watchdog: ações automáticas - "
                    f"CB reset: {reset_count}, CB limpos: {cleared}, "
                    f"Recuperados: {recovered}, Corrigidos: {fixed}"
                )
            else:
                logger.debug("🐕 Watchdog: sistema saudável, nenhuma ação necessária")
            
            if warnings:
                logger.warning(f"⚠️ Watchdog: {len(warnings)} avisos críticos detectados")
            
            self.recovery_stats = actions
            return actions
            
        except Exception as e:
            logger.exception(f"💥 Erro no watchdog: {e}")
            return None
    
    def _auto_reset_old_circuit_breakers(self):
        """
        Reseta automaticamente circuit breakers que estão pausados há muito tempo.
        
        Returns:
            int: Quantidade de circuit breakers resetados
        """
        cutoff_time = timezone.now() - timedelta(hours=self.config.CIRCUIT_BREAKER_AUTO_RESET_HOURS)
        
        # Buscar agendamentos com circuit breaker aberto há muito tempo
        old_cbs = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            circuit_breaker_estado='OPEN',
            circuit_breaker_aberto_em__lt=cutoff_time
        )
        
        reset_count = 0
        for agendamento in old_cbs:
            try:
                cb = CircuitBreakerManager.get_circuit_breaker(agendamento)
                cb.resetar()
                reset_count += 1
                logger.info(
                    f"🔄 Auto-reset: {agendamento.nome} "
                    f"(pausado há {(timezone.now() - agendamento.circuit_breaker_aberto_em).total_seconds() / 3600:.1f}h)"
                )
            except Exception as e:
                logger.error(f"Erro ao resetar CB de {agendamento.nome}: {e}")
        
        return reset_count
    
    def _clear_orphan_circuit_breakers(self):
        """
        Limpa circuit breakers que estão em estado problemático mas sem falhas recentes.
        
        Returns:
            int: Quantidade de circuit breakers limpos
        """
        cutoff_time = timezone.now() - timedelta(hours=self.config.CLEAR_ORPHAN_CB_HOURS)
        
        # Buscar agendamentos com CB problemático mas último erro muito antigo
        orphans = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            circuit_breaker_falhas_consecutivas__gt=0,
            circuit_breaker_ultimo_erro__lt=cutoff_time
        ) | CrawlerAgendamento.objects.filter(
            status='ATIVO',
            circuit_breaker_estado__in=['OPEN', 'HALF_OPEN'],
            circuit_breaker_aberto_em__lt=cutoff_time
        )
        
        cleared = 0
        for agendamento in orphans:
            try:
                cb = CircuitBreakerManager.get_circuit_breaker(agendamento)
                cb.resetar()
                cleared += 1
                logger.info(f"🧹 Limpou CB órfão: {agendamento.nome}")
            except Exception as e:
                logger.error(f"Erro ao limpar CB órfão de {agendamento.nome}: {e}")
        
        return cleared
    
    def _recover_missed_schedules(self):
        """
        Recupera agendamentos que perderam execuções.
        Limita quantidade para evitar sobrecarga.
        
        Returns:
            int: Quantidade de agendamentos recuperados
        """
        from .scheduler_service import SchedulerService
        
        threshold = timezone.now() - timedelta(minutes=self.config.MISSED_SCHEDULE_THRESHOLD_MINUTES)
        
        # Buscar agendamentos atrasados
        missed = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lt=threshold,
            crawler__ativo=True,
            crawler__status='ATIVO'
        ).exclude(
            circuit_breaker_estado='OPEN'  # Não recuperar se CB está aberto
        ).order_by('proxima_execucao')[:self.config.MAX_AUTO_RECOVERY_PER_CYCLE]
        
        scheduler = SchedulerService()
        recovered = 0
        
        for agendamento in missed:
            try:
                # Verificar se não foi executado muito recentemente
                if agendamento.ultima_execucao:
                    time_since = timezone.now() - agendamento.ultima_execucao
                    if time_since < timedelta(minutes=5):
                        continue
                
                logger.info(f"♻️ Auto-recuperando: {agendamento.nome}")
                scheduler.execute_schedule(agendamento)
                recovered += 1
                
            except Exception as e:
                logger.error(f"Erro ao recuperar {agendamento.nome}: {e}")
        
        return recovered
    
    def _fix_broken_schedules(self):
        """
        Corrige agendamentos com problemas de configuração.
        
        Returns:
            int: Quantidade de agendamentos corrigidos
        """
        # Agendamentos ativos sem próxima execução
        broken = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__isnull=True
        ).exclude(periodicidade='MANUAL')
        
        fixed = 0
        for agendamento in broken:
            try:
                agendamento.atualizar_proxima_execucao()
                fixed += 1
                logger.info(f"🔧 Corrigiu próxima execução: {agendamento.nome}")
            except Exception as e:
                logger.error(f"Erro ao corrigir {agendamento.nome}: {e}")
        
        return fixed
    
    def _check_critical_issues(self):
        """
        Verifica problemas críticos que requerem atenção.
        
        Returns:
            list: Lista de avisos críticos
        """
        warnings = []
        
        # 1. Muitos circuit breakers abertos
        cb_stats = CircuitBreakerManager.get_estatisticas()
        if cb_stats.get('open', 0) > 5:
            warnings.append({
                'type': 'MANY_CBS_OPEN',
                'severity': 'HIGH',
                'message': f"{cb_stats['open']} circuit breakers pausados - verifique conectividade"
            })
        
        # 2. Taxa de erro muito alta (últimas 24h)
        now = timezone.now()
        recent_executions = CrawlerExecucao.objects.filter(
            data_inicio__gte=now - timedelta(days=1)
        )
        total = recent_executions.count()
        errors = recent_executions.filter(status='ERRO').count()
        
        if total > 10 and errors / total > 0.7:  # Mais de 70% de erro
            warnings.append({
                'type': 'HIGH_ERROR_RATE',
                'severity': 'HIGH',
                'message': f"Taxa de erro crítica: {errors}/{total} ({errors/total*100:.1f}%)"
            })
        
        # 3. Nenhuma execução recente
        last_execution = CrawlerExecucao.objects.order_by('-data_inicio').first()
        if last_execution:
            time_since = (now - last_execution.data_inicio).total_seconds() / 3600
            if time_since > 2:  # Mais de 2 horas sem execução
                warnings.append({
                    'type': 'NO_RECENT_EXECUTIONS',
                    'severity': 'MEDIUM',
                    'message': f"Sem execuções há {time_since:.1f}h - scheduler pode estar parado"
                })
        
        # 4. Muitos agendamentos quebrados
        broken_count = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__isnull=True
        ).exclude(periodicidade='MANUAL').count()
        
        if broken_count > 3:
            warnings.append({
                'type': 'MANY_BROKEN_SCHEDULES',
                'severity': 'MEDIUM',
                'message': f"{broken_count} agendamentos sem próxima execução"
            })
        
        return warnings
    
    def get_health_status(self):
        """
        Retorna status de saúde do sistema.
        
        Returns:
            dict: Status de saúde completo
        """
        cb_stats = CircuitBreakerManager.get_estatisticas()
        
        # Calcular saúde geral
        total_active = CrawlerAgendamento.objects.filter(status='ATIVO').count()
        healthy = total_active - cb_stats.get('open', 0) - cb_stats.get('half_open', 0)
        
        health_percentage = (healthy / total_active * 100) if total_active > 0 else 100
        
        if health_percentage >= 90:
            status = 'HEALTHY'
            color = 'success'
        elif health_percentage >= 70:
            status = 'WARNING'
            color = 'warning'
        else:
            status = 'CRITICAL'
            color = 'danger'
        
        return {
            'status': status,
            'color': color,
            'health_percentage': health_percentage,
            'total_active': total_active,
            'healthy': healthy,
            'circuit_breakers': cb_stats,
            'last_recovery': self.recovery_stats,
            'last_check': self.last_watchdog_run
        }


# Instância global do serviço
_auto_recovery_service = None

def get_auto_recovery_service():
    """Retorna instância global do serviço de auto-recuperação."""
    global _auto_recovery_service
    if _auto_recovery_service is None:
        _auto_recovery_service = AutoRecoveryService()
    return _auto_recovery_service
