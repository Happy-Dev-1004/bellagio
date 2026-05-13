"""
Management command para expurgo de cotações antigas.
Remove registros de CotacaoDolar e CotacaoBolsa com mais de X dias.
"""

import logging
from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db import transaction

from produto.models import CotacaoDolar, CotacaoBolsa

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Remove cotações de dólar e bolsa com mais de X dias (padrão: 30 dias)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dias',
            type=int,
            default=30,
            help='Quantidade de dias para manter os dados (padrão: 30)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Apenas mostra o que seria deletado, sem executar'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Executa sem pedir confirmação'
        )
        parser.add_argument(
            '--tipo',
            choices=['dolar', 'bolsa', 'ambos'],
            default='ambos',
            help='Tipo de cotação para expurgar (padrão: ambos)'
        )

    def handle(self, *args, **options):
        dias = options['dias']
        dry_run = options['dry_run']
        force = options['force']
        tipo = options['tipo']

        if dias < 1:
            raise CommandError('O número de dias deve ser maior que 0')

        # Data de corte
        data_corte = timezone.now() - timedelta(days=dias)
        
        self.stdout.write(f'\n📊 Expurgo de Cotações')
        self.stdout.write(f'=' * 50)
        self.stdout.write(f'Data de corte: {data_corte.strftime("%d/%m/%Y %H:%M")}')
        self.stdout.write(f'Registros mais antigos que {dias} dias serão removidos\n')

        # Contagem de registros a serem deletados
        stats = {}
        
        if tipo in ['dolar', 'ambos']:
            cotacoes_dolar = CotacaoDolar.objects.filter(data_hora__lt=data_corte)
            stats['dolar'] = {
                'total': CotacaoDolar.objects.count(),
                'a_deletar': cotacoes_dolar.count(),
                'queryset': cotacoes_dolar
            }
            self.stdout.write(f'💵 Cotações Dólar:')
            self.stdout.write(f'   Total: {stats["dolar"]["total"]}')
            self.stdout.write(f'   A deletar: {stats["dolar"]["a_deletar"]}')
            self.stdout.write(f'   Restantes: {stats["dolar"]["total"] - stats["dolar"]["a_deletar"]}\n')

        if tipo in ['bolsa', 'ambos']:
            cotacoes_bolsa = CotacaoBolsa.objects.filter(data_hora__lt=data_corte)
            stats['bolsa'] = {
                'total': CotacaoBolsa.objects.count(),
                'a_deletar': cotacoes_bolsa.count(),
                'queryset': cotacoes_bolsa
            }
            self.stdout.write(f'📈 Cotações Bolsa:')
            self.stdout.write(f'   Total: {stats["bolsa"]["total"]}')
            self.stdout.write(f'   A deletar: {stats["bolsa"]["a_deletar"]}')
            self.stdout.write(f'   Restantes: {stats["bolsa"]["total"] - stats["bolsa"]["a_deletar"]}\n')

        # Verificar se há algo a deletar
        total_a_deletar = sum(s['a_deletar'] for s in stats.values())
        
        if total_a_deletar == 0:
            self.stdout.write(self.style.SUCCESS('\n✅ Nenhum registro para expurgar!'))
            return

        # Modo dry-run
        if dry_run:
            self.stdout.write(self.style.WARNING(
                f'\n🔍 [DRY-RUN] {total_a_deletar} registros seriam deletados.'
            ))
            self.stdout.write('Execute sem --dry-run para efetuar a exclusão.')
            return

        # Confirmação
        if not force:
            self.stdout.write(self.style.WARNING(
                f'\n⚠️  ATENÇÃO: {total_a_deletar} registros serão permanentemente deletados!'
            ))
            confirm = input('Deseja continuar? (digite "sim" para confirmar): ')
            if confirm.lower() != 'sim':
                self.stdout.write(self.style.ERROR('\n❌ Operação cancelada pelo usuário.'))
                return

        # Executar expurgo
        self.stdout.write('\n🗑️  Executando expurgo...')
        
        try:
            with transaction.atomic():
                deletados = {'dolar': 0, 'bolsa': 0}
                
                if 'dolar' in stats:
                    count, _ = stats['dolar']['queryset'].delete()
                    deletados['dolar'] = count
                    logger.info(f'Expurgo: {count} cotações de dólar removidas')
                
                if 'bolsa' in stats:
                    count, _ = stats['bolsa']['queryset'].delete()
                    deletados['bolsa'] = count
                    logger.info(f'Expurgo: {count} cotações de bolsa removidas')
                
                total_deletado = sum(deletados.values())
                
                self.stdout.write(self.style.SUCCESS(
                    f'\n✅ Expurgo concluído! {total_deletado} registros removidos.'
                ))
                
                if 'dolar' in stats:
                    self.stdout.write(f'   💵 Dólar: {deletados["dolar"]} registros')
                if 'bolsa' in stats:
                    self.stdout.write(f'   📈 Bolsa: {deletados["bolsa"]} registros')
                    
        except Exception as e:
            logger.exception(f'Erro durante expurgo: {e}')
            raise CommandError(f'Erro durante expurgo: {e}')
