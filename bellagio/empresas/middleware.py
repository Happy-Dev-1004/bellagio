from threading import local
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth import get_user_model

_state = local()

# GETTERS/SETTERS threadlocal

def set_current_user(user):
    _state.user = user

def get_current_user():
    return getattr(_state, 'user', None)

def set_current_empresa(empresa):
    _state.empresa = empresa

def get_current_empresa():
    return getattr(_state, 'empresa', None)

def get_empresa_from_request(request):
    """Helper function to get empresa from request - uses current empresa from middleware"""
    return get_current_empresa()

class AuditoriaMiddleware(MiddlewareMixin):
    """Guarda user e empresa corrente no threadlocal para auditoria e multi-tenant."""
    def process_request(self, request):
        set_current_user(request.user if request.user.is_authenticated else None)

        empresa = None
        emp_id = None
        if request.user.is_authenticated:
            emp_id = request.session.get('empresa_id')
        if emp_id:
            from .models import Empresa  # import aqui
            try:
                empresa = Empresa.objects.get(pk=emp_id, ativa=True)
            except Empresa.DoesNotExist:
                empresa = None
        if empresa is None and request.user.is_authenticated:
            # Primeiro, tentar pelo PerfilUsuario
            if hasattr(request.user, 'perfil'):
                empresa = request.user.perfil.empresa
            
            # Se não encontrou, tentar pelo EmpresaUsuario  
            if not empresa:
                from .models import EmpresaUsuario  # import aqui
                vinc = (EmpresaUsuario.objects
                    .filter(usuario=request.user, ativo=True, empresa__ativa=True)
                    .select_related('empresa')
                    .first())
                empresa = vinc.empresa if vinc else None
        set_current_empresa(empresa)

    def process_response(self, request, response):
        set_current_user(None)
        set_current_empresa(None)
        return response