from django.db.models.signals import pre_save
from django.dispatch import receiver
from .middleware import get_current_user, get_current_empresa
from .models import EmpresaBaseModel, AuditMixin


@receiver(pre_save)
def fill_audit_and_empresa(sender, instance, **kwargs):
    # só atua em modelos do nosso domínio multi-tenant/auditoria
    if not isinstance(instance, (EmpresaBaseModel, AuditMixin)):
        return

    print(f"Signal executado para {sender.__name__}: {instance}")
    
    user = get_current_user()
    print(f"Usuário atual: {user}")

    if hasattr(instance, 'updated_by'):
        instance.updated_by = user
    if hasattr(instance, 'created_by') and not instance.pk:
        instance.created_by = user

    # Se for multi-tenant e não setaram empresa, usa a corrente
    if isinstance(instance, EmpresaBaseModel) and not instance.empresa_id:
        emp = get_current_empresa()
        print(f"Empresa atual do middleware: {emp}")
        if emp:
            instance.empresa = emp
            print(f"Empresa definida pelo signal: {emp}")
        else:
            print("Nenhuma empresa encontrada no middleware!")