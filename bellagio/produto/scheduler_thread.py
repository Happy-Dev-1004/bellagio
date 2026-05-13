#!/usr/bin/env python3
"""
Sistema de thread de scheduler para Django - execução contínua em background.
"""

import threading
import time
import logging
import os
from datetime import datetime
from django.utils import timezone

from .scheduler_service import SchedulerService
from .auto_recovery_service import get_auto_recovery_service

logger = logging.getLogger(__name__)

class SchedulerThread:
    """Thread de scheduler que roda continuamente."""
    
    def __init__(self, interval=60):
        self.interval = interval
        self.running = False
        self.thread = None
        self.scheduler_service = SchedulerService()
        
    def start(self):
        """Inicia a thread do scheduler."""
        if self.thread and self.thread.is_alive():
            logger.info("Scheduler thread já está rodando")
            return True
            
        self.running = True
        self.thread = threading.Thread(
            target=self._run,
            name="SchedulerContinuousThread",
            daemon=True
        )
        self.thread.start()
        logger.info("🚀 Scheduler thread iniciada")
        return True
        
    def stop(self):
        """Para a thread do scheduler."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("🛑 Scheduler thread parada")
        
    def is_alive(self):
        """Verifica se a thread está viva."""
        return self.thread and self.thread.is_alive()
        
    def _run(self):
        """Loop principal da thread."""
        logger.info(f"📋 Loop do scheduler iniciado (interval: {self.interval}s)")
        
        # Recuperação inicial
        try:
            recovered = self.scheduler_service.recover_missed_schedules(hours=6)
            if recovered > 0:
                logger.info(f"🔄 Recuperados {recovered} agendamentos na inicialização")
        except Exception as e:
            logger.error(f"❌ Erro na recuperação inicial: {e}")
        
        last_health_check = time.time()
        last_watchdog_run = time.time()
        
        # Serviço de auto-recuperação
        auto_recovery = get_auto_recovery_service()
        
        while self.running:
            try:
                start_time = time.time()
                
                # Executar agendamentos pendentes
                results = self.scheduler_service.execute_pending_schedules()
                
                if results['total'] > 0:
                    logger.info(f"📋 Executados: {results['success']} ✅, {results['error']} ❌")
                
                # Health check a cada 10 minutos
                if time.time() - last_health_check > 600:
                    self._health_check()
                    last_health_check = time.time()
                
                # Watchdog de auto-recuperação a cada 10 minutos
                if time.time() - last_watchdog_run > 600:
                    try:
                        logger.info("🐕 Executando watchdog de auto-recuperação")
                        auto_recovery.run_watchdog()
                        last_watchdog_run = time.time()
                    except Exception as e:
                        logger.error(f"❌ Erro no watchdog: {e}")
                
                # Sleep inteligente
                execution_time = time.time() - start_time
                sleep_time = max(0, self.interval - execution_time)
                
                # Sleep em chunks pequenos para permitir parada rápida
                while sleep_time > 0 and self.running:
                    chunk = min(sleep_time, 5)  # Sleep máximo de 5s por vez
                    time.sleep(chunk)
                    sleep_time -= chunk
                    
            except Exception as e:
                logger.exception(f"💥 Erro no loop do scheduler: {e}")
                if self.running:
                    time.sleep(min(self.interval, 30))  # Sleep de emergência
        
        logger.info("🏁 Loop do scheduler finalizado")
    
    def _health_check(self):
        """Verifica saúde do sistema."""
        try:
            stats = self.scheduler_service.get_schedule_statistics()
            logger.info(f"📊 Health: {stats['active']} ativos, {stats['pending']} pendentes")
            
            # Log estatísticas do circuit breaker
            cb_open = stats.get('circuit_breaker_open', 0)
            cb_half_open = stats.get('circuit_breaker_half_open', 0)
            cb_com_falhas = stats.get('circuit_breaker_com_falhas', 0)
            
            if cb_open > 0 or cb_half_open > 0:
                logger.warning(f"⚠️ Circuit Breakers: {cb_open} pausados, {cb_half_open} em teste, {cb_com_falhas} com falhas")
            
            # Auto-correção
            if stats['no_next_execution'] > 0:
                fixed = self.scheduler_service.fix_broken_schedules()
                if fixed > 0:
                    logger.info(f"🔧 Auto-corrigidos {fixed} agendamentos")
                    
        except Exception as e:
            logger.error(f"❌ Erro no health check: {e}")


# Instância global do scheduler
_global_scheduler = None

def start_global_scheduler(interval=60):
    """Inicia o scheduler global."""
    global _global_scheduler
    
    if _global_scheduler and _global_scheduler.is_alive():
        return _global_scheduler
    
    _global_scheduler = SchedulerThread(interval=interval)
    success = _global_scheduler.start()
    
    if success:
        return _global_scheduler
    else:
        _global_scheduler = None
        return None

def stop_global_scheduler():
    """Para o scheduler global."""
    global _global_scheduler
    
    if _global_scheduler:
        _global_scheduler.stop()
        _global_scheduler = None

def get_global_scheduler():
    """Retorna o scheduler global."""
    global _global_scheduler
    return _global_scheduler

def is_scheduler_active():
    """Verifica se o scheduler está ativo."""
    scheduler = get_global_scheduler()
    return scheduler and scheduler.is_alive()

def ensure_scheduler_running():
    """Garante que o scheduler esteja rodando."""
    if not is_scheduler_active():
        # Determinar intervalo baseado no ambiente
        interval = 60 if os.getenv('RENDER') else 30
        return start_global_scheduler(interval=interval)
    return get_global_scheduler()