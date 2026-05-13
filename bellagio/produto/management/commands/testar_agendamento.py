#!/usr/bin/env python3
"""
Management command para testar o sistema de agendamentos.

Usage:
    python manage.py testar_agendamento
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from produto.models import CrawlerAgendamento, CrawlerConfig
from produto.crawler_service import CrawlerService


class Command(BaseCommand):
    help = 'Testa o sistema de agendamentos criando um agendamento temporário'
    
    def handle(self, *args, **options):
        self.stdout.write("=== TESTE DO SISTEMA DE AGENDAMENTOS ===\n")
        
        # Buscar um crawler ativo
        crawler = CrawlerConfig.objects.filter(
            ativo=True,
            status='ATIVO'
        ).first()
        
        if not crawler:
            self.stdout.write(self.style.ERROR("❌ Nenhum crawler ativo encontrado!"))
            return
        
        self.stdout.write(f"✅ Usando crawler: {crawler.nome}")
        
        # Criar agendamento de teste
        agendamento = CrawlerAgendamento.objects.create(
            crawler=crawler,
            empresa=crawler.empresa,
            criado_por=crawler.criado_por,
            nome=f"Teste - {timezone.now().strftime('%H:%M:%S')}",
            descricao="Agendamento criado para teste do sistema",
            data_inicio=timezone.now(),
            periodicidade='5MIN',
            status='ATIVO'
        )
        
        self.stdout.write(f"📋 Agendamento de teste criado: {agendamento.nome}")
        self.stdout.write(f"   ID: {agendamento.id}")
        self.stdout.write(f"   Próxima execução: {agendamento.proxima_execucao}")
        
        # Testar se pode ser executado
        pode_executar = agendamento.pode_executar_agora()
        self.stdout.write(f"   Pode executar agora: {'Sim' if pode_executar else 'Não'}")
        
        if pode_executar:
            self.stdout.write("\n🚀 Executando crawler via agendamento...")
            
            try:
                service = CrawlerService()
                execucao = service.executar_crawler(crawler)
                
                # Registrar no agendamento
                sucesso = execucao.status == 'SUCESSO'
                agendamento.registrar_execucao(sucesso=sucesso)
                
                self.stdout.write(f"✅ Execução concluída:")
                self.stdout.write(f"   Status: {execucao.get_status_display()}")
                self.stdout.write(f"   Duração: {execucao.duracao_formatada}")
                
                if sucesso:
                    self.stdout.write(f"   Valor: {execucao.valor_processado}")
                else:
                    self.stdout.write(f"   Erro: {execucao.erro_detalhado}")
                
                # Mostrar estatísticas atualizadas do agendamento
                agendamento.refresh_from_db()
                self.stdout.write(f"\n📊 Estatísticas do agendamento:")
                self.stdout.write(f"   Total execuções: {agendamento.total_execucoes}")
                self.stdout.write(f"   Sucessos: {agendamento.total_sucessos}")
                self.stdout.write(f"   Erros: {agendamento.total_erros}")
                self.stdout.write(f"   Última execução: {agendamento.ultima_execucao}")
                self.stdout.write(f"   Próxima execução: {agendamento.proxima_execucao}")
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Erro na execução: {e}"))
        
        # Perguntar se deve manter ou remover o agendamento
        self.stdout.write(f"\n🗑️  Removendo agendamento de teste...")
        agendamento.delete()
        self.stdout.write(f"✅ Agendamento removido")
        
        self.stdout.write(f"\n🏁 Teste do sistema de agendamentos concluído!")