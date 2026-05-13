from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q, Count, Avg
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

from .models import CrawlerConfig, CrawlerExecucao, CrawlerAgendamento
from .crawler_forms import CrawlerConfigForm, CrawlerAgendamentoForm, CrawlerAgendamentoDirectForm
from .crawler_service import CrawlerService, CrawlerInvestingService, CrawlerBancoCentralService


def get_user_empresa(user):
    """Helper function to get empresa from user."""
    try:
        return user.perfil.empresa
    except:
        empresa_vinculo = user.empresas_vinculos.filter(ativo=True).first()
        if empresa_vinculo:
            return empresa_vinculo.empresa
        return None


@login_required
def cockpit_crawlers(request):
    """Dashboard principal dos crawlers."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
    
    # Estatísticas gerais
    total_crawlers = CrawlerConfig.objects.filter(empresa=empresa).count()
    crawlers_ativos = CrawlerConfig.objects.filter(
        empresa=empresa, 
        ativo=True, 
        status='ATIVO'
    ).count()
    
    # Execuções das últimas 24h
    ontem = timezone.now() - timedelta(days=1)
    execucoes_24h = CrawlerExecucao.objects.filter(
        crawler__empresa=empresa,
        data_inicio__gte=ontem
    )
    
    total_execucoes_24h = execucoes_24h.count()
    sucessos_24h = execucoes_24h.filter(status='SUCESSO').count()
    erros_24h = execucoes_24h.filter(status='ERRO').count()
    
    # Taxa de sucesso
    taxa_sucesso = 0
    if total_execucoes_24h > 0:
        taxa_sucesso = (sucessos_24h / total_execucoes_24h) * 100
    
    # Crawlers com status
    crawlers = CrawlerConfig.objects.filter(
        empresa=empresa
    ).annotate(
        total_execucoes=Count('execucoes'),
        execucoes_sucesso=Count('execucoes', filter=Q(execucoes__status='SUCESSO')),
        execucoes_erro=Count('execucoes', filter=Q(execucoes__status='ERRO'))
    ).order_by('tipo', 'nome')
    
    # Últimas execuções
    ultimas_execucoes = CrawlerExecucao.objects.filter(
        crawler__empresa=empresa
    ).select_related('crawler').order_by('-data_inicio')[:10]
    
    context = {
        'total_crawlers': total_crawlers,
        'crawlers_ativos': crawlers_ativos,
        'total_execucoes_24h': total_execucoes_24h,
        'sucessos_24h': sucessos_24h,
        'erros_24h': erros_24h,
        'taxa_sucesso': taxa_sucesso,
        'crawlers': crawlers,
        'ultimas_execucoes': ultimas_execucoes,
    }
    
    return render(request, 'produto/crawler_cockpit.html', context)


@login_required
def crawler_list(request):
    """Lista de configurações de crawlers."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawlers = CrawlerConfig.objects.filter(
        empresa=empresa
    ).order_by('tipo', 'nome')
    
    # Filtros
    tipo_filter = request.GET.get('tipo')
    status_filter = request.GET.get('status')
    
    if tipo_filter:
        crawlers = crawlers.filter(tipo=tipo_filter)
    if status_filter:
        crawlers = crawlers.filter(status=status_filter)
    
    paginator = Paginator(crawlers, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'tipo_filter': tipo_filter,
        'status_filter': status_filter,
        'tipos': CrawlerConfig.TIPO_CHOICES,
        'status_choices': CrawlerConfig.STATUS_CHOICES,
    }
    
    return render(request, 'produto/crawler_list.html', context)


@login_required
def crawler_create(request):
    """Criar novo crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    if request.method == 'POST':
        form = CrawlerConfigForm(request.POST)
        if form.is_valid():
            crawler = form.save(commit=False)
            crawler.empresa = empresa
            crawler.criado_por = request.user
            crawler.save()
            messages.success(request, f'Crawler "{crawler.nome}" criado com sucesso!')
            return redirect('produto:crawler_detail', pk=crawler.pk)
    else:
        form = CrawlerConfigForm()
    
    return render(request, 'produto/crawler_form.html', {
        'form': form,
        'title': 'Novo Crawler'
    })


@login_required
def crawler_detail(request, pk):
    """Detalhes do crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawler = get_object_or_404(CrawlerConfig, pk=pk, empresa=empresa)
    
    # Estatísticas
    total_execucoes = crawler.execucoes.count()
    sucessos = crawler.execucoes.filter(status='SUCESSO').count()
    erros = crawler.execucoes.filter(status='ERRO').count()
    
    taxa_sucesso = 0
    if total_execucoes > 0:
        taxa_sucesso = (sucessos / total_execucoes) * 100
    
    # Tempo médio de execução
    tempo_medio = crawler.execucoes.filter(
        tempo_execucao_ms__isnull=False
    ).aggregate(Avg('tempo_execucao_ms'))['tempo_execucao_ms__avg'] or 0
    
    # Últimas execuções — paginadas
    from django.core.paginator import Paginator
    _exec_qs = crawler.execucoes.order_by('-data_inicio')
    _paginator = Paginator(_exec_qs, 20)
    execucoes = _paginator.get_page(request.GET.get('page', 1))
    
    # Agendamentos
    agendamentos = crawler.agendamentos.filter(status='ATIVO').order_by('nome')
    
    context = {
        'crawler': crawler,
        'total_execucoes': total_execucoes,
        'sucessos': sucessos,
        'erros': erros,
        'taxa_sucesso': taxa_sucesso,
        'tempo_medio': tempo_medio,
        'execucoes': execucoes,
        'agendamentos': agendamentos,
    }
    
    return render(request, 'produto/crawler_detail.html', context)


