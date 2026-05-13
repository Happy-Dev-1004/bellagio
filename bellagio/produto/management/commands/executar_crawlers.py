from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from produto.models import CrawlerConfig, CrawlerAgendamento
from produto.services.crawler_service import CrawlerService


class Command(BaseCommand):
    help = 'Executa crawlers agendados'

    def add_arguments(self, parser):
        parser.add_argument(
            '--crawler-id',
            type=str,
            help='ID específico do crawler para executar',
        )
        parser.add_argument(
            '--tipo',
            type=str,
            choices=['DOLAR', 'BOLSA'],
            help='Tipo de crawler para executar',
        )
        parser.add_argument(
            '--forcar',
            action='store_true',
            help='Força execução mesmo se não estiver no horário',
        )

    def handle(self, *args, **options):
        crawler_service = CrawlerService()
        
        if options['crawler_id']:
            # Executa crawler específico
            try:
                crawler = CrawlerConfig.objects.get(id=options['crawler_id'])
                self.stdout.write(f"Executando crawler: {crawler.nome}")
                execucao = crawler_service.executar_crawler(crawler)
                self.stdout.write(
                    self.style.SUCCESS(f"Execução concluída: {execucao.get_status_display()}")
                )
            except CrawlerConfig.DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f"Crawler {options['crawler_id']} não encontrado")
                )
            return

        # Executa crawlers por tipo
        if options['tipo']:
            crawlers = CrawlerConfig.objects.filter(
                tipo=options['tipo'],
                ativo=True,
                status='ATIVO'
            )
        else:
            crawlers = CrawlerConfig.objects.filter(
                ativo=True,
                status='ATIVO'
            )

        agora = timezone.now()
        
        for crawler in crawlers:
            deve_executar = options['forcar']
            
            if not deve_executar:
                # Verifica se deve executar baseado na periodicidade
                deve_executar = self._deve_executar_crawler(crawler, agora)
            
            if deve_executar:
                self.stdout.write(f"Executando: {crawler.nome}")
                try:
                    execucao = crawler_service.executar_crawler(crawler)
                    self.stdout.write(
                        f"  -> {execucao.get_status_display()}"
                    )
                    if execucao.status == 'ERRO':
                        self.stdout.write(
                            self.style.WARNING(f"  -> Erro: {execucao.erro_detalhado}")
                        )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"  -> Erro na execução: {str(e)}")
                    )
            else:
                self.stdout.write(f"Pulando: {crawler.nome} (não está no horário)")

    def _deve_executar_crawler(self, crawler, agora):
        """Verifica se o crawler deve ser executado baseado na periodicidade."""
        if crawler.periodicidade == 'MANUAL':
            return False
            
        # Busca a última execução bem-sucedida
        ultima_execucao = crawler.execucoes.filter(
            status='SUCESSO'
        ).first()
        
        if not ultima_execucao:
            return True  # Primeira execução
        
        # Calcula o intervalo baseado na periodicidade
        intervalos = {
            '5SEG': timedelta(seconds=5),
            '10SEG': timedelta(seconds=10),
            '15SEG': timedelta(seconds=15),
            '30SEG': timedelta(seconds=30),
            '60SEG': timedelta(seconds=60),
            '5MIN': timedelta(minutes=5),
            '15MIN': timedelta(minutes=15),
            '30MIN': timedelta(minutes=30),
            '1HORA': timedelta(hours=1),
            '2HORAS': timedelta(hours=2),
            '4HORAS': timedelta(hours=4),
            'DIARIO': timedelta(days=1),
        }
        
        intervalo = intervalos.get(crawler.periodicidade)
        if not intervalo:
            return False
            
        tempo_decorrido = agora - ultima_execucao.data_inicio
        return tempo_decorrido >= intervalo