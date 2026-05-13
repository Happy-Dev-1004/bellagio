#!/usr/bin/env python3
"""
Management command para executar agendamentos de crawlers.

Usage:
    python manage.py executar_agendamentos

Para executar automaticamente, adicione ao crontab:
    */5 * * * * cd /path/to/project && python manage.py executar_agendamentos
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
import logging

from produto.models import CrawlerAgendamento
from produto.crawler_service import CrawlerService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Executa os agendamentos de crawlers pendentes'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Apenas mostra quais agendamentos seriam executados sem executá-los',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Mostra informações detalhadas da execução',
        )
    
    def handle(self, *args, **options):
        dry_run = options['dry_run']
        verbose = options['verbose']
        
        self.stdout.write(f"[{timezone.now()}] Iniciando verificação de agendamentos...")
        
        # Buscar agendamentos que devem ser executados
        agendamentos_pendentes = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lte=timezone.now()
        ).select_related('crawler', 'empresa')
        
        # Filtrar apenas crawlers ativos
        agendamentos_pendentes = agendamentos_pendentes.filter(
            crawler__ativo=True,
            crawler__status='ATIVO'
        )
        
        total_encontrados = agendamentos_pendentes.count()
        self.stdout.write(f"Encontrados {total_encontrados} agendamentos pendentes")
        
        if total_encontrados == 0:
            self.stdout.write("Nenhum agendamento pendente encontrado.")
            return
            
        executados_com_sucesso = 0
        executados_com_erro = 0
        
        for agendamento in agendamentos_pendentes:
            try:
                if verbose:
                    self.stdout.write(f"\nProcessando: {agendamento.nome}")
                    self.stdout.write(f"  Crawler: {agendamento.crawler.nome}")
                    self.stdout.write(f"  Próxima execução: {agendamento.proxima_execucao}")
                    self.stdout.write(f"  Periodicidade: {agendamento.get_periodicidade_display()}")
                
                if not agendamento.pode_executar_agora():
                    if verbose:
                        self.stdout.write(f"  ⏭️  Pulando (não pode executar agora)")
                    continue
                    
                if dry_run:
                    self.stdout.write(f"  🔄 [DRY-RUN] Seria executado: {agendamento.crawler.nome}")
                    continue
                
                # Executar o crawler
                with transaction.atomic():
                    self.stdout.write(f"  🚀 Executando crawler: {agendamento.crawler.nome}")
                    
                    service = CrawlerService()
                    execucao = service.executar_crawler(agendamento.crawler)
                    
                    # Registrar execução no agendamento
                    sucesso = execucao.status == 'SUCESSO'
                    agendamento.registrar_execucao(sucesso=sucesso)
                    
                    if sucesso:
                        self.stdout.write(f"  ✅ Sucesso - Valor: {execucao.valor_processado}")
                        executados_com_sucesso += 1
                    else:
                        self.stdout.write(f"  ❌ Erro: {execucao.erro_detalhado}")
                        executados_com_erro += 1
                    
                    if verbose:
                        self.stdout.write(f"     Duração: {execucao.duracao_formatada}")
                        self.stdout.write(f"     Próxima execução: {agendamento.proxima_execucao}")
                        
            except Exception as e:
                self.stdout.write(f"  💥 Erro inesperado no agendamento {agendamento.nome}: {e}")
                logger.exception(f"Erro ao executar agendamento {agendamento.nome}")
                executados_com_erro += 1
                
                # Registrar erro no agendamento
                try:
                    agendamento.registrar_execucao(sucesso=False)
                except:
                    pass
        
        # Resumo final
        self.stdout.write(f"\n=== RESUMO DA EXECUÇÃO ===")
        self.stdout.write(f"Total encontrados: {total_encontrados}")
        self.stdout.write(f"Executados com sucesso: {executados_com_sucesso}")
        self.stdout.write(f"Executados com erro: {executados_com_erro}")
        self.stdout.write(f"Modo dry-run: {'Sim' if dry_run else 'Não'}")
        
        if not dry_run:
            self.stdout.write(self.style.SUCCESS(
                f"Execução concluída! {executados_com_sucesso} sucessos, {executados_com_erro} erros"
            ))