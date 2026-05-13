#!/usr/bin/env python3
"""
Comando para configurar o crawler de notícias de café com agendamento.
Usage: python manage.py setup_crawler_noticias
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import time, timedelta
from produto.models import CrawlerConfig, CrawlerAgendamento
from empresas.models import Empresa


class Command(BaseCommand):
    help = 'Configura o crawler de notícias de café com agendamento automático'

    def add_arguments(self, parser):
        parser.add_argument(
            '--empresa-id',
            type=str,
            help='ID da empresa (opcional, usará a primeira se não especificado)'
        )
        parser.add_argument(
            '--periodicidade',
            type=str,
            default='4HORAS',
            choices=['15MIN', '30MIN', '1HORA', '2HORAS', '4HORAS', 'DIARIO'],
            help='Periodicidade do agendamento (padrão: 4HORAS)'
        )

    def handle(self, *args, **options):
        self.stdout.write("🔧 Configurando crawler de notícias de café...")
        
        # Obter empresa
        if options['empresa_id']:
            try:
                empresa = Empresa.objects.get(id=options['empresa_id'])
            except Empresa.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"❌ Empresa com ID {options['empresa_id']} não encontrada"))
                return
        else:
            empresa = Empresa.objects.first()
            if not empresa:
                self.stdout.write(self.style.ERROR("❌ Nenhuma empresa encontrada"))
                return
        
        nome_empresa = getattr(empresa, 'nome_fantasia', None) or getattr(empresa, 'razao_social', str(empresa))
        self.stdout.write(f"✅ Usando empresa: {nome_empresa}")
        
        # Criar ou atualizar configuração do crawler
        crawler_config, created = CrawlerConfig.objects.get_or_create(
            empresa=empresa,
            nome="Notícias de Café - Investing.com",
            defaults={
                'tipo': 'NOTICIAS',
                'metodo': 'HTML_SCRAPING',
                'url_origem': 'https://br.investing.com/commodities/us-coffee-c/news',
                'css_selector': '.articleItem, [data-test="article-item"]',
                'periodicidade': options['periodicidade'],
                'status': 'ATIVO',
                'ativo': True,
                'timeout_segundos': 60,
                'user_agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'observacoes': 'Crawler otimizado para notícias de café do Investing.com. Executa sem Selenium para maior velocidade.'
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS("✅ Configuração do crawler criada"))
        else:
            # Atualizar configuração existente
            crawler_config.tipo = 'NOTICIAS'
            crawler_config.url_origem = 'https://br.investing.com/commodities/us-coffee-c/news'
            crawler_config.css_selector = '.articleItem, [data-test="article-item"]'
            crawler_config.timeout_segundos = 60
            crawler_config.periodicidade = options['periodicidade']
            crawler_config.save()
            self.stdout.write(self.style.SUCCESS("✅ Configuração do crawler atualizada"))
        
        # Criar agendamento
        agendamento, created = CrawlerAgendamento.objects.get_or_create(
            crawler=crawler_config,
            nome=f"Agendamento Notícias - {options['periodicidade']}",
            defaults={
                'empresa': empresa,
                'descricao': f'Execução automática do crawler de notícias a cada {options["periodicidade"]}',
                'data_inicio': timezone.now(),
                'periodicidade': options['periodicidade'],
                'status': 'ATIVO'
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS("✅ Agendamento criado"))
        else:
            # Atualizar agendamento existente
            agendamento.periodicidade = options['periodicidade']
            agendamento.status = 'ATIVO'
            agendamento.data_inicio = timezone.now()
            agendamento.save()
            self.stdout.write(self.style.SUCCESS("✅ Agendamento atualizado"))
        
        # Calcular e definir próxima execução
        agendamento.atualizar_proxima_execucao()
        
        self.stdout.write("\n📊 RESUMO DA CONFIGURAÇÃO:")
        self.stdout.write(f"   Empresa: {nome_empresa}")
        self.stdout.write(f"   Crawler: {crawler_config.nome}")
        self.stdout.write(f"   URL: {crawler_config.url_origem}")
        self.stdout.write(f"   Periodicidade: {options['periodicidade']}")
        self.stdout.write(f"   Status: {crawler_config.get_status_display()}")
        self.stdout.write(f"   Próxima execução: {agendamento.proxima_execucao}")
        
        self.stdout.write("\n🚀 PRÓXIMOS PASSOS:")
        self.stdout.write("1. Execute: python manage.py executar_agendamentos --verbose")
        self.stdout.write("2. Configure um cron job para executar o comando acima periodicamente")
        self.stdout.write("3. Monitore as execuções no admin ou via API")
        
        self.stdout.write(self.style.SUCCESS("\n✅ Configuração concluída com sucesso!"))