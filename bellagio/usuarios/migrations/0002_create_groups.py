# Migration para criar grupos padrão

from django.db import migrations
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType


def create_default_groups(apps, schema_editor):
    """Cria os grupos padrão do sistema"""
    
    # Criar grupos
    admin_group, created = Group.objects.get_or_create(name='Administradores')
    client_group, created = Group.objects.get_or_create(name='Clientes / Produtor de Café')
    
    # Obter content types relevantes
    try:
        user_ct = ContentType.objects.get(app_label='auth', model='user')
        perfil_ct = ContentType.objects.get(app_label='usuarios', model='perfilusuario')
        empresa_ct = ContentType.objects.get(app_label='empresas', model='empresa')
    except ContentType.DoesNotExist:
        return  # Skip se os content types não existem ainda
    
    # Permissões para Administradores (acesso total)
    admin_permissions = Permission.objects.filter(
        content_type__in=[user_ct, perfil_ct, empresa_ct]
    )
    admin_group.permissions.set(admin_permissions)
    
    # Permissões para Clientes (apenas visualizar próprios dados)
    client_permissions = Permission.objects.filter(
        content_type=perfil_ct,
        codename__in=['view_perfilusuario', 'change_perfilusuario']
    )
    client_group.permissions.set(client_permissions)


def remove_default_groups(apps, schema_editor):
    """Remove os grupos padrão"""
    Group.objects.filter(
        name__in=['Administradores', 'Clientes / Produtor de Café']
    ).delete()


class Migration(migrations.Migration):
    
    dependencies = [
        ('usuarios', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        migrations.RunPython(create_default_groups, remove_default_groups),
    ]