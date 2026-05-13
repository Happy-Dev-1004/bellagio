from django.contrib import admin
from .models import Empresa, EmpresaUsuario, EmpresaCircuitBreakLog


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = (
        'nome_fantasia', 'razao_social', 'cnpj', 'ativa', 'aceita_propostas', 'data_cadastro'
    )
    search_fields = ('nome_fantasia', 'razao_social', 'cnpj')
    list_filter = ('ativa', 'aceita_propostas', 'paleta_visual', 'estado')
    readonly_fields = (
        'circuit_break_atualizado_em', 'circuit_break_atualizado_por',
    )


@admin.register(EmpresaUsuario)
class EmpresaUsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario','empresa','papel','ativo','created_at','updated_at')
    search_fields = ('usuario__username','usuario__email','empresa__nome_fantasia','empresa__razao_social')
    list_filter = ('papel','ativo')


@admin.register(EmpresaCircuitBreakLog)
class EmpresaCircuitBreakLogAdmin(admin.ModelAdmin):
    list_display = ('empresa', 'aceita_propostas', 'motivo', 'alterado_por', 'alterado_em')
    list_filter = ('aceita_propostas', 'empresa')
    search_fields = ('empresa__nome_fantasia', 'alterado_por__username', 'motivo')
    readonly_fields = ('empresa', 'aceita_propostas', 'motivo', 'alterado_por', 'alterado_em')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser