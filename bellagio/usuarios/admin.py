from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import PerfilUsuario


class PerfilUsuarioInline(admin.StackedInline):
    model = PerfilUsuario
    fk_name = 'user'  # Especifica qual ForeignKey usar (evita ambiguidade com created_by/updated_by)
    can_delete = False
    verbose_name_plural = 'Perfil'
    extra = 0


class UserAdmin(BaseUserAdmin):
    inlines = (PerfilUsuarioInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_active', 'get_empresa', 'get_grupos', 'date_joined')
    list_filter = ('is_active', 'is_staff', 'groups', 'perfil__empresa')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    
    def get_empresa(self, obj):
        if hasattr(obj, 'perfil'):
            return obj.perfil.empresa.nome_fantasia
        return '-'
    get_empresa.short_description = 'Empresa'
    
    def get_grupos(self, obj):
        return ', '.join([grupo.name for grupo in obj.groups.all()])
    get_grupos.short_description = 'Grupos'


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('user', 'empresa', 'cargo', 'telefone', 'recebe_notificacoes', 'created_at')
    list_filter = ('empresa', 'recebe_notificacoes', 'created_at', 'user__groups')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'user__email', 'cargo')
    readonly_fields = ('created_at', 'updated_at', 'created_by', 'updated_by')
    
    fieldsets = (
        ('Informações Básicas', {
            'fields': ('user', 'empresa')
        }),
        ('Detalhes do Perfil', {
            'fields': ('telefone', 'cargo', 'recebe_notificacoes')
        }),
        ('Auditoria', {
            'fields': ('created_at', 'updated_at', 'created_by', 'updated_by'),
            'classes': ('collapse',)
        }),
    )


# Registrar o novo UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)