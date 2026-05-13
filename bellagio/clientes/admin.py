from django.contrib import admin
from .models import Cliente, Endereco, Contato, TipoEndereco, TipoContato


class EnderecoInline(admin.TabularInline):
    model = Endereco
    extra = 0
    fields = ('tipo', 'cep', 'logradouro', 'numero', 'bairro', 'cidade', 'estado', 'principal')


class ContatoInline(admin.TabularInline):
    model = Contato
    extra = 0
    fields = ('tipo', 'valor', 'observacoes', 'principal')


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = (
        'nome_display', 'tipo_pessoa', 'documento_principal', 
        'email', 'ativo', 'tem_usuario', 'empresa', 'created_at'
    )
    list_filter = ('tipo_pessoa', 'ativo', 'empresa', 'created_at', 'created_by')
    search_fields = (
        'nome_completo', 'razao_social', 'nome_fantasia', 
        'cpf', 'cnpj', 'email', 'usuario__username'
    )
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')
    inlines = [EnderecoInline, ContatoInline]
    
    fieldsets = (
        ('Tipo de Pessoa', {
            'fields': ('tipo_pessoa',)
        }),
        ('Pessoa Física', {
            'fields': ('nome_completo', 'cpf', 'rg', 'data_nascimento'),
            'classes': ('collapse',),
            'description': 'Campos específicos para pessoa física'
        }),
        ('Pessoa Jurídica', {
            'fields': ('razao_social', 'nome_fantasia', 'cnpj', 'inscricao_estadual'),
            'classes': ('collapse',),
            'description': 'Campos específicos para pessoa jurídica'
        }),
        ('Dados Gerais', {
            'fields': ('email', 'observacoes', 'ativo', 'usuario')
        }),
        ('Auditoria', {
            'fields': ('empresa', 'created_at', 'updated_at', 'created_by', 'updated_by'),
            'classes': ('collapse',),
            'description': 'Informações de controle e auditoria'
        }),
    )
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        # Se o usuário não for superuser, filtrar pela empresa
        if not request.user.is_superuser and hasattr(request.user, 'perfil'):
            qs = qs.filter(empresa=request.user.perfil.empresa)
        return qs
    
    def tem_usuario(self, obj):
        return bool(obj.usuario)
    tem_usuario.short_description = 'Tem Usuário'
    tem_usuario.boolean = True
    
    def save_model(self, request, obj, form, change):
        # Garantir que a empresa seja definida se não estiver
        if not obj.empresa_id and hasattr(request.user, 'perfil'):
            obj.empresa = request.user.perfil.empresa
        super().save_model(request, obj, form, change)


@admin.register(TipoEndereco)
class TipoEnderecoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'ativo')
    list_filter = ('ativo',)
    search_fields = ('nome',)


@admin.register(TipoContato)
class TipoContatoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'ativo')
    list_filter = ('ativo',)
    search_fields = ('nome',)


@admin.register(Endereco)
class EnderecoAdmin(admin.ModelAdmin):
    list_display = ('cliente', 'tipo', 'logradouro', 'cidade', 'estado', 'principal')
    list_filter = ('tipo', 'estado', 'principal')
    search_fields = ('cliente__nome_completo', 'cliente__razao_social', 'logradouro', 'cidade')


@admin.register(Contato)
class ContatoAdmin(admin.ModelAdmin):
    list_display = ('cliente', 'tipo', 'valor', 'principal')
    list_filter = ('tipo', 'principal')
    search_fields = ('cliente__nome_completo', 'cliente__razao_social', 'valor')