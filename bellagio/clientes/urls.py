from django.urls import path
from . import views

app_name = 'clientes'

urlpatterns = [
    # Lista e busca
    path('', views.ClienteListView.as_view(), name='list'),
    
    # Detalhes
    path('<uuid:pk>/', views.ClienteDetailView.as_view(), name='detail'),
    
    # CRUD
    path('novo/', views.cliente_create, name='create'),
    path('<uuid:pk>/editar/', views.cliente_update, name='update'),
    path('<uuid:pk>/excluir/', views.cliente_delete, name='delete'),
    
    # Gestão de usuários
    path('<uuid:pk>/criar-usuario/', views.cliente_create_user, name='create_user'),
    
    # Portal do Produtor
    path('produtor/', views.ProdutorDashboardView.as_view(), name='produtor_dashboard'),
    path('produtor/perfil/', views.perfil_produtor, name='perfil_produtor'),
    path('produtor/perfil/editar/', views.editar_perfil_produtor, name='editar_perfil_produtor'),
    path('produtor/lotes/<uuid:lote_id>/simular/', views.produtor_simular_lote, name='produtor_simular_lote'),
    
    # Admin Dashboard - Visualizar como Produtor
    path('admin/dashboard-produtor/', views.AdminProdutorDashboardView.as_view(), name='admin_produtor_dashboard'),
    path('admin/dashboard-produtor/<uuid:cliente_id>/', views.AdminProdutorDashboardView.as_view(), name='admin_produtor_dashboard_cliente'),
    
    # AJAX - Nova endpoint para evolução de cotação
    path('ajax/evolucao-cotacao-lotes/', views.ajax_evolucao_cotacao_lotes, name='ajax_evolucao_cotacao_lotes'),
    path('ajax/grafico-evolucao/', views.ajax_evolucao_cotacao_lotes, name='ajax_grafico_evolucao'),
    path('ajax/oscilacao-saca-30min/', views.ajax_oscilacao_saca_30min, name='ajax_oscilacao_saca_30min'),
    path('ajax/oscilacao-saca-1h/', views.ajax_oscilacao_saca_1h, name='ajax_oscilacao_saca_1h'),
    path('ajax/oscilacao-saca-diario/', views.ajax_oscilacao_saca_diario, name='ajax_oscilacao_saca_diario'),
    path('ajax/precos-lotes/', views.ajax_precos_lotes_produtor, name='ajax_precos_lotes_produtor'),
    path('ajax/simular-preco/', views.ajax_simular_preco_produtor, name='ajax_simular_preco_produtor'),
    path('ajax/simular-preco/salvar/', views.ajax_salvar_simulacao_produtor, name='ajax_salvar_simulacao_produtor'),
    path('ajax/search-users/', views.ajax_search_users, name='ajax_search_users'),
    path('ajax/buscar-cep/', views.ajax_buscar_cep, name='ajax_buscar_cep'),
    path('ajax/cotacoes-atuais/', views.ajax_cotacoes_atuais, name='ajax_cotacoes_atuais'),
    path('ajax/cafe-futuros/', views.ajax_cafe_futuros, name='ajax_cafe_futuros'),
    path('ajax/cafe-futuros/publico/', views.ajax_cafe_futuros_publico, name='ajax_cafe_futuros_publico'),
    path('ajax/cafe-noticias/', views.ajax_cafe_noticias, name='ajax_cafe_noticias'),
    
    # AJAX - Admin endpoints
    path('ajax/admin/evolucao-cotacao-lotes/<uuid:cliente_id>/', views.ajax_admin_evolucao_cotacao_lotes, name='ajax_admin_evolucao_cotacao_lotes'),
    path('ajax/admin/oscilacao-saca/<uuid:cliente_id>/', views.ajax_admin_oscilacao_saca, name='ajax_admin_oscilacao_saca'),
    path('ajax/admin/oscilacao-saca-30min/<uuid:cliente_id>/', views.ajax_admin_oscilacao_saca_30min, name='ajax_admin_oscilacao_saca_30min'),
    path('ajax/admin/oscilacao-saca-1h/<uuid:cliente_id>/', views.ajax_admin_oscilacao_saca_1h, name='ajax_admin_oscilacao_saca_1h'),
    path('ajax/admin/cotacoes-atuais/', views.ajax_cotacoes_atuais, name='ajax_admin_cotacoes_atuais'),
]