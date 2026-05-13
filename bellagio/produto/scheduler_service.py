"""
Serviço para gerenciamento de agendamentos de crawlers.
"""

import logging
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.utils import timezone
from django.db import transaction
from django.core.mail import send_mail
from django.conf import settings

from .models import CrawlerAgendamento, CrawlerExecucao
from .crawler_service import CrawlerService
from .circuit_breaker import CircuitBreakerManager

logger = logging.getLogger(__name__)


class SchedulerService:
    """Serviço para gerenciamento de agendamentos."""
    
    def __init__(self):
        self.crawler_service = CrawlerService()
        # Pools separados para otimizar recursos
        self.selenium_workers = 2  # Limite para crawlers Selenium (mais pesados)
        self.requests_workers = 5  # Limite para crawlers baseados em requests (leves)
    
    def get_pending_schedules(self):
        """Retorna agendamentos pendentes de execução."""
        now = timezone.now()
        
        return CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lte=now,
            crawler__ativo=True,
            crawler__status='ATIVO'
        ).select_related('crawler', 'empresa')
    
    def get_overdue_schedules(self, hours=24):
        """Retorna agendamentos em atraso."""
        cutoff = timezone.now() - timedelta(hours=hours)
        
        return CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lt=cutoff,
            crawler__ativo=True,
            crawler__status='ATIVO'
        ).select_related('crawler', 'empresa')
    
    def execute_schedule(self, schedule):
        """Executa um agendamento específico."""
        # Verificar circuit breaker primeiro
        circuit_breaker = CircuitBreakerManager.get_circuit_breaker(schedule)
        
        if not circuit_breaker.pode_executar():
            cb_status = circuit_breaker.get_status()
            logger.warning(
                f"🚫 Circuit breaker bloqueou {schedule.nome}: estado={cb_status['estado']}, "
                f"falhas={cb_status['falhas_consecutivas']}/{cb_status['limite_falhas']}"
            )
            return None
        
        if not schedule.pode_executar_agora():
            logger.warning(f"Agendamento {schedule.nome} não pode ser executado agora")
            return None
        
        logger.info(f"Executando agendamento: {schedule.nome}")
        
        try:
            with transaction.atomic():
                # Executar o crawler
                execucao = self.crawler_service.executar_crawler(schedule.crawler)
                
                # Registrar execução no agendamento
                sucesso = execucao.status == 'SUCESSO'
                schedule.registrar_execucao(sucesso=sucesso)
                
                # Log do resultado e atualizar circuit breaker
                circuit_breaker = CircuitBreakerManager.get_circuit_breaker(schedule)
                
                if sucesso:
                    # Diferenciar sucesso com registro novo vs valor igual
                    if execucao.cotacao_criada:
                        logger.info(f"✅ {schedule.nome}: Sucesso - novo registro salvo (valor: {execucao.valor_processado})")
                    else:
                        logger.info(f"ℹ️ {schedule.nome}: Sucesso - sem mudança de valor (valor: {execucao.valor_processado})")
                    circuit_breaker.registrar_sucesso()
                else:
                    logger.error(f"❌ {schedule.nome}: Falhou - {execucao.erro_detalhado}")
                    circuit_breaker.registrar_falha(execucao.erro_detalhado)
                
                # Verificar se precisa de alerta
                self._check_alerts(schedule, execucao)
                
                return execucao
                
        except Exception as e:
            logger.exception(f"💥 Erro crítico ao executar agendamento {schedule.nome}: {e}")
            
            # Registrar erro no agendamento e circuit breaker
            try:
                schedule.registrar_execucao(sucesso=False)
                circuit_breaker = CircuitBreakerManager.get_circuit_breaker(schedule)
                circuit_breaker.registrar_falha(str(e))
            except Exception as cb_error:
                logger.exception(f"Erro ao registrar falha no agendamento/circuit breaker: {cb_error}")
            
            raise
    
    def _is_selenium_crawler(self, crawler):
        """Verifica se o crawler usa Selenium (HTML scraping)."""
        return crawler.metodo == 'HTML_SCRAPING'
    
    def execute_pending_schedules(self):
        """Executa todos os agendamentos pendentes em paralelo."""
        pending_schedules = list(self.get_pending_schedules())
        
        results = {
            'total': len(pending_schedules),
            'success': 0,
            'error': 0,
            'executions': []
        }
        
        if not pending_schedules:
            logger.info("Nenhum agendamento pendente")
            return results
        
        # Log estatísticas do pool ANTES da execução
        try:
            pool_stats = self.crawler_service.get_pool_stats()
            logger.info(f"🏊 Pool WebDriver ANTES: {pool_stats['in_use']}/{pool_stats['total']} em uso, {pool_stats['total_uses']} usos totais")
        except Exception as e:
            logger.debug(f"Não foi possível obter stats do pool: {e}")
        
        # Separar agendamentos por tipo (Selenium vs Requests)
        selenium_schedules = [s for s in pending_schedules if self._is_selenium_crawler(s.crawler)]
        requests_schedules = [s for s in pending_schedules if not self._is_selenium_crawler(s.crawler)]
        
        logger.info(f"⚡ Executando {results['total']} agendamentos em paralelo: "
                   f"{len(selenium_schedules)} Selenium (2 workers), "
                   f"{len(requests_schedules)} Requests (5 workers)")
        
        # Executar crawlers Selenium com pool limitado (2 workers)
        if selenium_schedules:
            logger.info(f"🔧 Iniciando {len(selenium_schedules)} crawlers Selenium...")
            with ThreadPoolExecutor(max_workers=self.selenium_workers, thread_name_prefix="selenium") as executor:
                future_to_schedule = {
                    executor.submit(self._execute_schedule_safe, schedule): schedule 
                    for schedule in selenium_schedules
                }
                
                for future in as_completed(future_to_schedule):
                    schedule = future_to_schedule[future]
                    try:
                        execucao, success = future.result()
                        if success:
                            results['success'] += 1
                        else:
                            results['error'] += 1
                        results['executions'].append(execucao)
                    except Exception as e:
                        logger.exception(f"Erro ao executar agendamento Selenium {schedule.nome}")
                        results['error'] += 1
        
        # Executar crawlers Requests com pool maior (5 workers)
        if requests_schedules:
            logger.info(f"🌐 Iniciando {len(requests_schedules)} crawlers Requests...")
            with ThreadPoolExecutor(max_workers=self.requests_workers, thread_name_prefix="requests") as executor:
                future_to_schedule = {
                    executor.submit(self._execute_schedule_safe, schedule): schedule 
                    for schedule in requests_schedules
                }
                
                for future in as_completed(future_to_schedule):
                    schedule = future_to_schedule[future]
                    try:
                        execucao, success = future.result()
                        if success:
                            results['success'] += 1
                        else:
                            results['error'] += 1
                        results['executions'].append(execucao)
                    except Exception as e:
                        logger.exception(f"Erro ao executar agendamento Requests {schedule.nome}")
                        results['error'] += 1
        
        # Log estatísticas do pool DEPOIS da execução
        try:
            pool_stats = self.crawler_service.get_pool_stats()
            logger.info(f"🏊 Pool WebDriver DEPOIS: {pool_stats['in_use']}/{pool_stats['total']} em uso, "
                       f"{pool_stats['available']} disponíveis, {pool_stats['total_uses']} usos totais")
        except Exception as e:
            logger.debug(f"Não foi possível obter stats do pool: {e}")
        
        logger.info(f"✅ Execução paralela concluída: {results['success']} sucessos, {results['error']} erros")
        return results
    
    def _execute_schedule_safe(self, schedule):
        """Wrapper seguro para executar agendamento em thread separada."""
        try:
            execucao = self.execute_schedule(schedule)
            success = execucao and execucao.status == 'SUCESSO'
            return execucao, success
        except Exception as e:
            logger.exception(f"Erro crítico ao executar agendamento {schedule.nome}")
            return None, False
    
    def recover_missed_schedules(self, hours=24):
        """Recupera agendamentos que perderam execuções."""
        missed_schedules = self.get_overdue_schedules(hours)
        
        logger.info(f"Recuperando {missed_schedules.count()} agendamentos perdidos")
        
        recovered = 0
        for schedule in missed_schedules:
            try:
                # Verificar se não foi executado muito recentemente
                if schedule.ultima_execucao:
                    time_since_last = timezone.now() - schedule.ultima_execucao
                    if time_since_last < timedelta(minutes=5):
                        continue  # Executado recentemente, pular
                
                logger.info(f"Recuperando agendamento: {schedule.nome}")
                self.execute_schedule(schedule)
                recovered += 1
                
            except Exception as e:
                logger.exception(f"Erro ao recuperar agendamento {schedule.nome}")
        
        logger.info(f"Recuperados {recovered} agendamentos")
        return recovered
    
    def fix_broken_schedules(self):
        """Corrige agendamentos com problemas."""
        # Agendamentos ativos sem próxima execução
        broken_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__isnull=True
        ).exclude(periodicidade='MANUAL')
        
        fixed = 0
        for schedule in broken_schedules:
            try:
                logger.info(f"Corrigindo agendamento: {schedule.nome}")
                schedule.atualizar_proxima_execucao()
                fixed += 1
            except Exception as e:
                logger.exception(f"Erro ao corrigir agendamento {schedule.nome}")
        
        logger.info(f"Corrigidos {fixed} agendamentos")
        return fixed
    
    def get_schedule_statistics(self):
        """Retorna estatísticas dos agendamentos."""
        now = timezone.now()
        
        stats = {
            'total': CrawlerAgendamento.objects.count(),
            'active': CrawlerAgendamento.objects.filter(status='ATIVO').count(),
            'paused': CrawlerAgendamento.objects.filter(status='PAUSADO').count(),
            'cancelled': CrawlerAgendamento.objects.filter(status='CANCELADO').count(),
            'pending': self.get_pending_schedules().count(),
            'overdue': self.get_overdue_schedules(1).count(),  # 1 hora de atraso
            'no_next_execution': CrawlerAgendamento.objects.filter(
                status='ATIVO',
                proxima_execucao__isnull=True
            ).exclude(periodicidade='MANUAL').count(),
        }
        
        # Adicionar estatísticas do circuit breaker
        cb_stats = CircuitBreakerManager.get_estatisticas()
        stats.update({
            'circuit_breaker_open': cb_stats.get('open', 0),
            'circuit_breaker_half_open': cb_stats.get('half_open', 0),
            'circuit_breaker_com_falhas': cb_stats.get('com_falhas', 0),
        })
        
        # Estatísticas de execução (últimas 24h)
        recent_executions = CrawlerExecucao.objects.filter(
            data_inicio__gte=now - timedelta(days=1),
            crawler__agendamentos__isnull=False
        )
        
        stats['recent_executions'] = recent_executions.count()
        stats['recent_successes'] = recent_executions.filter(status='SUCESSO').count()
        stats['recent_errors'] = recent_executions.filter(status='ERRO').count()
        
        return stats
    
    def _check_alerts(self, schedule, execution):
        """Verifica se precisa enviar alertas."""
        # Verificar taxa de erro alta
        if schedule.total_execucoes >= 5:
            error_rate = (schedule.total_erros / schedule.total_execucoes) * 100
            if error_rate > 80:
                self._send_alert(
                    f"Taxa de erro alta: {schedule.nome}",
                    f"O agendamento {schedule.nome} tem taxa de erro de {error_rate:.1f}% "
                    f"({schedule.total_erros}/{schedule.total_execucoes})"
                )
        
        # Verificar se há muitos erros consecutivos
        if execution.status == 'ERRO':
            recent_executions = CrawlerExecucao.objects.filter(
                crawler=schedule.crawler,
                data_inicio__gte=timezone.now() - timedelta(hours=2)
            ).order_by('-data_inicio')[:5]
            
            if all(exec.status == 'ERRO' for exec in recent_executions):
                self._send_alert(
                    f"Falhas consecutivas: {schedule.nome}",
                    f"O agendamento {schedule.nome} teve {len(recent_executions)} falhas consecutivas nas últimas 2 horas"
                )
    
    def _send_alert(self, subject, message):
        """Envia alerta por email."""
        try:
            if hasattr(settings, 'ADMIN_EMAIL') and settings.ADMIN_EMAIL:
                send_mail(
                    subject=f"[Crawler Alert] {subject}",
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[settings.ADMIN_EMAIL],
                    fail_silently=True
                )
                logger.info(f"Alerta enviado: {subject}")
        except Exception as e:
            logger.exception(f"Erro ao enviar alerta: {e}")
    
    def pause_schedule(self, schedule_id, reason=""):
        """Pausa um agendamento."""
        try:
            schedule = CrawlerAgendamento.objects.get(id=schedule_id)
            schedule.status = 'PAUSADO'
            schedule.save()
            
            logger.info(f"Agendamento pausado: {schedule.nome}. Motivo: {reason}")
            return True
        except CrawlerAgendamento.DoesNotExist:
            logger.error(f"Agendamento {schedule_id} não encontrado")
            return False
    
    def resume_schedule(self, schedule_id):
        """Retoma um agendamento pausado."""
        try:
            schedule = CrawlerAgendamento.objects.get(id=schedule_id)
            schedule.status = 'ATIVO'
            schedule.atualizar_proxima_execucao()
            
            logger.info(f"Agendamento retomado: {schedule.nome}")
            return True
        except CrawlerAgendamento.DoesNotExist:
            logger.error(f"Agendamento {schedule_id} não encontrado")
            return False