@login_required
def crawler_edit(request, pk):
    """Editar crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawler = get_object_or_404(CrawlerConfig, pk=pk, empresa=empresa)
    
    if request.method == 'POST':
        form = CrawlerConfigForm(request.POST, instance=crawler)
        if form.is_valid():
            crawler = form.save(commit=False)
            crawler.atualizado_por = request.user
            crawler.save()
            messages.success(request, f'Crawler "{crawler.nome}" atualizado com sucesso!')
            return redirect('produto:crawler_detail', pk=crawler.pk)
    else:
        form = CrawlerConfigForm(instance=crawler)
    
    return render(request, 'produto/crawler_form.html', {
        'form': form,
        'crawler': crawler,
        'title': f'Editar {crawler.nome}'
    })


@login_required
@require_POST
def crawler_executar(request, pk):
    """Executa um crawler manualmente."""
    logger.info(f"[CRAWLER_EXECUTAR] Iniciando execução manual do crawler {pk}")
    logger.info(f"[CRAWLER_EXECUTAR] Request method: {request.method}")
    logger.info(f"[CRAWLER_EXECUTAR] Request user: {request.user}")
    logger.info(f"[CRAWLER_EXECUTAR] Request path: {request.path}")
    
    print(f"[DEBUG] === EXECUÇÃO CRAWLER {pk} ===")
    print(f"[DEBUG] Method: {request.method}")
    print(f"[DEBUG] User: {request.user}")
    print(f"[DEBUG] Path: {request.path}")
    
    empresa = get_user_empresa(request.user)
    if not empresa:
        error_msg = f"Usuário {request.user} não possui empresa vinculada"
        logger.error(f"[CRAWLER_EXECUTAR] {error_msg}")
        print(f"[DEBUG] ERRO: {error_msg}")
        return JsonResponse({'success': False, 'error': error_msg})
        
    crawler = get_object_or_404(CrawlerConfig, pk=pk, empresa=empresa)
    logger.info(f"[CRAWLER_EXECUTAR] Crawler encontrado: {crawler.nome}")
    print(f"[DEBUG] Crawler: {crawler.nome} - Ativo: {crawler.ativo} - Status: {crawler.status}")
    
    if not crawler.ativo or crawler.status != 'ATIVO':
        error_msg = f'Crawler não está ativo (Status: {crawler.get_status_display()})'
        logger.warning(f"[CRAWLER_EXECUTAR] {error_msg}")
        print(f"[DEBUG] ERRO: {error_msg}")
        return JsonResponse({
            'success': False,
            'error': error_msg
        })
    
    # CRIAR REGISTRO DE EXECUÇÃO ANTES DE INICIAR
    logger.info(f"[CRAWLER_EXECUTAR] Criando registro de execução...")
    print(f"[DEBUG] Criando registro de execução...")
    
    try:
        execucao = CrawlerExecucao.objects.create(
            crawler=crawler,
            empresa=empresa,
            criado_por=request.user,
            status='INICIADA'
        )
        logger.info(f"[CRAWLER_EXECUTAR] Registro criado: {execucao.id}")
        print(f"[DEBUG] Execução criada com ID: {execucao.id}")
        
        crawler_service = CrawlerService()
        logger.info(f"[CRAWLER_EXECUTAR] Iniciando execução...")
        print(f"[DEBUG] Iniciando execução via service...")
        
        execucao_atualizada = crawler_service.executar_crawler(crawler, execucao_existente=execucao)
        
        logger.info(f"[CRAWLER_EXECUTAR] Execução finalizada: {execucao_atualizada.status}")
        print(f"[DEBUG] Execução finalizada: {execucao_atualizada.status}")
        
        # Calcular duração
        duracao = None
        if execucao_atualizada.data_fim and execucao_atualizada.data_inicio:
            duracao_segundos = (execucao_atualizada.data_fim - execucao_atualizada.data_inicio).total_seconds()
            duracao = f"{duracao_segundos:.2f}s"
        
        result = {
            'success': True,
            'execucao_id': str(execucao_atualizada.id),
            'status': execucao_atualizada.get_status_display(),
            'duracao': duracao or "N/A",
            'valor_extraido': execucao_atualizada.valor_extraido,
        }
        
        if execucao_atualizada.status == 'ERRO':
            result['erro'] = execucao_atualizada.erro_detalhado
        
        logger.info(f"[CRAWLER_EXECUTAR] Retornando resultado: {result}")
        print(f"[DEBUG] Resultado final: {result}")
        return JsonResponse(result)
        
    except Exception as e:
        error_msg = f"Erro durante execução: {str(e)}"
        logger.error(f"[CRAWLER_EXECUTAR] {error_msg}", exc_info=True)
        print(f"[DEBUG] EXCEÇÃO: {error_msg}")
        
        import traceback
        traceback.print_exc()
        
        # Atualizar execução com erro se ela foi criada
        if 'execucao' in locals():
            execucao.status = 'ERRO'
            execucao.data_fim = timezone.now()
            execucao.erro_detalhado = str(e)
            execucao.save()
            logger.info(f"[CRAWLER_EXECUTAR] Execução {execucao.id} atualizada com erro")
            print(f"[DEBUG] Execução {execucao.id} marcada como ERRO")
        
        return JsonResponse({
            'success': False,
            'error': error_msg,
            'execucao_id': str(execucao.id) if 'execucao' in locals() else None
        })


@login_required
def crawler_execucoes(request, pk):
    """Lista de execuções de um crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawler = get_object_or_404(CrawlerConfig, pk=pk, empresa=empresa)
    
    execucoes = crawler.execucoes.order_by('-data_inicio')
    
    # Filtros
    status_filter = request.GET.get('status')
    if status_filter:
        execucoes = execucoes.filter(status=status_filter)
    
    paginator = Paginator(execucoes, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'crawler': crawler,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'status_choices': CrawlerExecucao.STATUS_CHOICES,
    }
    
    return render(request, 'produto/crawler_execucoes.html', context)


@login_required
def setup_crawlers_padrao(request):
    """Criar crawlers padrão do Investing.com ou Banco Central."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    if request.method == 'POST':
        fonte = request.POST.get('fonte', 'investing')
        try:
            if fonte == 'bcb':
                # Crawler do dólar usando API do BCB
                if not CrawlerConfig.objects.filter(
                    empresa=empresa,
                    tipo='DOLAR',
                    metodo='JSON_API'
                ).exists():
                    CrawlerBancoCentralService.criar_crawler_dolar_bcb(
                        empresa,
                        request.user
                    )
                    messages.success(request, 'Crawler do Dólar (API BCB) criado com sucesso!')
                else:
                    messages.info(request, 'Crawler da API do BCB já existe.')
            else:
                # Crawler do café (Investing.com)
                if not CrawlerConfig.objects.filter(
                    empresa=empresa,
                    tipo='BOLSA',
                    nome__icontains='investing'
                ).exists():
                    CrawlerInvestingService.criar_crawler_cafe_bolsa(
                        empresa,
                        request.user
                    )
                    messages.success(request, 'Crawler do Café Arábica criado com sucesso!')
                
                # Crawler do dólar (Investing.com)
                if not CrawlerConfig.objects.filter(
                    empresa=empresa,
                    tipo='DOLAR',
                    nome__icontains='investing'
                ).exists():
                    CrawlerInvestingService.criar_crawler_dolar(
                        empresa,
                        request.user
                    )
                    messages.success(request, 'Crawler do USD/BRL criado com sucesso!')
            
            return redirect('produto:crawler_list')
            
        except Exception as e:
            messages.error(request, f'Erro ao criar crawlers: {str(e)}')
    
    return render(request, 'produto/setup_crawlers.html')


# Views de Agendamento
@login_required
def agendamento_list(request):
    """Lista de agendamentos."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
    
    agendamentos = CrawlerAgendamento.objects.filter(
        crawler__empresa=empresa
    ).select_related('crawler').order_by('nome')
    
    # Aplicar filtros
    status_filter = request.GET.get('status')
    tipo_filter = request.GET.get('tipo')
    search_filter = request.GET.get('search')
    
    if status_filter:
        agendamentos = agendamentos.filter(status=status_filter)
    
    if tipo_filter:
        agendamentos = agendamentos.filter(crawler__tipo=tipo_filter)
    
    if search_filter:
        agendamentos = agendamentos.filter(
            Q(nome__icontains=search_filter) |
            Q(descricao__icontains=search_filter) |
            Q(crawler__nome__icontains=search_filter)
        )
    
    # Paginação
    paginator = Paginator(agendamentos, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'agendamentos': page_obj,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'status_filter': status_filter,
        'tipo_filter': tipo_filter,
        'search_filter': search_filter,
    }
    
    return render(request, 'produto/agendamento_list.html', context)


