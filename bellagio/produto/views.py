from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
from decimal import Decimal
import json

from .models import (
    CotacaoDolar, CotacaoBolsa, TipoCafe, QualidadeCafe, EntradaCafe, ItemEntradaCafe,
    ClassificacaoCafe, SimulacaoPreco, Armazem, NoticiaCafe,
    CrawlerAgendamento, CrawlerExecucao, RegraPrecoQualidade, BoletimBellagio
)
from .forms import (
    CotacaoDolarForm, CotacaoBolsaForm, TipoCafeForm, QualidadeCafeForm, EntradaCafeForm,
    ItemEntradaCafeForm, ClassificacaoCafeForm, SimulacaoPrecoForm, ArmazemForm, RegraPrecoQualidadeForm,
    BoletimBellagioForm
)
from .scheduler_service import SchedulerService
from .scheduler_thread import ensure_scheduler_running, is_scheduler_active, get_global_scheduler
from empresas.middleware import get_current_empresa


def get_empresa_filter(user):
    """Retorna filtro de empresa baseado no usuário."""
    if hasattr(user, 'empresa'):
        return {'empresa': user.empresa}
    empresa = get_current_empresa()
    if empresa:
        return {'empresa': empresa}
    return {}


@login_required
def dashboard(request):
    """Dashboard principal do sistema."""
    empresa_filter = get_empresa_filter(request.user)
    
    context = {
        'total_entradas': EntradaCafe.objects.filter(**empresa_filter).count(),
        'total_itens': ItemEntradaCafe.objects.filter(**empresa_filter).count(),
        'total_classificacoes': ClassificacaoCafe.objects.filter(**empresa_filter).count(),
        'total_simulacoes': SimulacaoPreco.objects.filter(**empresa_filter).count(),
        'ultimas_entradas': EntradaCafe.objects.filter(**empresa_filter).order_by('-criado_em')[:5],
        'ultimas_simulacoes': SimulacaoPreco.objects.filter(**empresa_filter).order_by('-criado_em')[:5],
    }
    return render(request, 'produto/dashboard.html', context)


@login_required
def admin_dashboard(request):
    """Dashboard administrativo moderno com storytelling dos dados."""
    # Verificar se é admin
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        return redirect('usuarios:perfil')
    
    empresa_filter = get_empresa_filter(request.user)
    
    # Dados para storytelling
    from django.db.models import Sum, Avg, Count
    from django.utils import timezone
    from datetime import timedelta
    
    hoje = timezone.now().date()
    mes_passado = hoje - timedelta(days=30)
    semana_passada = hoje - timedelta(days=7)
    
    # Métricas principais
    total_entradas = EntradaCafe.objects.filter(**empresa_filter).count()
    total_sacas = ItemEntradaCafe.objects.filter(**empresa_filter).aggregate(
        total=Sum('quantidade_sacas'))['total'] or 0
    total_peso = ItemEntradaCafe.objects.filter(**empresa_filter).aggregate(
        total=Sum('peso_total_kg'))['total'] or 0
    
    # Tendências (últimos 30 dias)
    entradas_mes = EntradaCafe.objects.filter(
        data_entrada__gte=mes_passado, **empresa_filter).count()
    entradas_semana = EntradaCafe.objects.filter(
        data_entrada__gte=semana_passada, **empresa_filter).count()
    
    # Cotações atuais
    ultima_cotacao_dolar = CotacaoDolar.objects.filter(**empresa_filter).first()
    ultima_cotacao_bolsa = CotacaoBolsa.objects.filter(**empresa_filter).first()
    
    # Classificações por bebida (via M2M bebidas_tipos)
    classificacoes_bebida = ClassificacaoCafe.objects.filter(**empresa_filter).values(
        'bebidas_tipos__codigo'
    ).annotate(count=Count('id')).order_by('-count')
    
    # Últimas notícias
    ultimas_noticias = NoticiaCafe.objects.filter(**empresa_filter).order_by('-data_publicacao')[:5]
    
    # Dados para gráficos
    cotacoes_dolar_grafico = list(CotacaoDolar.objects.filter(
        **empresa_filter
    ).order_by('-data_hora')[:30].values('data_hora', 'valor'))
    
    cotacoes_bolsa_grafico = list(CotacaoBolsa.objects.filter(
        **empresa_filter
    ).order_by('-data_hora')[:30].values('data_hora', 'valor'))
    
    # Entradas por mês (últimos 6 meses)
    from django.db.models.functions import TruncMonth
    entradas_por_mes = EntradaCafe.objects.filter(
        data_entrada__gte=hoje - timedelta(days=180),
        **empresa_filter
    ).annotate(
        mes=TruncMonth('data_entrada')
    ).values('mes').annotate(
        count=Count('id'),
        total_sacas=Sum('itens__quantidade_sacas')
    ).order_by('mes')
    
    context = {
        # Métricas principais
        'total_entradas': total_entradas,
        'total_sacas': f"{total_sacas:,.0f}",
        'total_peso': f"{total_peso / 1000:,.1f}",
        'total_classificacoes': ClassificacaoCafe.objects.filter(**empresa_filter).count(),
        
        # Tendências
        'entradas_mes': entradas_mes,
        'entradas_semana': entradas_semana,
        'variacao_semanal': ((entradas_semana * 4 - entradas_mes) / max(entradas_mes, 1)) * 100 if entradas_mes > 0 else 0,
        
        # Cotações
        'cotacao_dolar': ultima_cotacao_dolar,
        'cotacao_bolsa': ultima_cotacao_bolsa,
        
        # Classificações
        'classificacoes_bebida': classificacoes_bebida,
        
        # Notícias
        'ultimas_noticias': ultimas_noticias,
        
        # Dados para gráficos (JSON)
        'cotacoes_dolar_json': json.dumps([
            {
                'date': item['data_hora'].strftime('%Y-%m-%d %H:%M'),
                'value': float(item['valor'])
            } for item in reversed(cotacoes_dolar_grafico)
        ]),
        
        'cotacoes_bolsa_json': json.dumps([
            {
                'date': item['data_hora'].strftime('%Y-%m-%d %H:%M'),
                'value': float(item['valor'])
            } for item in reversed(cotacoes_bolsa_grafico)
        ]),
        
        'entradas_mes_json': json.dumps([
            {
                'month': item['mes'].strftime('%b %Y'),
                'entradas': item['count'],
                'sacas': float(item['total_sacas'] or 0)
            } for item in entradas_por_mes
        ]),
        
        # Listas recentes
        'ultimas_entradas': EntradaCafe.objects.filter(**empresa_filter).order_by('-criado_em')[:5],
        'ultimas_simulacoes': SimulacaoPreco.objects.filter(**empresa_filter).order_by('-criado_em')[:5],

        # Circuit Break (controle de aceitação de propostas)
        'empresa_atual': get_current_empresa(),
    }

    return render(request, 'produto/admin_dashboard.html', context)


