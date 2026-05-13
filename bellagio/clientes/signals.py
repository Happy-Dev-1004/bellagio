from .models import TipoEndereco, TipoContato


def create_default_tipos():
    """
    Criar tipos padrão de endereço e contato
    """
    # Tipos de endereço
    tipos_endereco = ['Principal', 'Trabalho', 'Fazenda', 'Correspondência']
    for tipo_nome in tipos_endereco:
        TipoEndereco.objects.get_or_create(nome=tipo_nome)
    
    # Tipos de contato
    tipos_contato = [
        'Telefone Residencial', 'Telefone Comercial', 'Celular',
        'WhatsApp', 'E-mail', 'E-mail Comercial', 'Fax'
    ]
    for tipo_nome in tipos_contato:
        TipoContato.objects.get_or_create(nome=tipo_nome)


# Executar na primeira vez que o app for carregado
try:
    create_default_tipos()
except:
    # Ignorar erros durante migrações
    pass