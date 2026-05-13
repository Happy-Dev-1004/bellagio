"""
Migra CrawlerAgendamento existentes para PeriodicTask do django-celery-beat.
Executar UMA vez após o deploy com Celery habilitado:

    python manage.py migrar_para_celery_beat [--dry-run]
"""
import logging
from django.core.management.base import BaseCommand
from django.utils import timezone

logger = logging.getLogger(__name__)

PERIODICIDADE_PARA_SEGUNDOS = {
    '5SEG': 5,
    '10SEG': 10,
    '15SEG': 15,
    '30SEG': 30,
    '60SEG': 60,
    '5MIN': 300,
    '15MIN': 900,
    '30MIN': 1800,
    '1HORA': 3600,
    '2HORAS': 7200,
    '4HORAS': 14400,
    'DIARIO': 86400,
}


class Command(BaseCommand):
    help = 'Migra CrawlerAgendamento para PeriodicTask do Celery Beat'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Exibe o que seria criado sem salvar',
        )

    def handle(self, *args, **options):
        from django_celery_beat.models import PeriodicTask, IntervalSchedule, CrontabSchedule
        from produto.models import CrawlerAgendamento
        import json

        dry_run = options['dry_run']

        agendamentos = CrawlerAgendamento.objects.filter(
            status='ATIVO'
        ).select_related('crawler')

        self.stdout.write(f'Encontrados {agendamentos.count()} agendamentos ativos.')

        criados = 0
        ignorados = 0

        for ag in agendamentos:
            periodicidade = ag.periodicidade

            if periodicidade == 'MANUAL':
                self.stdout.write(f'  [IGNORADO] {ag.nome} — periodicidade MANUAL, sem task periódica')
                ignorados += 1
                continue

            segundos = PERIODICIDADE_PARA_SEGUNDOS.get(periodicidade)
            if not segundos:
                self.stdout.write(
                    self.style.WARNING(f'  [DESCONHECIDO] {ag.nome} — periodicidade {periodicidade} não mapeada')
                )
                ignorados += 1
                continue

            task_name = f'crawler-{ag.crawler.id}-{ag.id}'
            task_args = json.dumps([str(ag.crawler.id)])

            self.stdout.write(
                f'  {"[DRY-RUN] " if dry_run else ""}Criando PeriodicTask: {task_name} '
                f'(a cada {segundos}s)'
            )

            if not dry_run:
                schedule, _ = IntervalSchedule.objects.get_or_create(
                    every=segundos,
                    period=IntervalSchedule.SECONDS,
                )

                PeriodicTask.objects.update_or_create(
                    name=task_name,
                    defaults={
                        'task': 'produto.tasks.executar_crawler',
                        'interval': schedule,
                        'args': task_args,
                        'enabled': True,
                        'description': f'Crawler: {ag.crawler.nome} | Agendamento: {ag.nome}',
                        'start_time': ag.data_inicio,
                        'expires': ag.data_fim,
                    }
                )

            criados += 1

        # Adiciona tarefa de expurgo diário (02:00 AM)
        self.stdout.write('\nAdicionando tarefa de expurgo diário de cotações...')
        if not dry_run:
            crontab, _ = CrontabSchedule.objects.get_or_create(
                minute='0',
                hour='2',
                day_of_week='*',
                day_of_month='*',
                month_of_year='*',
                timezone=timezone.get_current_timezone(),
            )
            PeriodicTask.objects.update_or_create(
                name='expurgo-cotacoes-diario',
                defaults={
                    'task': 'produto.tasks.expurgo_cotacoes',
                    'crontab': crontab,
                    'args': '[]',
                    'kwargs': '{"dias": 30}',
                    'enabled': True,
                    'description': 'Remove cotações com mais de 30 dias (02:00 AM)',
                }
            )

        self.stdout.write(self.style.SUCCESS(
            f'\nMigração concluída: {criados} tasks criadas, {ignorados} ignoradas.'
        ))
        if dry_run:
            self.stdout.write(self.style.WARNING('Modo dry-run: nenhuma alteração salva.'))
