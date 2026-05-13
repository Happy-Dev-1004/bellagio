#!/usr/bin/env python3
"""
Management command para corrigir agendamentos sem próxima execução definida.

Usage:
    python manage.py corrigir_agendamentos
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from produto.models import CrawlerAgendamento


class Command(BaseCommand):
    help = 'Corrige agendamentos ativos que não possuem próxima execução definida'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Apenas mostra quais agendamentos seriam corrigidos sem modificá-los',
        )
    
    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        self.stdout.write("Buscando agendamentos sem próxima execução...")
        
        # Buscar agendamentos ativos sem próxima execução
        agendamentos_quebrados = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__isnull=True
        ).select_related('crawler')
        
        total_encontrados = agendamentos_quebrados.count()
        self.stdout.write(f"Encontrados {total_encontrados} agendamentos para corrigir")
        
        if total_encontrados == 0:
            self.stdout.write("✅ Todos os agendamentos ativos possuem próxima execução definida!")
            return
        
        corrigidos = 0
        
        for agendamento in agendamentos_quebrados:
            self.stdout.write(f"\n📋 Agendamento: {agendamento.nome}")
            self.stdout.write(f"   Crawler: {agendamento.crawler.nome}")
            self.stdout.write(f"   Periodicidade: {agendamento.get_periodicidade_display()}")
            self.stdout.write(f"   Data início: {agendamento.data_inicio}")
            
            if agendamento.periodicidade == 'MANUAL':
                self.stdout.write(f"   ⏭️  Pulando (agendamento manual)")
                continue
                
            # Calcular próxima execução
            proxima = agendamento.calcular_proxima_execucao()
            
            if proxima:
                self.stdout.write(f"   🔄 Nova próxima execução: {proxima}")
                
                if not dry_run:
                    agendamento.proxima_execucao = proxima
                    agendamento.save(update_fields=['proxima_execucao'])
                    self.stdout.write(f"   ✅ Corrigido!")
                else:
                    self.stdout.write(f"   🔄 [DRY-RUN] Seria corrigido")
                    
                corrigidos += 1
            else:
                self.stdout.write(f"   ❌ Não foi possível calcular próxima execução")
        
        # Resumo
        self.stdout.write(f"\n=== RESUMO ===")
        self.stdout.write(f"Agendamentos encontrados: {total_encontrados}")
        self.stdout.write(f"Agendamentos corrigidos: {corrigidos}")
        self.stdout.write(f"Modo dry-run: {'Sim' if dry_run else 'Não'}")
        
        if not dry_run and corrigidos > 0:
            self.stdout.write(self.style.SUCCESS(
                f"✅ {corrigidos} agendamentos foram corrigidos com sucesso!"
            ))
        elif dry_run:
            self.stdout.write(self.style.WARNING(
                "Execute sem --dry-run para aplicar as correções"
            ))