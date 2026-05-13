#!/usr/bin/env python3
"""
Management command para testar o sistema de agendamentos com periodicidade em segundos.

Usage:
    python manage.py testar_agendamento_segundos
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from produto.models import CrawlerAgendamento, CrawlerConfig
from produto.crawler_service import CrawlerService


class Command(BaseCommand):
    help = 'Testa o sistema de agendamentos com periodicidade em segundos'
    
    def handle(self, *args, **options):
        self.stdout.write("=== TESTE DO SISTEMA DE AGENDAMENTOS (SEGUNDOS) ===\n")
        
        # Buscar um crawler ativo
        crawler = CrawlerConfig.objects.filter(
            ativo=True,
            status='ATIVO'
        ).first()
        
        if not crawler:
            self.stdout.write(self.style.ERROR("❌ Nenhum crawler ativo encontrado!"))
            return
        
        self.stdout.write(f"✅ Usando crawler: {crawler.nome}")
        
        # Testar diferentes periodicidades em segundos
        periodicidades_teste = ['5SEG', '10SEG', '15SEG', '30SEG', '60SEG']
        
        agendamentos_criados = []
        
        for periodicidade in periodicidades_teste:
            # Criar agendamento de teste
            agendamento = CrawlerAgendamento.objects.create(
                crawler=crawler,
                empresa=crawler.empresa,
                criado_por=crawler.criado_por,
                nome=f"Teste {periodicidade} - {timezone.now().strftime('%H:%M:%S')}",
                descricao=f"Agendamento de teste com periodicidade {periodicidade}",
                data_inicio=timezone.now(),
                periodicidade=periodicidade,
                status='ATIVO'
            )
            
            agendamentos_criados.append(agendamento)
            
            self.stdout.write(f"📋 Agendamento {periodicidade} criado:")
            self.stdout.write(f"   ID: {agendamento.id}")
            self.stdout.write(f"   Nome: {agendamento.nome}")
            self.stdout.write(f"   Próxima execução: {agendamento.proxima_execucao}")
            
            # Testar cálculo da próxima execução
            proxima = agendamento.calcular_proxima_execucao()
            self.stdout.write(f"   Cálculo próxima execução: {proxima}")
            
            # Verificar diferença de tempo
            if proxima:
                diferenca = proxima - timezone.now()
                self.stdout.write(f"   Diferença em segundos: {diferenca.total_seconds()}")
            
            # Testar se pode ser executado
            pode_executar = agendamento.pode_executar_agora()
            self.stdout.write(f"   Pode executar agora: {'Sim' if pode_executar else 'Não'}")
            self.stdout.write("")
        
        # Aguardar um pouco e mostrar estatísticas
        self.stdout.write("⏱️  Aguardando 10 segundos para verificar atualizações...")
        import time
        time.sleep(10)
        
        # Verificar se as próximas execuções foram atualizadas
        self.stdout.write("\n📊 Verificando atualizações após 10 segundos:")
        for agendamento in agendamentos_criados:
            agendamento.refresh_from_db()
            self.stdout.write(f"   {agendamento.get_periodicidade_display()}: próxima em {agendamento.proxima_execucao}")
        
        # Limpar agendamentos de teste
        self.stdout.write(f"\n🗑️  Removendo {len(agendamentos_criados)} agendamentos de teste...")
        for agendamento in agendamentos_criados:
            agendamento.delete()
        
        self.stdout.write(f"✅ Agendamentos removidos")
        self.stdout.write(f"\n🏁 Teste do sistema de agendamentos em segundos concluído!")
        self.stdout.write("💡 Novas periodicidades disponíveis: 5SEG, 10SEG, 15SEG, 30SEG, 60SEG")