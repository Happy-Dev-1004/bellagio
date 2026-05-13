#!/usr/bin/env python3
"""
DEPRECIADO — Este command foi substituído por Celery Beat.
Mantido apenas para referência. NÃO executar em produção.
Use: celery -A corretora beat

Scheduler otimizado para Render.com (LEGADO)
"""

import os
import time
import signal
import logging
import threading
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.conf import settings

from produto.scheduler_service import SchedulerService
from produto.models import CrawlerExecucao

logger = logging.getLogger(__name__)


class RenderSchedulerDaemon:
    """Scheduler otimizado para Render."""
    
    def __init__(self, check_interval=60):
        self.check_interval = check_interval
        self.running = False
        self.scheduler_service = SchedulerService()
        
        # Configurar logs para Render
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Configurar handlers de sinal (somente na thread principal)
        try:
            if threading.current_thread() is threading.main_thread():
                signal.signal(signal.SIGTERM, self._signal_handler)
                signal.signal(signal.SIGINT, self._signal_handler)
            else:
                logger.info("Signals não configurados (não na thread principal)")
        except Exception as e:
            logger.info(f"Sinal não configurado: {e}")
    
    def _signal_handler(self, signum, frame):
        """Handler otimizado para sinais."""
        logger.info(f"🛑 Recebido sinal {signum}, parando...")
        self.stop()
    
    def start(self):
        """Inicia o daemon."""
        self.running = True
        logger.info(f"🚀 Render Scheduler iniciado (interval: {self.check_interval}s)")
        
        # Recuperar agendamentos perdidos (mais rápido para Render)
        try:
            recovered = self.scheduler_service.recover_missed_schedules(hours=6)  # Apenas 6h
            if recovered > 0:
                logger.info(f"🔄 Recuperados {recovered} agendamentos")
        except Exception as e:
            logger.error(f"❌ Erro na recuperação: {e}")
        
        # Loop principal otimizado
        last_health_check = time.time()
        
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
                
                # Sleep inteligente (descontar tempo de execução)
                execution_time = time.time() - start_time
                sleep_time = max(0, self.check_interval - execution_time)
                
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    
            except Exception as e:
                logger.exception(f"💥 Erro no loop principal: {e}")
                time.sleep(min(self.check_interval, 60))  # Não esperar mais que 1 minuto
    
    def stop(self):
        """Para o daemon."""
        logger.info("🏁 Parando Render Scheduler...")
        self.running = False
    
    def _health_check(self):
        """Verifica saúde do sistema com diagnósticos avançados."""
        try:
            stats = self.scheduler_service.get_schedule_statistics()
            
            # Log estatísticas básicas
            logger.info(f"📊 Stats: {stats['active']} ativos, {stats['pending']} pendentes, {stats['overdue']} atrasados")
            
            # Log estatísticas do circuit breaker
            cb_open = stats.get('circuit_breaker_open', 0)
            cb_half_open = stats.get('circuit_breaker_half_open', 0)
            cb_com_falhas = stats.get('circuit_breaker_com_falhas', 0)
            
            if cb_open > 0 or cb_half_open > 0:
                logger.warning(f"⚠️ Circuit Breakers: {cb_open} pausados, {cb_half_open} em teste, {cb_com_falhas} com falhas")
            
            # Verificar problemas críticos
            critical_issues = []
            
            if stats['overdue'] > 0:
                critical_issues.append(f"{stats['overdue']} agendamentos em atraso")
                logger.warning(f"⚠️ {stats['overdue']} agendamentos em atraso")
            
            if stats['no_next_execution'] > 0:
                critical_issues.append(f"{stats['no_next_execution']} sem próxima execução")
                logger.warning(f"⚠️ {stats['no_next_execution']} agendamentos sem próxima execução")
                
                # Tentar corrigir automaticamente
                try:
                    fixed = self.scheduler_service.fix_broken_schedules()
                    if fixed > 0:
                        logger.info(f"🔧 Corrigidos {fixed} agendamentos automaticamente")
                except Exception as fix_error:
                    logger.error(f"❌ Erro ao corrigir agendamentos: {fix_error}")
            
            # Verificar se há execuções recentes
            from datetime import timedelta
            recent_executions = CrawlerExecucao.objects.filter(
                data_inicio__gte=timezone.now() - timedelta(hours=1)
            ).count()
            
            if recent_executions == 0 and stats['active'] > 0:
                logger.warning("⚠️ Nenhuma execução na última hora, mas existem agendamentos ativos")
            
            # Log resumo da saúde
            if not critical_issues:
                logger.info("✅ Sistema saudável")
            else:
                logger.warning(f"⚠️ Problemas detectados: {', '.join(critical_issues)}")
            
        except Exception as e:
            logger.error(f"❌ Erro no health check: {e}")
            
        # Informar uso de memória (básico)
        import psutil
        try:
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            logger.info(f"💾 Uso de memória: {memory_mb:.1f} MB")
        except Exception:
            pass  # psutil pode não estar disponível


class Command(BaseCommand):
    help = 'Scheduler daemon otimizado para Render.com'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--interval',
            type=int,
            default=60,
            help='Intervalo em segundos (padrão: 60 para Render)',
        )
    
    def handle(self, *args, **options):
        # Verificar se está no Render
        if os.getenv('RENDER'):
            self.stdout.write("🌐 Detectado ambiente Render")
        
        daemon = RenderSchedulerDaemon(check_interval=options['interval'])
        
        try:
            daemon.start()
        except KeyboardInterrupt:
            self.stdout.write("\n⏹️  Parado pelo usuário")
        except Exception as e:
            self.stdout.write(f"💥 Erro fatal: {e}")
            raise
        finally:
            self.stdout.write("🏁 Render Scheduler finalizado")