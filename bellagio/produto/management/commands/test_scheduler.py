#!/usr/bin/env python3
"""
Comando para testar e diagnosticar o scheduler.
"""

import os
import time
import threading
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import datetime, timedelta

from produto.scheduler_service import SchedulerService
from produto.models import CrawlerAgendamento, CrawlerExecucao


class Command(BaseCommand):
    help = 'Testa e diagnostica o status do scheduler'

    def add_arguments(self, parser):
        parser.add_argument(
            '--fix', 
            action='store_true',
            help='Corrige automaticamente problemas encontrados'
        )
        parser.add_argument(
            '--detailed',
            action='store_true', 
            help='Mostra informações detalhadas'
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🔍 Diagnóstico do Scheduler'))
        self.stdout.write('=' * 50)
        
        scheduler_service = SchedulerService()
        
        # 1. Status geral
        self.check_general_status()
        
        # 2. Verificar threads
        self.check_threads()
        
        # 3. Estatísticas de agendamentos
        self.check_schedule_stats(scheduler_service)
        
        # 4. Agendamentos problemáticos
        problems = self.check_schedule_problems(scheduler_service)
        
        # 5. Execuções recentes
        self.check_recent_executions()
        
        # 6. Corrigir problemas se solicitado
        if options['fix'] and problems > 0:
            self.fix_problems(scheduler_service)
            
        self.stdout.write('\n' + '=' * 50)
        self.stdout.write(self.style.SUCCESS('✅ Diagnóstico concluído'))

    def check_general_status(self):
        self.stdout.write('\n📊 Status Geral:')
        
        # Ambiente
        is_render = bool(os.getenv('RENDER'))
        is_debug = os.getenv('DEBUG', 'True').lower() == 'true'
        
        self.stdout.write(f'   Ambiente: {"🌐 Render" if is_render else "💻 Local"}')
        self.stdout.write(f'   Debug: {"✅" if is_debug else "❌"}')
        self.stdout.write(f'   Timezone: {timezone.get_current_timezone()}')
        self.stdout.write(f'   Hora atual: {timezone.now().strftime("%d/%m/%Y %H:%M:%S")}')

    def check_threads(self):
        self.stdout.write('\n🧵 Threads Ativas:')
        
        threads = threading.enumerate()
        total_threads = len(threads)
        scheduler_threads = [t for t in threads if 'Scheduler' in t.name or 'scheduler' in t.name.lower()]
        
        self.stdout.write(f'   Total de threads: {total_threads}')
        self.stdout.write(f'   Threads do scheduler: {len(scheduler_threads)}')
        
        if scheduler_threads:
            for thread in scheduler_threads:
                status = "🟢 Ativa" if thread.is_alive() else "🔴 Inativa"
                self.stdout.write(f'     - {thread.name}: {status}')
        else:
            self.stdout.write(self.style.WARNING('   ⚠️ Nenhuma thread do scheduler encontrada!'))

    def check_schedule_stats(self, scheduler_service):
        self.stdout.write('\n📋 Estatísticas de Agendamentos:')
        
        stats = scheduler_service.get_schedule_statistics()
        
        self.stdout.write(f'   Total: {stats["total"]}')
        self.stdout.write(f'   Ativos: {stats["active"]} ✅')
        self.stdout.write(f'   Pausados: {stats["paused"]} ⏸️')
        self.stdout.write(f'   Cancelados: {stats["cancelled"]} ❌')
        self.stdout.write(f'   Pendentes: {stats["pending"]} ⏳')
        self.stdout.write(f'   Em atraso: {stats["overdue"]} 🔴')
        self.stdout.write(f'   Sem próxima execução: {stats["no_next_execution"]} ⚠️')

    def check_schedule_problems(self, scheduler_service):
        self.stdout.write('\n❌ Problemas Detectados:')
        
        problems = 0
        
        # Agendamentos em atraso
        overdue = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lt=timezone.now() - timedelta(minutes=15)
        )
        
        if overdue.exists():
            problems += overdue.count()
            self.stdout.write(f'   🔴 {overdue.count()} agendamentos em atraso:')
            for schedule in overdue[:3]:  # Mostrar apenas os 3 primeiros
                atraso = timezone.now() - schedule.proxima_execucao
                self.stdout.write(f'      - {schedule.nome}: {atraso} de atraso')
        
        # Agendamentos sem próxima execução
        no_next = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__isnull=True
        ).exclude(periodicidade='MANUAL')
        
        if no_next.exists():
            problems += no_next.count()
            self.stdout.write(f'   ⚠️ {no_next.count()} agendamentos sem próxima execução')
        
        # Crawlers inativos com agendamentos ativos
        inactive_crawler_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            crawler__ativo=False
        )
        
        if inactive_crawler_schedules.exists():
            problems += inactive_crawler_schedules.count()
            self.stdout.write(f'   ⚠️ {inactive_crawler_schedules.count()} agendamentos com crawler inativo')
        
        if problems == 0:
            self.stdout.write('   ✅ Nenhum problema detectado!')
            
        return problems

    def check_recent_executions(self):
        self.stdout.write('\n⏱️ Execuções Recentes (últimas 2 horas):')
        
        recent = CrawlerExecucao.objects.filter(
            data_inicio__gte=timezone.now() - timedelta(hours=2)
        ).order_by('-data_inicio')[:10]
        
        if recent.exists():
            self.stdout.write(f'   Total: {recent.count()}')
            for exec in recent[:5]:  # Mostrar apenas as 5 mais recentes
                status_icon = "✅" if exec.status == 'SUCESSO' else "❌"
                duracao = exec.duracao or 0
                self.stdout.write(f'   {status_icon} {exec.data_inicio.strftime("%H:%M:%S")} - '
                               f'{exec.crawler.nome} ({duracao:.1f}s)')
        else:
            self.stdout.write(self.style.WARNING('   ⚠️ Nenhuma execução nas últimas 2 horas!'))

    def fix_problems(self, scheduler_service):
        self.stdout.write('\n🔧 Corrigindo Problemas:')
        
        # Corrigir agendamentos quebrados
        fixed = scheduler_service.fix_broken_schedules()
        if fixed > 0:
            self.stdout.write(f'   ✅ {fixed} agendamentos corrigidos')
        
        # Recuperar agendamentos perdidos
        recovered = scheduler_service.recover_missed_schedules(hours=6)
        if recovered > 0:
            self.stdout.write(f'   ✅ {recovered} agendamentos recuperados')
        
        # Pausar crawlers inativos
        inactive_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            crawler__ativo=False
        )
        
        paused_count = 0
        for schedule in inactive_schedules:
            schedule.status = 'PAUSADO'
            schedule.save()
            paused_count += 1
            
        if paused_count > 0:
            self.stdout.write(f'   ✅ {paused_count} agendamentos pausados (crawler inativo)')
        
        if fixed == 0 and recovered == 0 and paused_count == 0:
            self.stdout.write('   ✅ Nenhuma correção necessária!')