from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from produto.models import TipoCafe
from empresas.models import Empresa

User = get_user_model()


class Command(BaseCommand):
    help = 'Cria tipos de café padrão para todas as empresas'

    def handle(self, *args, **options):
        tipos_padrao = [
            {'codigo': 'DURO', 'nome': 'Bebida Dura', 'descricao': 'Café com bebida dura'},
            {'codigo': 'RIADO', 'nome': 'Bebida Riada', 'descricao': 'Café com bebida riada'},
            {'codigo': 'RIO', 'nome': 'Bebida Rio', 'descricao': 'Café com bebida rio'},
            {'codigo': 'B1B', 'nome': 'Bebida 1ª Boa', 'descricao': 'Café primeira boa'},
            {'codigo': 'B2B', 'nome': 'Bebida 2ª Boa', 'descricao': 'Café segunda boa'},
            {'codigo': 'MOLE', 'nome': 'Bebida Mole', 'descricao': 'Café com bebida mole'},
            {'codigo': 'APENAS_MOLE', 'nome': 'Apenas Mole', 'descricao': 'Café apenas mole'},
            {'codigo': 'ESTRITAMENTE_MOLE', 'nome': 'Estritamente Mole', 'descricao': 'Café estritamente mole'},
        ]

        # Buscar todas as empresas
        empresas = Empresa.objects.all()
        
        if not empresas.exists():
            self.stdout.write(
                self.style.ERROR('Nenhuma empresa encontrada. Crie pelo menos uma empresa primeiro.')
            )
            return

        # Buscar um usuário superuser para usar como criador
        superuser = User.objects.filter(is_superuser=True).first()
        if not superuser:
            self.stdout.write(
                self.style.ERROR('Nenhum superusuário encontrado. Execute: python manage.py createsuperuser')
            )
            return

        total_criados = 0
        
        for empresa in empresas:
            self.stdout.write(f'Processando empresa: {empresa.razao_social}')
            
            for tipo_data in tipos_padrao:
                tipo, created = TipoCafe.objects.get_or_create(
                    empresa=empresa,
                    codigo=tipo_data['codigo'],
                    defaults={
                        'nome': tipo_data['nome'],
                        'descricao': tipo_data['descricao'],
                        'criado_por': superuser,
                        'atualizado_por': superuser,
                    }
                )
                
                if created:
                    total_criados += 1
                    self.stdout.write(f'  - Criado: {tipo.codigo} - {tipo.nome}')
                else:
                    self.stdout.write(f'  - Já existe: {tipo.codigo} - {tipo.nome}')

        self.stdout.write(
            self.style.SUCCESS(f'Setup concluído! {total_criados} tipos de café criados.')
        )
        
        # Verificar se há tipos cadastrados agora
        total_tipos = TipoCafe.objects.count()
        self.stdout.write(f'Total de tipos de café no sistema: {total_tipos}')
        
        for empresa in empresas:
            count = TipoCafe.objects.filter(empresa=empresa).count()
            self.stdout.write(f'  - Empresa {empresa.razao_social}: {count} tipos')