@login_required
def agendamento_create_direct(request):
    """Criar agendamento selecionando o crawler no formulário."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
    
    # Buscar crawlers ativos da empresa
    crawlers = CrawlerConfig.objects.filter(
        empresa=empresa, 
        ativo=True, 
        status='ATIVO'
    ).order_by('tipo', 'nome')
    
    if not crawlers.exists():
        messages.error(request, 'Não há crawlers ativos para criar agendamentos. Crie um crawler primeiro.')
        return redirect('produto:crawler_list')
    
    if request.method == 'POST':
        form = CrawlerAgendamentoDirectForm(request.POST, crawlers_queryset=crawlers)
        if form.is_valid():
            agendamento = form.save(commit=False)
            agendamento.empresa = empresa
            agendamento.criado_por = request.user
            agendamento.save()
            messages.success(request, f'Agendamento "{agendamento.nome}" criado com sucesso!')
            return redirect('produto:agendamento_list')
    else:
        form = CrawlerAgendamentoDirectForm(crawlers_queryset=crawlers)
    
    return render(request, 'produto/agendamento_form_direct.html', {
        'form': form,
        'crawlers': crawlers,
        'title': 'Novo Agendamento'
    })


@login_required
def agendamento_create(request, crawler_pk):
    """Criar agendamento para um crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawler = get_object_or_404(CrawlerConfig, pk=crawler_pk, empresa=empresa)
    
    if request.method == 'POST':
        form = CrawlerAgendamentoForm(request.POST)
        if form.is_valid():
            agendamento = form.save(commit=False)
            agendamento.crawler = crawler
            agendamento.empresa = empresa
            agendamento.criado_por = request.user
            agendamento.save()
            messages.success(request, f'Agendamento "{agendamento.nome}" criado com sucesso!')
            return redirect('produto:crawler_detail', pk=crawler.pk)
    else:
        form = CrawlerAgendamentoForm(initial={'crawler': crawler})
    
    return render(request, 'produto/agendamento_form.html', {
        'form': form,
        'crawler': crawler,
        'title': f'Novo Agendamento - {crawler.nome}'
    })


@login_required
def crawler_delete(request, pk):
    """Deletar crawler."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    crawler = get_object_or_404(CrawlerConfig, pk=pk, empresa=empresa)
    
    if request.method == 'POST':
        nome_crawler = crawler.nome
        crawler.delete()
        messages.success(request, f'Crawler "{nome_crawler}" excluído com sucesso!')
        return redirect('produto:crawler_list')
    
    return render(request, 'produto/crawler_confirm_delete.html', {'crawler': crawler})


@login_required
@require_POST  
def agendamento_cancel(request, pk):
    """Cancelar um agendamento."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        messages.error(request, 'Usuário não possui empresa vinculada.')
        return redirect('empresas:empresa_list')
        
    agendamento = get_object_or_404(CrawlerAgendamento, pk=pk, crawler__empresa=empresa)
    
    agendamento.status = 'CANCELADO'
    agendamento.atualizado_por = request.user
    agendamento.save()

    messages.success(request, f'Agendamento "{agendamento.nome}" cancelado com sucesso!')
    return redirect('produto:agendamento_list')


@login_required
@require_POST
def agendamento_delete(request, pk):
    """Excluir definitivamente um agendamento e a PeriodicTask correspondente."""
    empresa = get_user_empresa(request.user)
    if not empresa:
        return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada.'}, status=403)

    agendamento = get_object_or_404(CrawlerAgendamento, pk=pk, crawler__empresa=empresa)
    nome = agendamento.nome
    crawler_id = agendamento.crawler_id

    try:
        from django_celery_beat.models import PeriodicTask
        task_name = f'crawler-{crawler_id}-{agendamento.pk}'
        PeriodicTask.objects.filter(name=task_name).delete()
    except ImportError:
        pass
    except Exception:
        logger.exception('Falha ao remover PeriodicTask de %s', agendamento.pk)

    agendamento.delete()
    messages.success(request, f'Agendamento "{nome}" excluído com sucesso!')
    return JsonResponse({'success': True, 'message': f'Agendamento "{nome}" excluído'})