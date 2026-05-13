from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from clientes.models import TipoEndereco, TipoContato, Cliente
from empresas.models import Empresa


class Command(BaseCommand):
    help = 'Configura tipos padrão de endereços e contatos para o sistema de clientes'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Recriar todos os tipos (remove existentes)',
        )
    
    def handle(self, *args, **options):
        self.stdout.write('🔧 Configurando sistema de clientes...')
        
        if options['reset']:
            self.stdout.write('⚠️  Removendo tipos existentes...')
            TipoEndereco.objects.all().delete()
            TipoContato.objects.all().delete()
        
        # Tipos de endereço
        self.stdout.write('📍 Configurando tipos de endereço...')
        tipos_endereco = [
            'Principal', 'Trabalho', 'Fazenda', 'Correspondência', 
            'Entrega', 'Cobrança', 'Filial', 'Depósito'
        ]
        for tipo_nome in tipos_endereco:
            obj, created = TipoEndereco.objects.get_or_create(nome=tipo_nome)
            if created:
                self.stdout.write(f'  ✓ Tipo de endereço criado: {tipo_nome}')
            else:
                self.stdout.write(f'  → Tipo de endereço já existe: {tipo_nome}')
        
        # Tipos de contato
        self.stdout.write('📱 Configurando tipos de contato...')
        tipos_contato = [
            'Telefone Residencial', 'Telefone Comercial', 'Celular',
            'WhatsApp', 'E-mail', 'E-mail Comercial', 'Fax', 
            'Skype', 'Telegram', 'Instagram', 'Facebook'
        ]
        for tipo_nome in tipos_contato:
            obj, created = TipoContato.objects.get_or_create(nome=tipo_nome)
            if created:
                self.stdout.write(f'  ✓ Tipo de contato criado: {tipo_nome}')
            else:
                self.stdout.write(f'  → Tipo de contato já existe: {tipo_nome}')
        
        # Estatísticas
        self.stdout.write('')
        self.stdout.write('📊 Estatísticas do sistema:')
        self.stdout.write(f'  • Empresas cadastradas: {Empresa.objects.count()}')
        self.stdout.write(f'  • Usuários ativos: {User.objects.filter(is_active=True).count()}')
        self.stdout.write(f'  • Clientes cadastrados: {Cliente.objects.count()}')
        self.stdout.write(f'  • Tipos de endereço: {TipoEndereco.objects.count()}')
        self.stdout.write(f'  • Tipos de contato: {TipoContato.objects.count()}')
        
        self.stdout.write('')
        self.stdout.write(
            self.style.SUCCESS('✅ Sistema de clientes configurado com sucesso!')
        )
        self.stdout.write('')
        self.stdout.write('🚀 Funcionalidades disponíveis:')
        self.stdout.write('  • Cadastro de Pessoa Física e Jurídica')
        self.stdout.write('  • Múltiplos endereços por cliente')
        self.stdout.write('  • Múltiplos contatos por cliente') 
        self.stdout.write('  • Preenchimento automático via CEP')
        self.stdout.write('  • Sistema multi-tenant por empresa')
        self.stdout.write('  • Auditoria completa (criado/alterado por)')
        self.stdout.write('  • Integração com sistema de usuários')
        self.stdout.write('')
        self.stdout.write('📖 Para usar o sistema:')
        self.stdout.write('  1. Acesse: /clientes/')
        self.stdout.write('  2. Clique em "Novo Cliente"')
        self.stdout.write('  3. Preencha os dados e digite um CEP válido')
        self.stdout.write('  4. O endereço será preenchido automaticamente!')