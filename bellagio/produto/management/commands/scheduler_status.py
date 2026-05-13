#!/usr/bin/env python3
"""
Comando para verificar status dos agendamentos de crawlers.

Usage:
    python manage.py scheduler_status [options]
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from tabulate import tabulate

from produto.models import CrawlerAgendamento, CrawlerExecucao


class Command(BaseCommand):
    help = 'Verifica o status dos agendamentos de crawlers'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--detailed',
            action='store_true',
            help='Mostra informações detalhadas',
        )
        parser.add_argument(
            '--errors-only',
            action='store_true',
            help='Mostra apenas agendamentos com problemas',
        )
        parser.add_argument(
            '--inactive',
            action='store_true',
            help='Inclui agendamentos inativos',
        )
    
    def handle(self, *args, **options):
        self.stdout.write("📊 STATUS DOS AGENDAMENTOS DE CRAWLERS")
        self.stdout.write("=" * 50)
        
        # Filtros base
        filters = {}
        if not options['inactive']:
            filters['status'] = 'ATIVO'
        
        agendamentos = CrawlerAgendamento.objects.filter(**filters).select_related(
            'crawler', 'empresa'
        ).order_by('status', 'nome')
        
        if not agendamentos.exists():
            self.stdout.write("❌ Nenhum agendamento encontrado")
            return
        
        # Estatísticas gerais
        total = agendamentos.count()
        ativos = agendamentos.filter(status='ATIVO').count()
        pausados = agendamentos.filter(status='PAUSADO').count()
        cancelados = agendamentos.filter(status='CANCELADO').count()
        
        self.stdout.write(f"\n📈 RESUMO GERAL:")
        self.stdout.write(f"   Total: {total}")
        self.stdout.write(f"   Ativos: {ativos}")
        self.stdout.write(f"   Pausados: {pausados}")
        self.stdout.write(f"   Cancelados: {cancelados}")
        
        # Agendamentos com problemas
        now = timezone.now()
        problemas = []
        
        for agendamento in agendamentos.filter(status='ATIVO'):
            issues = []
            
            # Verificar se o crawler está ativo
            if not agendamento.crawler.ativo:
                issues.append("Crawler inativo")
            
            # Verificar se tem próxima execução
            if not agendamento.proxima_execucao:
                issues.append("Sem próxima execução")
            
            # Verificar se está atrasado (mais de 1 hora)
            elif agendamento.proxima_execucao < now - timedelta(hours=1):
                delay = now - agendamento.proxima_execucao
                issues.append(f"Atrasado {delay}")
            
            # Verificar taxa de erro alta (mais de 50% nas últimas 10 execuções)
            if agendamento.total_execucoes >= 10:
                taxa_erro = (agendamento.total_erros / agendamento.total_execucoes) * 100
                if taxa_erro > 50:
                    issues.append(f"Taxa erro: {taxa_erro:.1f}%")
            
            if issues:
                problemas.append({
                    'nome': agendamento.nome,
                    'crawler': agendamento.crawler.nome,
                    'problemas': ', '.join(issues)
                })
        
        if problemas:
            self.stdout.write(f"\n⚠️  AGENDAMENTOS COM PROBLEMAS ({len(problemas)}):")
            for p in problemas:
                self.stdout.write(f"   📋 {p['nome']} ({p['crawler']})")
                self.stdout.write(f"      🚨 {p['problemas']}")
        else:
            self.stdout.write("\n✅ Nenhum problema detectado")
        
        # Filtrar por problemas se solicitado
        if options['errors_only']:
            if not problemas:
                return
            nomes_com_problema = [p['nome'] for p in problemas]
            agendamentos = agendamentos.filter(nome__in=nomes_com_problema)
        
        # Lista detalhada
        self.stdout.write(f"\n📋 LISTA DE AGENDAMENTOS:")
        
        table_data = []
        for agendamento in agendamentos:
            # Status visual
            if agendamento.status == 'ATIVO':
                status_icon = "🟢"
            elif agendamento.status == 'PAUSADO':
                status_icon = "🟡"
            else:
                status_icon = "🔴"
            
            # Próxima execução
            if agendamento.proxima_execucao:
                if agendamento.proxima_execucao < now:
                    proxima = f"⏰ {agendamento.proxima_execucao.strftime('%d/%m %H:%M')} (atrasado)"
                else:
                    proxima = f"⏰ {agendamento.proxima_execucao.strftime('%d/%m %H:%M')}"
            else:
                proxima = "❌ Não definida"
            
            # Taxa de sucesso
            if agendamento.total_execucoes > 0:
                taxa_sucesso = (agendamento.total_sucessos / agendamento.total_execucoes) * 100
                taxa_str = f"{taxa_sucesso:.1f}%"
            else:
                taxa_str = "N/A"
            
            row = [
                f"{status_icon} {agendamento.nome}",
                agendamento.crawler.nome,
                agendamento.get_periodicidade_display(),
                proxima,
                f"{agendamento.total_execucoes}",
                taxa_str
            ]
            
            if options['detailed']:
                # Última execução
                if agendamento.ultima_execucao:
                    ultima = agendamento.ultima_execucao.strftime('%d/%m %H:%M')
                else:
                    ultima = "Nunca"
                
                row.extend([
                    ultima,
                    f"{agendamento.total_sucessos}",
                    f"{agendamento.total_erros}"
                ])
            
            table_data.append(row)
        
        headers = [
            "Agendamento",
            "Crawler", 
            "Periodicidade",
            "Próxima Execução",
            "Total Exec.",
            "Taxa Sucesso"
        ]
        
        if options['detailed']:
            headers.extend([
                "Última Execução",
                "Sucessos",
                "Erros"
            ])
        
        self.stdout.write(tabulate(table_data, headers=headers, tablefmt='grid'))
        
        # Execuções recentes
        if options['detailed']:
            self.stdout.write(f"\n📊 EXECUÇÕES RECENTES (últimas 24h):")
            
            recent_executions = CrawlerExecucao.objects.filter(
                data_inicio__gte=now - timedelta(days=1),
                crawler__agendamentos__isnull=False
            ).select_related('crawler').order_by('-data_inicio')[:20]
            
            if recent_executions.exists():
                exec_data = []
                for exec in recent_executions:
                    status_icon = "✅" if exec.status == 'SUCESSO' else "❌"
                    exec_data.append([
                        exec.data_inicio.strftime('%d/%m %H:%M'),
                        exec.crawler.nome,
                        f"{status_icon} {exec.get_status_display()}",
                        exec.duracao_formatada,
                        exec.valor_processado or "-"
                    ])
                
                exec_headers = ["Data/Hora", "Crawler", "Status", "Duração", "Valor"]
                self.stdout.write(tabulate(exec_data, headers=exec_headers, tablefmt='simple'))
            else:
                self.stdout.write("   Nenhuma execução recente encontrada")