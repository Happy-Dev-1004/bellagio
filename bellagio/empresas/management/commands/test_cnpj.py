"""
Comando para testar a validação de CNPJ
"""
from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError
from empresas.validators import validate_cnpj, format_cnpj


class Command(BaseCommand):
    help = 'Testa a validação de CNPJ'

    def add_arguments(self, parser):
        parser.add_argument(
            'cnpj',
            nargs='?',
            type=str,
            help='CNPJ para testar (opcional)'
        )
        parser.add_argument(
            '--test-all',
            action='store_true',
            help='Executa testes com CNPJs conhecidos'
        )

    def handle(self, *args, **options):
        if options['test_all']:
            self.run_test_suite()
        elif options['cnpj']:
            self.test_single_cnpj(options['cnpj'])
        else:
            self.stdout.write(
                self.style.ERROR('Forneça um CNPJ ou use --test-all')
            )

    def test_single_cnpj(self, cnpj):
        """Testa um CNPJ específico"""
        self.stdout.write(f'\nTestando CNPJ: {cnpj}')
        self.stdout.write('-' * 50)
        
        try:
            validate_cnpj(cnpj)
            formatted = format_cnpj(cnpj)
            self.stdout.write(
                self.style.SUCCESS(f'✓ CNPJ VÁLIDO: {formatted}')
            )
        except ValidationError as e:
            self.stdout.write(
                self.style.ERROR(f'✗ CNPJ INVÁLIDO: {e.message}')
            )

    def run_test_suite(self):
        """Executa suite de testes com CNPJs conhecidos"""
        self.stdout.write('\n=== SUITE DE TESTES DE CNPJ ===\n')
        
        # CNPJs válidos para teste
        valid_cnpjs = [
            '11.222.333/0001-81',
            '11222333000181',
            '60.746.948/0001-12',  # Apple Brasil
        ]
        
        # CNPJs inválidos para teste
        invalid_cnpjs = [
            '11.222.333/0001-82',  # Dígito errado
            '00000000000000',       # Zeros
            '11111111111111',       # Repetidos
            '123456789012',         # Poucos dígitos
            '1234567890123456',     # Muitos dígitos
        ]
        
        self.stdout.write(self.style.SUCCESS('CNPJs VÁLIDOS:'))
        for cnpj in valid_cnpjs:
            try:
                validate_cnpj(cnpj)
                formatted = format_cnpj(cnpj)
                self.stdout.write(f'  ✓ {cnpj} → {formatted}')
            except ValidationError as e:
                self.stdout.write(
                    self.style.ERROR(f'  ✗ {cnpj} (deveria ser válido): {e.message}')
                )
        
        self.stdout.write(f'\n{self.style.ERROR("CNPJs INVÁLIDOS:")}')
        for cnpj in invalid_cnpjs:
            try:
                validate_cnpj(cnpj)
                self.stdout.write(
                    self.style.ERROR(f'  ✗ {cnpj} (deveria ser inválido mas foi aceito)')
                )
            except ValidationError as e:
                self.stdout.write(f'  ✓ {cnpj} → {e.message}')
        
        self.stdout.write(f'\n{self.style.SUCCESS("Teste concluído!")}')
        self.stdout.write('\nPara testar um CNPJ específico, use:')
        self.stdout.write('python manage.py test_cnpj "11.222.333/0001-81"')