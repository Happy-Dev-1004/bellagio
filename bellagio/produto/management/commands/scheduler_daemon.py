#!/usr/bin/env python3
"""
DEPRECIADO — Substituído por Celery Beat + produto/tasks.py.
Mantido apenas para referência. NÃO executar em produção.
Use: celery -A corretora beat

Daemon para execução contínua de agendamentos de crawlers (LEGADO).
Ideal para rodar como serviço em produção.

Inclui expurgo automático de dados antigos (cotações > 30 dias, logs > 7 dias).

Usage:
    python manage.py scheduler_daemon [options]

Para rodar como serviço do sistema, crie um arquivo de serviço systemd:
    /etc/systemd/system/crawler-scheduler.service
"""

import time
import signal
import logging
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from django.conf import settings

from produto.models import CrawlerAgendamento
from produto.crawler_service import CrawlerService
from produto.services import ExpurgoService

logger = logging.getLogger('crawler_scheduler')


class SchedulerDaemon:
    """Daemon principal para execução de agendamentos."""
    
    # Expurgo automático a cada 6 horas (em segundos)
    EXPURGO_INTERVAL = 6 * 60 * 60
    
    def __init__(self, check_interval=30, verbose=False, enable_expurgo=True):
        self.check_interval = check_interval  # segundos entre verificações
        self.verbose = verbose
        self.running = False
        self.service = CrawlerService()
        self.enable_expurgo = enable_expurgo
        self.last_expurgo = None
        
        # Configurar handlers de sinal para shutdown graceful
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handler para sinais de término."""
        logger.info(f"Recebido sinal {signum}, iniciando shutdown...")
        self.stop()
    
    def start(self):
        """Inicia o daemon."""
        self.running = True
        logger.info("🚀 Scheduler daemon iniciado")
        logger.info(f"⏰ Intervalo de verificação: {self.check_interval}s")
        
        # Recuperar agendamentos perdidos no startup
        self._recover_missed_schedules()
        
        # Executar expurgo inicial se habilitado
        if self.enable_expurgo:
            self._run_expurgo()
        
        # Loop principal
        while self.running:
            try:
                self._check_and_execute_schedules()
                
                # Verificar se é hora de executar expurgo
                if self.enable_expurgo:
                    self._check_expurgo()
                
                time.sleep(self.check_interval)
            except Exception as e:
                logger.exception("Erro no loop principal do scheduler")
                time.sleep(min(self.check_interval, 60))  # Esperar no máximo 1 minuto em caso de erro
    
    def stop(self):
        """Para o daemon."""
        logger.info("🛑 Parando scheduler daemon...")
        self.running = False
    
    def _check_expurgo(self):
        """Verifica se é hora de executar o expurgo automático."""
        now = timezone.now()
        
        if self.last_expurgo is None:
            return  # Expurgo inicial já foi executado no start()
        
        time_since_last = (now - self.last_expurgo).total_seconds()
        
        if time_since_last >= self.EXPURGO_INTERVAL:
            self._run_expurgo()
    
    def _run_expurgo(self):
        """Executa o expurgo de dados antigos."""
        logger.info("🧹 Iniciando expurgo automático...")
        
        try:
            resultados = ExpurgoService.executar_expurgo_completo()
            self.last_expurgo = timezone.now()
            
            if resultados['total'] > 0:
                logger.info(
                    f"✅ Expurgo concluído: {resultados['total']} registros removidos "
                    f"(dólar: {resultados['cotacoes_dolar']}, bolsa: {resultados['cotacoes_bolsa']}, "
                    f"execuções: {resultados['execucoes_crawler']})"
                )
            else:
                logger.info("✅ Expurgo concluído: nenhum registro para remover")
                
        except Exception as e:
            logger.exception(f"Erro durante expurgo automático: {e}")
    
    def _recover_missed_schedules(self):
        """Recupera agendamentos que deveriam ter sido executados (ex: após deploy)."""
        logger.info("🔄 Verificando agendamentos perdidos...")
        
        # Buscar agendamentos que perderam execuções nas últimas 24 horas
        cutoff_time = timezone.now() - timedelta(hours=24)
        missed_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lt=timezone.now(),
            proxima_execucao__gt=cutoff_time,
            crawler__ativo=True,
            crawler__status='ATIVO'
        ).select_related('crawler', 'empresa')
        
        missed_count = missed_schedules.count()
        if missed_count > 0:
            logger.warning(f"⚠️  Encontrados {missed_count} agendamentos perdidos")
            
            for schedule in missed_schedules:
                try:
                    # Verificar se não foi executado muito recentemente
                    if schedule.ultima_execucao:
                        time_since_last = timezone.now() - schedule.ultima_execucao
                        if time_since_last < timedelta(minutes=5):
                            continue  # Executado recentemente, pular
                    
                    logger.info(f"📋 Recuperando: {schedule.nome} ({schedule.crawler.nome})")
                    self._execute_schedule(schedule)
                    
                except Exception as e:
                    logger.exception(f"Erro ao recuperar agendamento {schedule.nome}: {e}")
        else:
            logger.info("✅ Nenhum agendamento perdido encontrado")
    
    def _check_and_execute_schedules(self):
        """Verifica e executa agendamentos pendentes."""
        now = timezone.now()
        
        # Buscar agendamentos pendentes
        pending_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lte=now,
            crawler__ativo=True,
            crawler__status='ATIVO'
        ).select_related('crawler', 'empresa')
        
        if not pending_schedules.exists():
            if self.verbose:
                logger.debug(f"[{now}] Nenhum agendamento pendente")
            return
        
        logger.info(f"📋 Encontrados {pending_schedules.count()} agendamentos pendentes")
        
        for schedule in pending_schedules:
            try:
                if schedule.pode_executar_agora():
                    self._execute_schedule(schedule)
                    
            except Exception as e:
                logger.exception(f"Erro ao executar agendamento {schedule.nome}: {e}")
    
    def _execute_schedule(self, schedule):
        """Executa um agendamento específico."""
        logger.info(f"🚀 Executando: {schedule.nome} ({schedule.crawler.nome})")
        
        start_time = time.time()
        
        try:
            with transaction.atomic():
                # Executar o crawler
                execucao = self.service.executar_crawler(schedule.crawler)
                
                # Registrar execução no agendamento
                sucesso = execucao.status == 'SUCESSO'
                schedule.registrar_execucao(sucesso=sucesso)
                
                execution_time = time.time() - start_time
                
                if sucesso:
                    logger.info(f"✅ {schedule.nome} executado com sucesso em {execution_time:.1f}s")
                    if execucao.valor_processado:
                        logger.info(f"   💰 Valor processado: {execucao.valor_processado}")
                else:
                    logger.error(f"❌ {schedule.nome} executado com erro: {execucao.erro_detalhado}")
                
                logger.info(f"   ⏰ Próxima execução: {schedule.proxima_execucao}")
                
        except Exception as e:
            logger.exception(f"💥 Erro crítico ao executar {schedule.nome}: {e}")
            
            # Registrar erro no agendamento
            try:
                schedule.registrar_execucao(sucesso=False)
            except:
                logger.exception("Erro ao registrar falha no agendamento")


class Command(BaseCommand):
    help = 'Daemon para execução contínua de agendamentos de crawlers'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--interval',
            type=int,
            default=30,
            help='Intervalo em segundos entre verificações (padrão: 30)',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Log detalhado das operações',
        )
        parser.add_argument(
            '--recover-only',
            action='store_true',
            help='Apenas recupera agendamentos perdidos e sai',
        )
        parser.add_argument(
            '--no-expurgo',
            action='store_true',
            help='Desabilita o expurgo automático de dados antigos',
        )
        parser.add_argument(
            '--expurgo-only',
            action='store_true',
            help='Apenas executa o expurgo e sai',
        )
    
    def handle(self, *args, **options):
        # Configurar logging
        if options['verbose']:
            logging.getLogger('crawler_scheduler').setLevel(logging.DEBUG)
        
        enable_expurgo = not options['no_expurgo']
        
        daemon = SchedulerDaemon(
            check_interval=options['interval'],
            verbose=options['verbose'],
            enable_expurgo=enable_expurgo
        )
        
        if options['expurgo_only']:
            self.stdout.write("🧹 Executando expurgo de dados antigos...")
            daemon._run_expurgo()
            self.stdout.write("✅ Expurgo concluído")
            return
        
        if options['recover_only']:
            self.stdout.write("🔄 Modo recuperação apenas...")
            daemon._recover_missed_schedules()
            self.stdout.write("✅ Recuperação concluída")
            return
        
        try:
            self.stdout.write(f"🚀 Iniciando scheduler daemon (intervalo: {options['interval']}s)")
            self.stdout.write(f"   Expurgo automático: {'Habilitado (a cada 6h)' if enable_expurgo else 'Desabilitado'}")
            self.stdout.write("   Use Ctrl+C para parar")
            daemon.start()
        except KeyboardInterrupt:
            self.stdout.write("\n⏹️  Parado pelo usuário")
        except Exception as e:
            self.stdout.write(f"💥 Erro fatal: {e}")
            raise
        finally:
            self.stdout.write("🏁 Scheduler daemon finalizado")