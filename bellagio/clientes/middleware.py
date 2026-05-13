from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages


class ProdutorRedirectMiddleware:
    """
    Middleware para redirecionar produtores de café para sua área específica
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # URLs que não devem sofrer redirect
        exempt_urls = [
            '/clientes/produtor/',
            '/clientes/ajax/',
            '/usuarios/logout/',
            '/usuarios/login/',
            '/usuarios/perfil/',
            '/usuarios/password/',
            '/admin/',
            '/ajax/',
            '/static/',
            '/media/',
        ]
        
        # Verificar se é uma requisição AJAX
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return self.get_response(request)
        
        # Verificar se a URL atual deve ser ignorada
        current_path = request.path
        if any(current_path.startswith(url) for url in exempt_urls):
            return self.get_response(request)
        
        # Verificar se o usuário está autenticado e é produtor (mas não superuser
        # nem administrador). Usuários no grupo Administradores têm acesso total
        # mesmo se estiverem também no grupo Clientes / Produtor de Café.
        if (request.user.is_authenticated and
            not request.user.is_superuser and
            not request.user.groups.filter(name='Administradores').exists() and
            request.user.groups.filter(name='Clientes / Produtor de Café').exists()):

            # Se não está na área do produtor, redirecionar
            if not current_path.startswith('/clientes/produtor/'):
                return redirect('clientes:produtor_dashboard')
        
        return self.get_response(request)