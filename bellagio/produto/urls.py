from django.urls import path
from . import views
from . import crawler_views

app_name = 'produto'

urlpatterns = [
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    
    # Armazéns
    path('armazens/', views.armazem_list, name='armazem_list'),
    path('armazens/criar/', views.armazem_form, name='armazem_create'),
    path('armazens/<uuid:pk>/editar/', views.armazem_form, name='armazem_edit'),
    path('armazens/<uuid:pk>/deletar/', views.armazem_delete, name='armazem_delete'),
    
    # Cotação Dólar URLs
    path('cotacoes-dolar/', views.cotacao_dolar_list, name='cotacao_dolar_list'),
    path('cotacoes-dolar/criar/', views.cotacao_dolar_form, name='cotacao_dolar_create'),
    path('cotacoes-dolar/<uuid:pk>/editar/', views.cotacao_dolar_form, name='cotacao_dolar_edit'),
    path('cotacoes-dolar/<uuid:pk>/deletar/', views.cotacao_dolar_delete, name='cotacao_dolar_delete'),
    
    # Cotação Bolsa URLs
    path('cotacoes-bolsa/', views.cotacao_bolsa_list, name='cotacao_bolsa_list'),
    path('cotacoes-bolsa/criar/', views.cotacao_bolsa_form, name='cotacao_bolsa_create'),
    path('cotacoes-bolsa/<uuid:pk>/editar/', views.cotacao_bolsa_form, name='cotacao_bolsa_edit'),
    path('cotacoes-bolsa/<uuid:pk>/deletar/', views.cotacao_bolsa_delete, name='cotacao_bolsa_delete'),
    
    # Tipo Café URLs
    path('tipos-cafe/', views.tipo_cafe_list, name='tipo_cafe_list'),
    path('tipos-cafe/criar/', views.tipo_cafe_form, name='tipo_cafe_create'),
    path('tipos-cafe/<uuid:pk>/editar/', views.tipo_cafe_form, name='tipo_cafe_edit'),
    path('tipos-cafe/<uuid:pk>/deletar/', views.tipo_cafe_delete, name='tipo_cafe_delete'),
    
    # Qualidade Café URLs
    path('qualidades-cafe/', views.qualidade_cafe_list, name='qualidade_cafe_list'),
    path('qualidades-cafe/criar/', views.qualidade_cafe_form, name='qualidade_cafe_create'),
    path('qualidades-cafe/<uuid:pk>/editar/', views.qualidade_cafe_form, name='qualidade_cafe_edit'),
    path('qualidades-cafe/<uuid:pk>/deletar/', views.qualidade_cafe_delete, name='qualidade_cafe_delete'),
    
    # Diferenciais e Templates — CRUDs removidos na Fase 4. Campos absorvidos
    # em QualidadeCafe; cadastro passa para a tela consolidada de qualidade.

    # Regras de Preço
    path('regras-preco/', views.regra_preco_list, name='regra_preco_list'),
    path('regras-preco/criar/', views.regra_preco_form, name='regra_preco_create'),
    path('regras-preco/<uuid:pk>/editar/', views.regra_preco_form, name='regra_preco_edit'),
    path('regras-preco/<uuid:pk>/excluir/', views.regra_preco_delete, name='regra_preco_delete'),
    
    # Entrada Café URLs
    path('entradas/', views.entrada_cafe_list, name='entrada_cafe_list'),
    path('entradas/criar/', views.entrada_cafe_form, name='entrada_cafe_create'),
    path('entradas/<uuid:pk>/', views.entrada_cafe_detail, name='entrada_cafe_detail'),
    path('entradas/<uuid:pk>/editar/', views.entrada_cafe_form, name='entrada_cafe_edit'),
    path('entradas/<uuid:pk>/deletar/', views.entrada_cafe_delete, name='entrada_cafe_delete'),
    
    # Item Entrada URLs
    path('itens-entrada/', views.item_entrada_list, name='item_entrada_list'),
    path('itens-entrada/criar/', views.item_entrada_form, name='item_entrada_create'),
    path('itens-entrada/<uuid:pk>/editar/', views.item_entrada_form, name='item_entrada_edit'),
    path('itens-entrada/<uuid:pk>/deletar/', views.item_entrada_delete, name='item_entrada_delete'),
    
    # Classificação Café URLs
    path('classificacoes/', views.classificacao_cafe_list, name='classificacao_cafe_list'),
    path('classificacoes/criar/', views.classificacao_cafe_form, name='classificacao_cafe_create'),
    path('classificacoes/<uuid:pk>/editar/', views.classificacao_cafe_form, name='classificacao_cafe_edit'),
    path('classificacoes/<uuid:pk>/deletar/', views.classificacao_cafe_delete, name='classificacao_cafe_delete'),
    
    # Simulação Preço URLs
    path('simulacoes/', views.simulacao_preco_list, name='simulacao_preco_list'),
    path('simulacoes/criar/', views.simulacao_preco_form, name='simulacao_preco_create'),
    path('simulacoes/comparativa/', views.simulacao_comparativa, name='simulacao_comparativa'),
    path('simulacoes/<uuid:pk>/', views.simulacao_preco_detail, name='simulacao_preco_detail'),
    path('simulacoes/<uuid:pk>/editar/', views.simulacao_preco_form, name='simulacao_preco_edit'),
    path('simulacoes/<uuid:pk>/deletar/', views.simulacao_preco_delete, name='simulacao_preco_delete'),
    
    # AJAX URLs
    path('ajax/calcular-simulacao/', views.calcular_simulacao_ajax, name='calcular_simulacao_ajax'),
    path('ajax/buscar-ultimas-cotacoes/', views.buscar_ultimas_cotacoes_ajax, name='buscar_ultimas_cotacoes_ajax'),
    
    # Scheduler URLs - Unificado
    path('scheduler/', views.scheduler_unified, name='scheduler_dashboard'),
    path('scheduler/status/', views.scheduler_unified, name='scheduler_status'),
    path('scheduler/restart/', views.scheduler_restart, name='scheduler_restart'),
    path('scheduler/emergency/', views.scheduler_emergency_execute, name='scheduler_emergency'),
    path('scheduler/recover/', views.scheduler_recover, name='scheduler_recover'),
    path('scheduler/fix/', views.scheduler_fix, name='scheduler_fix'),
    path('scheduler/execute/', views.scheduler_execute_pending, name='scheduler_execute_pending'),
    path('scheduler/pause/<uuid:pk>/', views.scheduler_pause, name='scheduler_pause'),
    path('scheduler/resume/<uuid:pk>/', views.scheduler_resume, name='scheduler_resume'),
    path('scheduler/circuit-breaker/<uuid:pk>/reset/', views.circuit_breaker_reset, name='circuit_breaker_reset'),
    path('scheduler/circuit-breaker/reset-all/', views.circuit_breaker_reset_all, name='circuit_breaker_reset_all'),
    
    # Crawler URLs
    path('crawlers/', crawler_views.cockpit_crawlers, name='crawler_cockpit'),
    path('crawlers/lista/', crawler_views.crawler_list, name='crawler_list'),
    path('crawlers/criar/', crawler_views.crawler_create, name='crawler_create'),
    path('crawlers/<uuid:pk>/editar/', crawler_views.crawler_edit, name='crawler_edit'),
    path('crawlers/<uuid:pk>/detalhes/', crawler_views.crawler_detail, name='crawler_detail'),
    path('crawlers/<uuid:pk>/execucoes/', crawler_views.crawler_execucoes, name='crawler_execucoes'),
    path('crawlers/<uuid:pk>/deletar/', crawler_views.crawler_delete, name='crawler_delete'),
    path('crawlers/<uuid:pk>/executar/', crawler_views.crawler_executar, name='executar_crawler'),
    path('crawlers/setup-padrao/', crawler_views.setup_crawlers_padrao, name='setup_crawlers_padrao'),
    path('agendamentos/', crawler_views.agendamento_list, name='agendamento_list'),
    path('agendamentos/criar/', crawler_views.agendamento_create_direct, name='agendamento_create_direct'),
    path('agendamentos/<uuid:pk>/cancelar/', crawler_views.agendamento_cancel, name='agendamento_cancel'),
    path('agendamentos/<uuid:pk>/deletar/', crawler_views.agendamento_delete, name='agendamento_delete'),
    path('crawlers/<uuid:crawler_pk>/agendamentos/criar/', crawler_views.agendamento_create, name='agendamento_create'),
    
    # Notícias do Café URLs
    path('noticias-cafe/', views.noticia_cafe_list, name='noticia_cafe_list'),
    path('noticias-cafe/<uuid:pk>/', views.noticia_cafe_detail, name='noticia_cafe_detail'),
    path('noticias-cafe/executar-crawler/', views.executar_crawler_noticias, name='executar_crawler_noticias'),

    # Boletins da Bellagio
    path('boletins/', views.boletim_list, name='boletim_list'),
    path('boletins/novo/', views.boletim_form, name='boletim_create'),
    path('boletins/<uuid:pk>/editar/', views.boletim_form, name='boletim_update'),
    path('boletins/<uuid:pk>/excluir/', views.boletim_delete, name='boletim_delete'),
    
    # Aliases para compatibilidade
    path('recebimentos/', views.entrada_cafe_list, name='recebimento_list'),
    path('recebimentos/criar/', views.entrada_cafe_form, name='recebimento_create'),
    path('recebimentos/<uuid:pk>/editar/', views.entrada_cafe_form, name='recebimento_edit'),
    path('lotes/', views.item_entrada_list, name='lote_list'),
    path('lotes/criar/', views.item_entrada_form, name='lote_create'),
    path('lotes/<uuid:pk>/editar/', views.item_entrada_form, name='lote_edit'),
]