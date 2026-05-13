from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User, Group
from .models import PerfilUsuario


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Signal para criar automaticamente o perfil do usuário quando um User é criado
    """
    if created:
        # Só cria perfil se não existir
        if not hasattr(instance, 'perfil'):
            # Buscar empresa padrão
            from empresas.models import Empresa, EmpresaUsuario
            empresa_padrao = Empresa.objects.filter(ativa=True).first()
            
            # Se não existe empresa, criar uma padrão
            if not empresa_padrao:
                empresa_padrao = Empresa.objects.create(
                    razao_social="Bellagio Corretora Ltda",
                    nome_fantasia="Bellagio",
                    cnpj="00.000.000/0001-00",
                    email="admin@bellagio.com",
                    ativa=True
                )
            
            # Criar perfil
            PerfilUsuario.objects.get_or_create(
                user=instance,
                defaults={
                    'empresa': empresa_padrao,
                    'telefone': '',
                    'cargo': '',
                    'recebe_notificacoes': True
                }
            )
            
            # Criar vínculo EmpresaUsuario
            EmpresaUsuario.objects.get_or_create(
                usuario=instance,
                empresa=empresa_padrao,
                defaults={
                    'papel': 'PADRAO',
                    'ativo': True
                }
            )
            
            # Garantir que os grupos existem (atribuição explícita fica a cargo do form/admin)
            Group.objects.get_or_create(name='Administradores')
            Group.objects.get_or_create(name='Clientes / Produtor de Café')

            # Apenas superusers recebem grupo automático; demais usuários são
            # atribuídos pelo formulário de criação (UsuarioCreateForm)
            if instance.is_superuser and not instance.groups.exists():
                grupo_admin = Group.objects.get(name='Administradores')
                instance.groups.add(grupo_admin)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """
    Signal para salvar o perfil quando o usuário é atualizado
    """
    if hasattr(instance, 'perfil'):
        instance.perfil.save()