# =============== Views para Cotações ===============
@login_required
def cotacao_dolar_list(request):
    empresa_filter = get_empresa_filter(request.user)
    cotacoes = CotacaoDolar.objects.filter(**empresa_filter).order_by('-data_hora')
    
    paginator = Paginator(cotacoes, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/cotacao_dolar_list.html', {'page_obj': page_obj})


@login_required
def cotacao_dolar_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        cotacao = get_object_or_404(CotacaoDolar, pk=pk, **empresa_filter)
    else:
        cotacao = None
    
    if request.method == 'POST':
        form = CotacaoDolarForm(request.POST, instance=cotacao)
        if form.is_valid():
            novo_valor = form.cleaned_data['valor']
            nova_data_hora = form.cleaned_data['data_hora']
            
            # Buscar o último registro da empresa
            ultima_cotacao = CotacaoDolar.objects.filter(**empresa_filter).order_by('-data_hora').first()
            
            # Se não estamos editando um registro específico
            if not pk:
                # Se existe um último registro e o valor é igual, não fazer nada
                from decimal import Decimal, ROUND_HALF_UP
                valor_pad = novo_valor.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
                if ultima_cotacao and ultima_cotacao.valor == valor_pad:
                    messages.info(request, 'Sem alteração: último valor do dólar é igual. Nenhum registro criado.')
                    return redirect('produto:cotacao_dolar_list')
            
            # Criar novo registro ou salvar edição
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            
            messages.success(request, 'Cotação do dólar salva com sucesso!')
            return redirect('produto:cotacao_dolar_list')
    else:
        form = CotacaoDolarForm(instance=cotacao)
    
    return render(request, 'produto/cotacao_dolar_form.html', {
        'form': form, 'object': cotacao
    })


@login_required
def cotacao_bolsa_list(request):
    empresa_filter = get_empresa_filter(request.user)
    cotacoes = CotacaoBolsa.objects.filter(**empresa_filter).order_by('-data_hora')
    
    paginator = Paginator(cotacoes, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/cotacao_bolsa_list.html', {'page_obj': page_obj})


@login_required
def cotacao_bolsa_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        cotacao = get_object_or_404(CotacaoBolsa, pk=pk, **empresa_filter)
    else:
        cotacao = None
    
    if request.method == 'POST':
        form = CotacaoBolsaForm(request.POST, instance=cotacao)
        if form.is_valid():
            novo_valor = form.cleaned_data['valor']
            nova_data_hora = form.cleaned_data['data_hora']
            
            # Buscar o último registro da empresa
            ultima_cotacao = CotacaoBolsa.objects.filter(**empresa_filter).order_by('-data_hora').first()
            
            # Se não estamos editando um registro específico
            if not pk:
                # Se existe um último registro e o valor é igual, não fazer nada
                from decimal import Decimal, ROUND_HALF_UP
                valor_pad = novo_valor.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                if ultima_cotacao and ultima_cotacao.valor == valor_pad:
                    messages.info(request, 'Sem alteração: último valor da bolsa é igual. Nenhum registro criado.')
                    return redirect('produto:cotacao_bolsa_list')
            
            # Criar novo registro ou salvar edição
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            
            messages.success(request, 'Cotação da bolsa salva com sucesso!')
            return redirect('produto:cotacao_bolsa_list')
    else:
        form = CotacaoBolsaForm(instance=cotacao)
    
    return render(request, 'produto/cotacao_bolsa_form.html', {
        'form': form, 'object': cotacao
    })


# =============== Views para Tipos de Café ===============
@login_required
def tipo_cafe_list(request):
    empresa_filter = get_empresa_filter(request.user)
    tipos = TipoCafe.objects.filter(**empresa_filter).order_by('codigo')
    
    paginator = Paginator(tipos, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/tipo_cafe_list.html', {'page_obj': page_obj})


@login_required
def tipo_cafe_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        tipo = get_object_or_404(TipoCafe, pk=pk, **empresa_filter)
    else:
        tipo = None
    
    if request.method == 'POST':
        form = TipoCafeForm(request.POST, instance=tipo)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            
            messages.success(request, 'Tipo de café salvo com sucesso!')
            return redirect('produto:tipo_cafe_list')
    else:
        form = TipoCafeForm(instance=tipo)
    
    return render(request, 'produto/tipo_cafe_form.html', {
        'form': form, 'object': tipo
    })


@login_required
def tipo_cafe_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    tipo = get_object_or_404(TipoCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        tipo.delete()
        messages.success(request, 'Tipo de café excluído com sucesso!')
        return redirect('produto:tipo_cafe_list')
    
    return render(request, 'produto/tipo_cafe_confirm_delete.html', {'object': tipo})


# =============== Views para Qualidade de Café ===============
@login_required
def qualidade_cafe_list(request):
    empresa_filter = get_empresa_filter(request.user)
    qualidades = QualidadeCafe.objects.filter(**empresa_filter).order_by('codigo')
    
    paginator = Paginator(qualidades, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/qualidade_cafe_list.html', {'page_obj': page_obj})


@login_required
def qualidade_cafe_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        qualidade = get_object_or_404(QualidadeCafe, pk=pk, **empresa_filter)
    else:
        qualidade = None
    
    if request.method == 'POST':
        form = QualidadeCafeForm(request.POST, instance=qualidade, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()

            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user

            try:
                obj.save()
                form.save_m2m()  # bebidas_padrao M2M
                messages.success(request, 'Qualidade de café salva com sucesso!')
                return redirect('produto:qualidade_cafe_list')
            except IntegrityError:
                messages.error(request, f'Já existe uma qualidade com o código "{obj.codigo}" para esta empresa. Por favor, escolha outro código.')
    else:
        form = QualidadeCafeForm(instance=qualidade, user=request.user)
    
    return render(request, 'produto/qualidade_cafe_form.html', {
        'form': form, 'object': qualidade
    })


@login_required
def qualidade_cafe_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    qualidade = get_object_or_404(QualidadeCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        qualidade.delete()
        messages.success(request, 'Qualidade de café excluída com sucesso!')
        return redirect('produto:qualidade_cafe_list')
    
    return render(request, 'produto/qualidade_cafe_confirm_delete.html', {'object': qualidade})


# Views de DiferencialQualidade e TemplateQualidadeCafe removidas na Fase 4.
# Os campos foram absorvidos em QualidadeCafe. Cadastro passa para a tela
# consolidada de qualidade (Fase 5).


# =============== Views de Regra de Preço ===============
@login_required
def regra_preco_list(request):
    empresa_filter = get_empresa_filter(request.user)
    regras = RegraPrecoQualidade.objects.filter(**empresa_filter).select_related('qualidade').prefetch_related('bebidas_aplicaveis')
    
    # Filtros
    search = request.GET.get('search', '')
    qualidade_id = request.GET.get('qualidade', '')
    modo = request.GET.get('modo', '')
    status = request.GET.get('status', '')
    bebida_id = request.GET.get('bebida', '')

    if search:
        regras = regras.filter(
            Q(descricao__icontains=search) |
            Q(qualidade__codigo__icontains=search) |
            Q(qualidade__nome__icontains=search)
        )

    if qualidade_id:
        regras = regras.filter(qualidade_id=qualidade_id)

    if modo:
        regras = regras.filter(modo=modo)

    if status:
        regras = regras.filter(ativo=(status == 'ativo'))

    if bebida_id:
        regras = regras.filter(bebidas_aplicaveis__id=bebida_id).distinct()

    # Ordenação
    regras = regras.order_by('-atualizado_em')

    # Dados para filtros
    qualidades = QualidadeCafe.objects.filter(**empresa_filter).order_by('codigo')
    modos = RegraPrecoQualidade.MODO_CHOICES
    bebidas = TipoCafe.objects.filter(**empresa_filter).order_by('nome')

    paginator = Paginator(regras, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'qualidades': qualidades,
        'modos': modos,
        'bebidas': bebidas,
        'filters': {
            'search': search,
            'qualidade': qualidade_id,
            'modo': modo,
            'status': status,
            'bebida': bebida_id,
        }
    }
    
    return render(request, 'produto/regra_preco_list.html', context)


@login_required
def regra_preco_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        regra = get_object_or_404(RegraPrecoQualidade, pk=pk, **empresa_filter)
    else:
        regra = None
    
    if request.method == 'POST':
        form = RegraPrecoQualidadeForm(request.POST, instance=regra, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Regra de preço salva com sucesso!')
            return redirect('produto:regra_preco_list')
    else:
        form = RegraPrecoQualidadeForm(instance=regra, user=request.user)
    
    return render(request, 'produto/regra_preco_form.html', {
        'form': form, 'object': regra
    })


@login_required
def regra_preco_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    regra = get_object_or_404(RegraPrecoQualidade, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        regra.delete()
        messages.success(request, 'Regra de preço excluída com sucesso!')
        return redirect('produto:regra_preco_list')
    
    return render(request, 'produto/regra_preco_confirm_delete.html', {
        'object': regra
    })


# =============== Views para Entradas de Café ===============
@login_required
def entrada_cafe_list(request):
    empresa_filter = get_empresa_filter(request.user)
    entradas = EntradaCafe.objects.filter(**empresa_filter).order_by('-data_entrada')
    
    paginator = Paginator(entradas, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/entrada_cafe_list.html', {'page_obj': page_obj})


@login_required
def entrada_cafe_form(request, pk=None):
    """View para criar/editar entrada de café com múltiplos itens."""
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        entrada = get_object_or_404(EntradaCafe, pk=pk, **empresa_filter)
    else:
        entrada = None

    if request.method == 'POST':
        form = EntradaCafeForm(request.POST, instance=entrada, user=request.user)
        
        if form.is_valid():
            # Salvar entrada (cabeçalho)
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()

            # Processar itens da entrada
            itens_data = []
            for key, value in request.POST.items():
                if key.startswith('itens[') and '][' in key:
                    # Parse: itens[0][campo] -> index=0, campo=campo
                    parts = key.replace('itens[', '').split('][')
                    if len(parts) == 2:
                        index = int(parts[0])
                        campo = parts[1].replace(']', '')
                        
                        # Garantir que existe um dict para este índice
                        while len(itens_data) <= index:
                            itens_data.append({})
                        
                        itens_data[index][campo] = value

            # Remover itens existentes se for edição
            if obj.pk:
                obj.itens.all().delete()

            # Criar novos itens
            for item_data in itens_data:
                if item_data.get('codigo_lote'):  # Só criar se tiver código do lote
                    codigo_lote = item_data.get('codigo_lote', '').strip()
                    
                    # Verificar se já existe um lote com este código para esta empresa
                    item_existente = ItemEntradaCafe.objects.filter(
                        empresa=obj.empresa,
                        codigo_lote=codigo_lote
                    ).first()
                    
                    if item_existente:
                        messages.warning(
                            request, 
                            f'O lote "{codigo_lote}" já existe na entrada "{item_existente.entrada.numero_documento}" '
                            f'de {item_existente.entrada.data_entrada.strftime("%d/%m/%Y")}. '
                            f'Códigos de lote devem ser únicos por empresa.'
                        )
                        continue  # Pular este item e continuar com os próximos
                    
                    # Buscar tipo de café se informado
                    tipo_cafe = None
                    if item_data.get('tipo_cafe'):
                        try:
                            tipo_cafe = TipoCafe.objects.get(pk=item_data['tipo_cafe'], **empresa_filter)
                        except TipoCafe.DoesNotExist:
                            pass
                    
                    item = ItemEntradaCafe(
                        entrada=obj,
                        empresa=obj.empresa,
                        criado_por=request.user,
                        atualizado_por=request.user,
                        codigo_lote=codigo_lote,
                        quantidade_sacas=item_data.get('quantidade_sacas', 0),
                        peso_total_kg=item_data.get('peso_total_kg', 0),
                        peso_saca=item_data.get('peso_saca', None),
                        tipo_preparo=item_data.get('tipo_preparo', 'BENEF'),
                        observacoes=item_data.get('observacoes', ''),
                        tipo_cafe=tipo_cafe
                    )
                    item.save()
                    
                    # Definir tipo de café se fornecido
                    if item_data.get('tipo_cafe'):
                        try:
                            tipo_cafe = TipoCafe.objects.get(
                                id=item_data['tipo_cafe'], 
                                **empresa_filter
                            )
                            item.tipo_cafe = tipo_cafe
                        except TipoCafe.DoesNotExist:
                            pass
                    
                    item.save()

            messages.success(request, f'Entrada de café {"atualizada" if pk else "criada"} com sucesso!')
            
            # Se for AJAX (rascunho), retornar JSON
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Rascunho salvo com sucesso!'})
            
            return redirect('produto:entrada_cafe_list')
        else:
            # Se for AJAX e há erros, retornar JSON com erros
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    else:
        form = EntradaCafeForm(instance=entrada, user=request.user)

    # Buscar tipos de café para o template
    tipos_cafe = TipoCafe.objects.filter(**empresa_filter).order_by('codigo')
    
    # Buscar tipos de café para o template
    tipos_cafe = TipoCafe.objects.filter(**empresa_filter).order_by('codigo')
    
    context = {
        'form': form,
        'object': entrada,
        'tipos_cafe': tipos_cafe,
    }
    
    return render(request, 'produto/entrada_cafe_form.html', context)


# =============== Views para Itens de Entrada ===============
@login_required
def item_entrada_list(request):
    empresa_filter = get_empresa_filter(request.user)
    itens = ItemEntradaCafe.objects.filter(**empresa_filter).order_by('-criado_em')
    
    paginator = Paginator(itens, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/item_entrada_list.html', {'page_obj': page_obj})


@login_required
def item_entrada_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        item = get_object_or_404(ItemEntradaCafe, pk=pk, **empresa_filter)
    else:
        item = None
    
    if request.method == 'POST':
        form = ItemEntradaCafeForm(request.POST, instance=item, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            
            messages.success(request, 'Item de entrada salvo com sucesso!')
            return redirect('produto:item_entrada_list')
    else:
        form = ItemEntradaCafeForm(instance=item, user=request.user)
    
    return render(request, 'produto/item_entrada_form.html', {
        'form': form, 'object': item
    })


# =============== Views para Classificação de Café ===============
@login_required
def classificacao_cafe_list(request):
    empresa_filter = get_empresa_filter(request.user)
    classificacoes = ClassificacaoCafe.objects.filter(**empresa_filter).select_related('item__entrada__produtor', 'qualidade').prefetch_related('bebidas_tipos').order_by('-criado_em')
    
    paginator = Paginator(classificacoes, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/classificacao_cafe_list.html', {'page_obj': page_obj})


@login_required
def classificacao_cafe_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        classificacao = get_object_or_404(ClassificacaoCafe, pk=pk, **empresa_filter)
    else:
        classificacao = None
    
    if request.method == 'POST':
        form = ClassificacaoCafeForm(request.POST, instance=classificacao, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Classificação de café salva com sucesso!')
            return redirect('produto:classificacao_cafe_list')
    else:
        form = ClassificacaoCafeForm(instance=classificacao, user=request.user)
    
    return render(request, 'produto/classificacao_cafe_form.html', {
        'form': form, 'object': classificacao
    })


@login_required
def classificacao_cafe_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    classificacao = get_object_or_404(ClassificacaoCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        classificacao.delete()
        messages.success(request, 'Classificação excluída com sucesso!')
        return redirect('produto:classificacao_cafe_list')
    
    return render(request, 'produto/classificacao_cafe_confirm_delete.html', {
        'object': classificacao
    })


# =============== Views para Simulação de Preço ===============
@login_required
def simulacao_preco_list(request):
    empresa_filter = get_empresa_filter(request.user)
    simulacoes = SimulacaoPreco.objects.filter(**empresa_filter).order_by('-criado_em')
    
    paginator = Paginator(simulacoes, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/simulacao_preco_list.html', {'page_obj': page_obj})


@login_required
@login_required
def simulacao_preco_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        simulacao = get_object_or_404(SimulacaoPreco, pk=pk, **empresa_filter)
    else:
        simulacao = None
    
    if request.method == 'POST':
        form = SimulacaoPrecoForm(request.POST, instance=simulacao, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Simulação de preço salva com sucesso!')
            return redirect('produto:simulacao_preco_list')
    else:
        # Se for nova simulação, buscar últimas cotações
        if simulacao is None:
            initial_data = {}
            
            # Buscar última cotação da bolsa
            ultima_bolsa = CotacaoBolsa.objects.filter(**empresa_filter).order_by('-data_hora', '-criado_em').first()
            if ultima_bolsa:
                initial_data['cotacao_bolsa'] = ultima_bolsa.id
                initial_data['bolsa_valor'] = ultima_bolsa.valor
            
            # Buscar última cotação do dólar
            ultimo_dolar = CotacaoDolar.objects.filter(**empresa_filter).order_by('-data_hora', '-criado_em').first()
            if ultimo_dolar:
                initial_data['cotacao_dolar'] = ultimo_dolar.id
                initial_data['dolar_valor'] = ultimo_dolar.valor
            
            form = SimulacaoPrecoForm(instance=simulacao, user=request.user, initial=initial_data)
        else:
            form = SimulacaoPrecoForm(instance=simulacao, user=request.user)
    
    # Preparar dados para JavaScript
    empresa = get_current_empresa()
    context = {'form': form, 'object': simulacao}
    
    if empresa:
        # Templates de qualidade (Fase 4: campos padrão vivem em QualidadeCafe)
        qualidades_com_template = QualidadeCafe.objects.filter(
            empresa=empresa, ativo=True, peneira_17_padrao__isnull=False,
        ).prefetch_related('bebidas_padrao')

        templates_map = {}
        for q in qualidades_com_template:
            templates_map[str(q.id)] = {
                'peneira_17': float(q.peneira_17_padrao or 0),
                'catacao': float(q.catacao_padrao or 0),
                'fundo': float(q.fundo_padrao or 0),
                'broca': float(q.broca_padrao or 0),
                'impureza': float(q.impureza_padrao or 0),
                'bebidas_padrao': [str(bt.id) for bt in q.bebidas_padrao.all()],
            }
        
        # Regras de preço
        regras = RegraPrecoQualidade.objects.filter(
            empresa=empresa, ativo=True
        ).select_related('qualidade').prefetch_related('bebidas_aplicaveis')
        
        regras_map = {}
        for regra in regras:
            qualidade_id = str(regra.qualidade.id)
            if qualidade_id not in regras_map:
                regras_map[qualidade_id] = []
            
            bebidas_list = [bebida.codigo for bebida in regra.bebidas_aplicaveis.all()]

            regras_map[qualidade_id].append({
                'modo': regra.modo,
                'campo_classificacao': regra.campo_classificacao,
                'valor_minimo': float(regra.valor_minimo) if regra.valor_minimo is not None else None,
                'valor_maximo': float(regra.valor_maximo) if regra.valor_maximo is not None else None,
                'bebidas_aplicaveis': bebidas_list,
                'ajuste_preco': float(regra.ajuste_preco),
                'intervalo_progressivo': float(regra.intervalo_progressivo) if regra.intervalo_progressivo is not None else None,
                'direcao_progressiva': regra.direcao_progressiva,
                'valor_referencia': float(regra.valor_referencia) if regra.valor_referencia is not None else None,
                'descricao': regra.descricao,
            })
        
        # Classificações disponíveis
        classificacoes = ClassificacaoCafe.objects.filter(
            empresa=empresa
        ).select_related('item', 'qualidade').prefetch_related('bebidas_tipos')[:50]
        
        classificacoes_map = {}
        for cls in classificacoes:
            # Get bebidas_tipos as a list of codes
            bebidas_list = [tipo.codigo for tipo in cls.bebidas_tipos.all()]
            
            classificacoes_map[str(cls.id)] = {
                'peneira_17': float(cls.peneira_17),
                'catacao': float(cls.catacao),
                'fundo': float(cls.fundo),
                'broca': float(cls.broca),
                'impureza': float(cls.impureza),
                'bebida': bebidas_list,  # Use bebidas_tipos instead of deprecated bebida field
                'qualidade_id': str(cls.qualidade_id) if cls.qualidade_id else None,
                'item_codigo': getattr(cls.item, 'codigo_lote', ''),
                'qualidade_nome': getattr(cls.qualidade, 'codigo', '') if cls.qualidade_id else '',
            }
        
        # Qualidades com seus diferenciais (Fase 4: tudo em QualidadeCafe)
        qualidades = QualidadeCafe.objects.filter(empresa=empresa, ativo=True)
        qualidades_map = {}
        for qualidade in qualidades:
            qualidades_map[str(qualidade.id)] = {
                'codigo': qualidade.codigo,
                'descricao': qualidade.descricao,
                'diferencial_valor': float(qualidade.diferencial or 0),
                'usar_base_saca_fixa': bool(qualidade.usar_base_saca_fixa),
                'valor_base_saca': float(qualidade.valor_base_saca) if qualidade.valor_base_saca else None,
            }
        
        # Mapear Tipos de Café/Bebida: id -> codigo (para sincronizar checkboxes com regras)
        tipos_map = {str(t.id): t.codigo for t in TipoCafe.objects.filter(empresa=empresa)}
        
        context.update({
            'templates_json': json.dumps(templates_map),
            'regras_json': json.dumps(regras_map),
            'classificacoes_json': json.dumps(classificacoes_map),
            'qualidades_json': json.dumps(qualidades_map),
            'tipos_json': json.dumps(tipos_map)
        })
        
    else:
        context.update({
            'templates_json': json.dumps({}),
            'regras_json': json.dumps({}),
            'classificacoes_json': json.dumps({}),
            'qualidades_json': json.dumps({}),
            'tipos_json': json.dumps({})
        })
    
    return render(request, 'produto/simulacao_preco_form_refatorada.html', context)


@login_required
def simulacao_preco_detail(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    simulacao = get_object_or_404(SimulacaoPreco, pk=pk, **empresa_filter)
    
    return render(request, 'produto/simulacao_preco_detail.html', {
        'object': simulacao
    })


@login_required
def simulacao_preco_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    simulacao = get_object_or_404(SimulacaoPreco, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        simulacao.delete()
        messages.success(request, 'Simulação excluída com sucesso!')
        return redirect('produto:simulacao_preco_list')
    
    return render(request, 'produto/simulacao_preco_confirm_delete.html', {
        'object': simulacao
    })


@login_required
def simulacao_comparativa(request):
    """View para simulação comparativa entre qualidades de café."""
    empresa_filter = get_empresa_filter(request.user)
    
    # Buscar dados necessários
    cotacoes_bolsa = CotacaoBolsa.objects.filter(**empresa_filter).order_by('-data_hora')[:10]
    cotacoes_dolar = CotacaoDolar.objects.filter(**empresa_filter).order_by('-data_hora')[:10]
    qualidades = QualidadeCafe.objects.filter(**empresa_filter, ativo=True).prefetch_related('diferenciais')
    
    # Preparar dados das qualidades para JavaScript
    qualidades_data = []
    for qualidade in qualidades:
        diferencial = qualidade.diferenciais.first()
        qualidades_data.append({
            'id': str(qualidade.id),
            'codigo': qualidade.codigo,
            'diferencial': float(diferencial.diferencial) if diferencial else 0.0
        })
    
    context = {
        'cotacoes_bolsa': cotacoes_bolsa,
        'cotacoes_dolar': cotacoes_dolar,
        'qualidades': qualidades,
        'qualidades_json': json.dumps(qualidades_data),
    }
    
    return render(request, 'produto/simulacao_comparativa.html', context)


# =============== Views do Scheduler ===============
@login_required
def scheduler_unified(request):
    """Dashboard do sistema de agendamentos."""
    scheduler_service = SchedulerService()
    
    # Estatísticas gerais
    stats = scheduler_service.get_schedule_statistics()
    success_rate_percentage = round((stats['recent_successes'] / stats['recent_executions']) * 100, 1) if stats['recent_executions'] > 0 else 0
    
    # Agendamentos com problemas
    now = timezone.now()
    problem_schedules = []
    active_schedules = CrawlerAgendamento.objects.filter(
        status='ATIVO',
        empresa=get_current_empresa() or request.user.empresa
    ).select_related('crawler')
    
    for schedule in active_schedules:
        issues = []
        
        # Verificar problemas
        if not schedule.crawler.ativo:
            issues.append("Crawler inativo")
        
        if not schedule.proxima_execucao:
            issues.append("Sem próxima execução")
        elif schedule.proxima_execucao and schedule.proxima_execucao < now - timedelta(hours=1):
            issues.append("Atrasado")
        
        if schedule.total_execucoes >= 10:
            error_rate = (schedule.total_erros / schedule.total_execucoes) * 100
            if error_rate > 50:
                issues.append(f"Taxa erro: {error_rate:.1f}%")
        
        if issues:
            schedule.issues = issues
            problem_schedules.append(schedule)
    
    # Próximas execuções - filtrar apenas com proxima_execucao preenchida
    upcoming_schedules = CrawlerAgendamento.objects.filter(
        status='ATIVO',
        proxima_execucao__isnull=False,
        proxima_execucao__gt=now,
        empresa=get_current_empresa() or request.user.empresa
    ).select_related('crawler').order_by('proxima_execucao')[:10]
    
    # Execuções recentes
    recent_executions = CrawlerExecucao.objects.filter(
        data_inicio__gte=now - timedelta(days=1),
        crawler__empresa=get_current_empresa() or request.user.empresa
    ).select_related('crawler').order_by('-data_inicio')[:10]
    
    return render(request, 'produto/scheduler_unified.html', {
        'stats': stats,
        'success_rate_percentage': success_rate_percentage,
        'problem_schedules': problem_schedules,
        'upcoming_schedules': upcoming_schedules,
        'recent_executions': recent_executions,
    })


@login_required
@require_POST
def scheduler_recover(request):
    """API para recuperar agendamentos perdidos."""
    try:
        scheduler_service = SchedulerService()
        recovered = scheduler_service.recover_missed_schedules()
        
        return JsonResponse({
            'success': True,
            'recovered': recovered,
            'message': f'{recovered} agendamentos recuperados'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required
@require_POST
def scheduler_fix(request):
    """API para corrigir agendamentos quebrados."""
    try:
        scheduler_service = SchedulerService()
        fixed = scheduler_service.fix_broken_schedules()
        
        return JsonResponse({
            'success': True,
            'fixed': fixed,
            'message': f'{fixed} agendamentos corrigidos'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required
@require_POST
def scheduler_execute_pending(request):
    """API para executar agendamentos pendentes manualmente."""
    try:
        scheduler_service = SchedulerService()
        results = scheduler_service.execute_pending_schedules()
        
        return JsonResponse({
            'success': True,
            'results': results,
            'message': f'{results["success"]} sucessos, {results["error"]} erros'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required 
@require_POST
def scheduler_restart(request):
    """Reinicia o scheduler via management command."""
    try:
        import os
        import threading
        import time
        from django.core.management import call_command
        
        # Log da tentativa de restart
        print(f"🔄 Tentativa de restart do scheduler por {request.user.username} em {timezone.now()}")
        
        def restart_scheduler():
            """Executa restart em thread separada."""
            try:
                time.sleep(2)  # Aguarda resposta HTTP ser enviada
                print("🚀 Iniciando novo scheduler...")
                call_command('scheduler_render', '--interval=60')
            except Exception as e:
                print(f"❌ Erro no restart do scheduler: {e}")
        
        # Iniciar em thread daemon
        restart_thread = threading.Thread(target=restart_scheduler, daemon=True)
        restart_thread.start()
        
        return JsonResponse({
            'success': True,
            'message': 'Scheduler sendo reiniciado em segundo plano...',
            'restart_time': timezone.now().isoformat()
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required
@require_POST 
def scheduler_emergency_execute(request):
    """Execução de emergência - roda todos os agendamentos pendentes."""
    try:
        scheduler_service = SchedulerService()
        
        # Recuperar perdidos
        recovered = scheduler_service.recover_missed_schedules(hours=12)
        
        # Executar pendentes
        results = scheduler_service.execute_pending_schedules()
        
        # Corrigir quebrados
        fixed = scheduler_service.fix_broken_schedules()
        
        return JsonResponse({
            'success': True,
            'recovered': recovered,
            'executed': results,
            'fixed': fixed,
            'message': f'Emergência: {recovered} recuperados, {results["success"]} executados, {fixed} corrigidos'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@login_required
def scheduler_pause(request, pk):
    """Pausa um agendamento."""
    try:
        schedule = get_object_or_404(CrawlerAgendamento, 
                                   pk=pk, 
                                   empresa=get_current_empresa() or request.user.empresa)
        
        schedule.status = 'PAUSADO'
        schedule.save()
        
        messages.success(request, f'Agendamento "{schedule.nome}" pausado com sucesso!')
        
    except Exception as e:
        messages.error(request, f'Erro ao pausar agendamento: {e}')
    
    return redirect('produto:scheduler_dashboard')


@login_required
def scheduler_resume(request, pk):
    """Retoma um agendamento pausado."""
    try:
        schedule = get_object_or_404(CrawlerAgendamento, 
                                   pk=pk, 
                                   empresa=get_current_empresa() or request.user.empresa)
        
        schedule.status = 'ATIVO'
        schedule.atualizar_proxima_execucao()
        
        messages.success(request, f'Agendamento "{schedule.nome}" retomado com sucesso!')
        
    except Exception as e:
        messages.error(request, f'Erro ao retomar agendamento: {e}')
    
    return redirect('produto:scheduler_dashboard')


# =============== Views complementares (continuação) ===============
@login_required
def entrada_cafe_detail(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    entrada = get_object_or_404(EntradaCafe, pk=pk, **empresa_filter)
    
    return render(request, 'produto/entrada_cafe_detail.html', {
        'object': entrada
    })


@login_required
def entrada_cafe_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    entrada = get_object_or_404(EntradaCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        entrada.delete()
        messages.success(request, 'Entrada excluída com sucesso!')
        return redirect('produto:entrada_cafe_list')
    
    return render(request, 'produto/entrada_cafe_confirm_delete.html', {
        'object': entrada
    })


@login_required
def item_entrada_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    item = get_object_or_404(ItemEntradaCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        item.delete()
        messages.success(request, 'Item excluído com sucesso!')
        return redirect('produto:item_entrada_list')
    
    return render(request, 'produto/item_entrada_confirm_delete.html', {
        'object': item
    })


@login_required
def cotacao_dolar_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    cotacao = get_object_or_404(CotacaoDolar, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        cotacao.delete()
        messages.success(request, 'Cotação do dólar excluída com sucesso!')
        return redirect('produto:cotacao_dolar_list')
    
    return render(request, 'produto/cotacao_dolar_confirm_delete.html', {
        'object': cotacao
    })


@login_required
def cotacao_bolsa_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    cotacao = get_object_or_404(CotacaoBolsa, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        cotacao.delete()
        messages.success(request, 'Cotação da bolsa excluída com sucesso!')
        return redirect('produto:cotacao_bolsa_list')
    
    return render(request, 'produto/cotacao_bolsa_confirm_delete.html', {
        'object': cotacao
    })


@login_required
def tipo_cafe_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    tipo = get_object_or_404(TipoCafe, pk=pk, **empresa_filter)
    
    if request.method == 'POST':
        tipo.delete()
        messages.success(request, 'Tipo de café excluído com sucesso!')
        return redirect('produto:tipo_cafe_list')
    
    return render(request, 'produto/tipo_cafe_confirm_delete.html', {
        'object': tipo
    })


@csrf_exempt
@require_http_methods(["POST"])
def calcular_simulacao_ajax(request):
    """Endpoint para calcular simulação via AJAX."""
    try:
        data = json.loads(request.body)
        
        bolsa_valor = Decimal(str(data.get('bolsa_valor', 0)))
        valor_manual = Decimal(str(data.get('valor_manual', 0)))
        taxa_manual = Decimal(str(data.get('taxa_manual', 0)))
        dolar_valor = Decimal(str(data.get('dolar_valor', 0)))
        
        resultado1 = bolsa_valor - valor_manual
        resultado2 = resultado1 * taxa_manual
        proposta = resultado2 * dolar_valor
        
        return JsonResponse({
            'success': True,
            'resultado1': float(resultado1),
            'resultado2': float(resultado2),
            'proposta': float(proposta)
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@login_required
@require_http_methods(["GET"])
def buscar_ultimas_cotacoes_ajax(request):
    """Endpoint para buscar últimas cotações via AJAX."""
    try:
        empresa_filter = get_empresa_filter(request.user)
        
        # Buscar última cotação da bolsa
        ultima_bolsa = CotacaoBolsa.objects.filter(**empresa_filter).order_by('-data_hora', '-criado_em').first()
        
        # Buscar última cotação do dólar
        ultimo_dolar = CotacaoDolar.objects.filter(**empresa_filter).order_by('-data_hora', '-criado_em').first()
        
        return JsonResponse({
            'success': True,
            'bolsa': {
                'id': ultima_bolsa.id if ultima_bolsa else None,
                'valor': float(ultima_bolsa.valor) if ultima_bolsa else None,
                'data': ultima_bolsa.data_hora.strftime('%d/%m/%Y %H:%M') if ultima_bolsa else None
            } if ultima_bolsa else None,
            'dolar': {
                'id': ultimo_dolar.id if ultimo_dolar else None,
                'valor': float(ultimo_dolar.valor) if ultimo_dolar else None,
                'data': ultimo_dolar.data_hora.strftime('%d/%m/%Y %H:%M') if ultimo_dolar else None
            } if ultimo_dolar else None
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# =============== Views de compatibilidade ===============
# Aliases para manter compatibilidade
recebimento_list = entrada_cafe_list
recebimento_form = entrada_cafe_form
recebimento_detail = entrada_cafe_form

lote_list = item_entrada_list
lote_form = item_entrada_form
lote_detail = item_entrada_form

classificacao_list = simulacao_preco_list
classificacao_form = simulacao_preco_form

# =============== Views para Armazéns ===============
@login_required
def armazem_list(request):
    empresa_filter = get_empresa_filter(request.user)
    armazens = Armazem.objects.filter(**empresa_filter).order_by('nome')
    
    paginator = Paginator(armazens, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'produto/armazem_list.html', {'page_obj': page_obj})


@login_required
def armazem_form(request, pk=None):
    empresa_filter = get_empresa_filter(request.user)
    
    if pk:
        armazem = get_object_or_404(Armazem, pk=pk, **empresa_filter)
    else:
        armazem = None
    
    if request.method == 'POST':
        form = ArmazemForm(request.POST, instance=armazem)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(request.user, 'empresa'):
                obj.empresa = request.user.empresa
            elif get_current_empresa():
                obj.empresa = get_current_empresa()
            
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            
            messages.success(request, 'Armazém salvo com sucesso!')
            return redirect('produto:armazem_list')
    else:
        form = ArmazemForm(instance=armazem)
    
    return render(request, 'produto/armazem_form.html', {
        'form': form, 'object': armazem
    })


@login_required
def armazem_delete(request, pk):
    empresa_filter = get_empresa_filter(request.user)
    armazem = get_object_or_404(Armazem, pk=pk, **empresa_filter)

    if request.method == 'POST':
        armazem.delete()
        messages.success(request, 'Armazém excluído com sucesso!')
        return redirect('produto:armazem_list')

    return render(request, 'produto/armazem_confirm_delete.html', {'object': armazem})


# =============== Views para Boletins da Bellagio ===============
def _is_admin(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name='Administradores').exists()
    )


@login_required
def boletim_list(request):
    if not _is_admin(request.user):
        return redirect('usuarios:perfil')

    empresa_filter = get_empresa_filter(request.user)
    boletins = BoletimBellagio.objects.filter(**empresa_filter).order_by('-data_publicacao')

    paginator = Paginator(boletins, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'produto/boletim_list.html', {'page_obj': page_obj})


@login_required
def boletim_form(request, pk=None):
    if not _is_admin(request.user):
        return redirect('usuarios:perfil')

    empresa_filter = get_empresa_filter(request.user)
    boletim = get_object_or_404(BoletimBellagio, pk=pk, **empresa_filter) if pk else None

    if request.method == 'POST':
        form = BoletimBellagioForm(request.POST, instance=boletim)
        if form.is_valid():
            obj = form.save(commit=False)
            empresa = empresa_filter.get('empresa') or get_current_empresa()
            if empresa:
                obj.empresa = empresa
            if not pk:
                obj.criado_por = request.user
            obj.atualizado_por = request.user
            obj.save()
            messages.success(
                request,
                'Boletim publicado!' if obj.ativo else 'Boletim salvo (não publicado).'
            )
            return redirect('produto:boletim_list')
    else:
        if boletim is None:
            form = BoletimBellagioForm(initial={'data_publicacao': timezone.now()})
        else:
            form = BoletimBellagioForm(instance=boletim)

    return render(request, 'produto/boletim_form.html', {
        'form': form, 'object': boletim,
    })


@login_required
def boletim_delete(request, pk):
    if not _is_admin(request.user):
        return redirect('usuarios:perfil')

    empresa_filter = get_empresa_filter(request.user)
    boletim = get_object_or_404(BoletimBellagio, pk=pk, **empresa_filter)

    if request.method == 'POST':
        boletim.delete()
        messages.success(request, 'Boletim excluído com sucesso!')
        return redirect('produto:boletim_list')

    return render(request, 'produto/boletim_confirm_delete.html', {'object': boletim})


# =============== Views para Notícias do Café ===============
@login_required
def noticia_cafe_list(request):
    """Lista notícias do café."""
    empresa_filter = get_empresa_filter(request.user)
    
    # Filtros
    fonte = request.GET.get('fonte', '')
    busca = request.GET.get('busca', '')
    
    queryset = NoticiaCafe.objects.filter(**empresa_filter)
    
    if fonte:
        queryset = queryset.filter(fonte__icontains=fonte)
    
    if busca:
        queryset = queryset.filter(
            Q(titulo__icontains=busca) | 
            Q(descricao__icontains=busca)
        )
    
    queryset = queryset.order_by('-data_publicacao')
    
    # Paginação
    paginator = Paginator(queryset, 10)
    page_number = request.GET.get('page')
    noticias = paginator.get_page(page_number)
    
    # Fontes disponíveis para filtro
    fontes = NoticiaCafe.objects.filter(**empresa_filter).values_list('fonte', flat=True).distinct()
    
    context = {
        'noticias': noticias,
        'fontes': fontes,
        'fonte_atual': fonte,
        'busca_atual': busca,
    }
    return render(request, 'produto/noticia_cafe_list.html', context)


@login_required
def noticia_cafe_detail(request, pk):
    """Detalhes de uma notícia."""
    empresa_filter = get_empresa_filter(request.user)
    noticia = get_object_or_404(NoticiaCafe, pk=pk, **empresa_filter)

    # Notícias relacionadas: mesma fonte, mesma empresa, excluindo a atual
    noticias_relacionadas = (
        NoticiaCafe.objects
        .filter(fonte=noticia.fonte, **empresa_filter)
        .exclude(pk=noticia.pk)
        .order_by('-data_publicacao')[:3]
    )
    
    context = {
        'noticia': noticia,
        'noticias_relacionadas': noticias_relacionadas,
    }
    return render(request, 'produto/noticia_cafe_detail.html', context)


@login_required
@require_http_methods(["POST"])
def executar_crawler_noticias(request):
    """Executa o crawler de notícias via AJAX."""
    from .news_crawler import NoticiasCafeCrawler
    
    try:
        empresa_filter = get_empresa_filter(request.user)
        empresa = empresa_filter.get('empresa')
        
        if not empresa:
            return JsonResponse({
                'sucesso': False,
                'erro': 'Empresa não encontrada'
            })
        
        crawler = NoticiasCafeCrawler(empresa)
        resultado = crawler.extrair_noticias()
        
        return JsonResponse(resultado)
        
    except Exception as e:
        return JsonResponse({
            'sucesso': False,
            'erro': str(e)
        })


# =============== Aliases para compatibilidade ===============
proposta_list = simulacao_preco_list
proposta_form = simulacao_preco_form


# =============== Views para Scheduler ===============
@login_required
def scheduler_unified(request):
    """Dashboard e status unificado do scheduler."""
    import threading
    import os
    from datetime import timedelta
    from produto.scheduler_service import SchedulerService
    from produto.auto_recovery_service import get_auto_recovery_service
    
    try:
        # Garantir que o scheduler esteja rodando
        _ensure_scheduler_running()
        
        scheduler_service = SchedulerService()
        stats = scheduler_service.get_schedule_statistics()
        
        # Informações do ambiente
        is_render = bool(os.getenv('RENDER'))
        is_production = not settings.DEBUG
        
        # Verificar threads ativas
        threads = threading.enumerate()
        active_threads = len(threads)
        thread_names = [t.name for t in threads]
        
        # Verificar nossa thread específica do scheduler
        scheduler_thread_active = _is_scheduler_thread_active()
        
        # Verificar threads de scheduler em geral
        general_scheduler_active = any(
            'scheduler' in t.name.lower() or 'render' in t.name.lower() 
            for t in threads if t.is_alive()
        )
        
        # Última execução
        last_execution = CrawlerExecucao.objects.order_by('-data_inicio').first()
        last_execution_time = last_execution.data_inicio if last_execution else None
        
        # Agendamentos em atraso (mais de 15 min)
        from django.utils import timezone
        overdue_cutoff = timezone.now() - timedelta(minutes=15)
        overdue_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__lt=overdue_cutoff
        ).count()
        
        # Determinar se scheduler parece ativo (mais tolerante)
        scheduler_seems_active = (
            (scheduler_thread_active or general_scheduler_active) and 
            overdue_schedules <= 1 and  # Mais tolerante
            (last_execution_time and 
             last_execution_time > timezone.now() - timedelta(hours=3))  # Mais tolerante
        )
        
        # Agendamentos com problemas
        problem_schedules = []
        for agendamento in CrawlerAgendamento.objects.filter(status='ATIVO'):
            issues = []
            if not agendamento.crawler:
                issues.append('Crawler não definido')
            if not agendamento.proxima_execucao:
                issues.append('Sem próxima execução')
            elif agendamento.proxima_execucao and agendamento.proxima_execucao < timezone.now() - timedelta(minutes=15):
                issues.append('Em atraso')
            if agendamento.crawler and not agendamento.crawler.ativo:
                issues.append('Crawler inativo')
            
            if issues:
                agendamento.issues = issues
                problem_schedules.append(agendamento)
        
        # Próximas execuções
        upcoming_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO',
            proxima_execucao__gte=timezone.now()
        ).select_related('crawler').order_by('proxima_execucao')[:10]
        
        # Execuções recentes — paginadas
        from django.core.paginator import Paginator
        _execucoes_qs = CrawlerExecucao.objects.select_related('crawler').order_by('-data_inicio')
        _paginator = Paginator(_execucoes_qs, 20)
        recent_executions = _paginator.get_page(request.GET.get('page', 1))
        
        # Agendamentos com circuit breaker problemático
        circuit_breaker_schedules = CrawlerAgendamento.objects.filter(
            status='ATIVO'
        ).exclude(
            circuit_breaker_estado='CLOSED',
            circuit_breaker_falhas_consecutivas=0
        ).select_related('crawler')
        
        # Status de saúde do sistema (auto-recovery)
        auto_recovery = get_auto_recovery_service()
        health_status = auto_recovery.get_health_status()
        
        context = {
            'is_render': is_render,
            'is_production': is_production,
            'active_threads': active_threads,
            'thread_names': thread_names,
            'scheduler_thread_active': scheduler_thread_active or general_scheduler_active,
            'scheduler_seems_active': scheduler_seems_active,
            'last_execution_time': last_execution_time,
            'overdue_schedules': overdue_schedules,
            'stats': stats,
            'problem_schedules': problem_schedules,
            'upcoming_schedules': upcoming_schedules,
            'recent_executions': recent_executions,
            'circuit_breaker_schedules': circuit_breaker_schedules,
            'health_status': health_status,
        }
        
        return render(request, 'produto/scheduler_unified.html', context)
        
    except Exception as e:
        return render(request, 'produto/scheduler_unified.html', {
            'error': f'Erro ao obter informações: {str(e)}'
        })


@login_required
@require_POST
def scheduler_restart(request):
    """Reinicia o scheduler de forma segura."""
    try:
        # Parar scheduler atual se existir
        scheduler = get_global_scheduler()
        if scheduler and hasattr(scheduler, 'stop'):
            scheduler.stop()
        
        # Aguardar
        import time
        time.sleep(1)
        
        # Iniciar novo scheduler
        success = _start_scheduler_thread()
        
        if success:
            return JsonResponse({
                'success': True,
                'message': 'Scheduler reiniciado com sucesso!'
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'Falha ao iniciar nova thread do scheduler'
            })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao reiniciar scheduler: {str(e)}'
        })


@login_required
@require_POST
def scheduler_emergency_execute(request):
    """Executa recuperação de emergência dos agendamentos."""
    try:
        from produto.scheduler_service import SchedulerService
        
        scheduler_service = SchedulerService()
        results = []
        
        # 1. Recuperar agendamentos perdidos
        recovered = scheduler_service.recover_missed_schedules(hours=12)
        if recovered > 0:
            results.append(f"Recuperados {recovered} agendamentos perdidos")
        
        # 2. Corrigir agendamentos quebrados  
        fixed = scheduler_service.fix_broken_schedules()
        if fixed > 0:
            results.append(f"Corrigidos {fixed} agendamentos quebrados")
        
        # 3. Executar pendentes
        exec_results = scheduler_service.execute_pending_schedules()
        if exec_results['total'] > 0:
            results.append(f"Executados {exec_results['success']} de {exec_results['total']} agendamentos")
        
        message = "Emergência concluída: " + "; ".join(results) if results else "Nada para fazer"
        
        return JsonResponse({
            'success': True,
            'message': message
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro na execução de emergência: {str(e)}'
        })


@login_required
@require_POST  
def scheduler_recover(request):
    """Recupera agendamentos perdidos."""
    try:
        from produto.scheduler_service import SchedulerService
        
        scheduler_service = SchedulerService()
        recovered = scheduler_service.recover_missed_schedules(hours=24)
        
        return JsonResponse({
            'success': True,
            'message': f'Recuperados {recovered} agendamentos perdidos'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao recuperar agendamentos: {str(e)}'
        })


@login_required
@require_POST  
def scheduler_fix(request):
    """Corrige agendamentos quebrados."""
    try:
        from produto.scheduler_service import SchedulerService
        
        scheduler_service = SchedulerService()
        fixed = scheduler_service.fix_broken_schedules()
        
        return JsonResponse({
            'success': True,
            'message': f'Corrigidos {fixed} agendamentos quebrados'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao corrigir agendamentos: {str(e)}'
        })


@login_required
@require_POST  
def scheduler_execute_pending(request):
    """Executa agendamentos pendentes."""
    try:
        from produto.scheduler_service import SchedulerService
        
        scheduler_service = SchedulerService()
        results = scheduler_service.execute_pending_schedules()
        
        return JsonResponse({
            'success': True,
            'message': f'Executados {results["success"]} de {results["total"]} agendamentos'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao executar agendamentos: {str(e)}'
        })


@login_required
@require_POST
def scheduler_pause(request, pk):
    """Pausa um agendamento."""
    try:
        agendamento = get_object_or_404(CrawlerAgendamento, pk=pk)
        agendamento.status = 'PAUSADO'
        agendamento.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Agendamento "{agendamento.nome}" pausado'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao pausar agendamento: {str(e)}'
        })


@login_required
@require_POST
def scheduler_resume(request, pk):
    """Retoma um agendamento."""
    try:
        agendamento = get_object_or_404(CrawlerAgendamento, pk=pk)
        agendamento.status = 'ATIVO'
        agendamento.calcular_proxima_execucao()
        agendamento.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Agendamento "{agendamento.nome}" retomado'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao retomar agendamento: {str(e)}'
        })


def _start_scheduler_thread():
    """Inicia uma nova thread do scheduler."""
    try:
        scheduler = ensure_scheduler_running()
        return scheduler is not None
    except Exception as e:
        import logging
        logging.error(f"Erro ao iniciar scheduler thread: {e}")
        return False


def _is_scheduler_thread_active():
    """Verifica se a thread do scheduler está ativa."""
    return is_scheduler_active()


def _ensure_scheduler_running():
    """Garante que o scheduler esteja rodando."""
    try:
        return ensure_scheduler_running() is not None
    except Exception:
        return False


@login_required
@require_POST
def circuit_breaker_reset(request, pk):
    """Reseta o circuit breaker de um agendamento específico."""
    try:
        from produto.circuit_breaker import CircuitBreakerManager
        
        agendamento = get_object_or_404(CrawlerAgendamento, pk=pk)
        circuit_breaker = CircuitBreakerManager.get_circuit_breaker(agendamento)
        circuit_breaker.resetar()
        
        return JsonResponse({
            'success': True,
            'message': f'Circuit breaker resetado para "{agendamento.nome}"'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao resetar circuit breaker: {str(e)}'
        })


@login_required
@require_POST
def circuit_breaker_reset_all(request):
    """Reseta todos os circuit breakers do sistema."""
    try:
        from produto.circuit_breaker import CircuitBreakerManager
        
        count = CircuitBreakerManager.resetar_todos()
        
        return JsonResponse({
            'success': True,
            'message': f'Resetados {count} circuit breakers'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro ao resetar circuit breakers: {str(e)}'
        })