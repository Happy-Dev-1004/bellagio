from django.urls import path, include
from django.views.generic import RedirectView
from django.conf import settings
from django.conf.urls.static import static

# Handlers para páginas de erro personalizadas
handler404 = 'corretora.error_views.handler404'
handler500 = 'corretora.error_views.handler500'

urlpatterns = [
    path("admin/", RedirectView.as_view(pattern_name="usuarios:login", permanent=False)),
    path("empresas/", include(("empresas.urls", "empresas"), namespace="empresas")),
    path("", RedirectView.as_view(pattern_name="empresas:index", permanent=False)),  
    path("usuarios/", include(("usuarios.urls", "usuarios"), namespace="usuarios")),
    path("clientes/", include(("clientes.urls", "clientes"), namespace="clientes")),
    path("produto/", include(("produto.urls", "produto"), namespace="produto")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
