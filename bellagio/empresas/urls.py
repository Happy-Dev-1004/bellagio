from django.urls import path
from .views import (
IndexView,
EmpresaListView, EmpresaCreateView, EmpresaUpdateView, EmpresaDetailView, EmpresaDeleteView,
EmpresaUsuarioListView, EmpresaUsuarioCreateView, EmpresaUsuarioUpdateView, EmpresaUsuarioDeleteView,
CircuitBreakConfigView, circuit_break_toggle,
)


app_name = 'empresas'


urlpatterns = [
path('', IndexView.as_view(), name='index'),
path('empresas/', EmpresaListView.as_view(), name='empresa_list'),
path('empresas/nova/', EmpresaCreateView.as_view(), name='empresa_create'),
path('empresas/<uuid:pk>/editar/', EmpresaUpdateView.as_view(), name='empresa_update'),
path('empresas/<uuid:pk>/', EmpresaDetailView.as_view(), name='empresa_detail'),
path('empresas/<uuid:pk>/excluir/', EmpresaDeleteView.as_view(), name='empresa_delete'),


path('usuarios/', EmpresaUsuarioListView.as_view(), name='empresausuario_list'),
path('usuarios/novo/', EmpresaUsuarioCreateView.as_view(), name='empresausuario_create'),
path('usuarios/<uuid:pk>/editar/', EmpresaUsuarioUpdateView.as_view(), name='empresausuario_update'),
path('usuarios/<uuid:pk>/excluir/', EmpresaUsuarioDeleteView.as_view(), name='empresausuario_delete'),

path('circuit-break/', CircuitBreakConfigView.as_view(), name='circuit_break_config'),
path('circuit-break/toggle/', circuit_break_toggle, name='circuit_break_toggle'),
]