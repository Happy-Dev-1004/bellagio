from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView
from django.core.paginator import Paginator
from django.db import transaction, models
from django.http import JsonResponse
from django.contrib.auth.models import User
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from decimal import Decimal
import requests
from .models import Cliente, TipoEndereco, TipoContato
from .forms import ClienteForm, EnderecoFormSet, ContatoFormSet
from usuarios.models import PerfilUsuario


def produtor_required(view_func):
    """
    Decorator to check if user is in 'Clientes / Produtor de Café' group
    """
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        
        if not request.user.groups.filter(name='Clientes / Produtor de Café').exists():
            messages.error(request, 'Acesso negado. Esta área é exclusiva para produtores de café.')
            return redirect('produto:admin_dashboard')
        
        return view_func(request, *args, **kwargs)
    return _wrapped_view


class ClienteListView(LoginRequiredMixin, ListView):
    """
    Lista de clientes
    """
    model = Cliente
    template_name = 'clientes/cliente_list.html'
    context_object_name = 'clientes'
    paginate_by = 20
    
    def get_queryset(self):
        # Filtrar apenas clientes da empresa do usuário logado (multi-tenant)
        queryset = Cliente.objects.select_related('usuario', 'empresa').filter(
            empresa=self.request.user.perfil.empresa
        )
        
        # Filtro por tipo de pessoa
        tipo_pessoa = self.request.GET.get('tipo_pessoa')
        if tipo_pessoa in ['F', 'J']:
            queryset = queryset.filter(tipo_pessoa=tipo_pessoa)
        
        # Filtro por status
        ativo = self.request.GET.get('ativo')
        if ativo in ['true', 'false']:
            queryset = queryset.filter(ativo=ativo == 'true')
        
        # Busca por texto
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                models.Q(nome_completo__icontains=search) |
                models.Q(razao_social__icontains=search) |
                models.Q(nome_fantasia__icontains=search) |
                models.Q(cpf__icontains=search) |
                models.Q(cnpj__icontains=search) |
                models.Q(email__icontains=search)
            )
        
        return queryset.order_by('-created_at')


class ClienteDetailView(LoginRequiredMixin, DetailView):
    """
    Detalhes do cliente
    """
    model = Cliente
    template_name = 'clientes/cliente_detail.html'
    context_object_name = 'cliente'
    
    def get_queryset(self):
        # Filtrar apenas clientes da empresa do usuário logado (multi-tenant)
        return Cliente.objects.filter(empresa=self.request.user.perfil.empresa)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cliente = self.get_object()
        
        context.update({
            'enderecos': cliente.enderecos.select_related('tipo').order_by('-principal', 'tipo__nome'),
            'contatos': cliente.contatos.select_related('tipo').order_by('-principal', 'tipo__nome'),
        })
        
        return context


@login_required
def cliente_create(request):
    """
    Criar novo cliente
    """
    if request.method == 'POST':
        form = ClienteForm(request.POST)
        endereco_formset = EnderecoFormSet(request.POST, prefix='endereco')
        contato_formset = ContatoFormSet(request.POST, prefix='contato')
        
        if form.is_valid() and endereco_formset.is_valid() and contato_formset.is_valid():
            try:
                with transaction.atomic():
                    cliente = form.save(commit=False)
                    
                    # Definir empresa manualmente se não foi definida pelo signal
                    if not cliente.empresa_id:
                        empresa = None
                        
                        # Primeiro, tentar pelo PerfilUsuario
                        if hasattr(request.user, 'perfil'):
                            empresa = request.user.perfil.empresa
                        
                        # Se não encontrou, tentar pelo EmpresaUsuario
                        if not empresa:
                            from empresas.models import EmpresaUsuario
                            vinculo = EmpresaUsuario.objects.filter(
                                usuario=request.user, 
                                ativo=True, 
                                empresa__ativa=True
                            ).select_related('empresa').first()
                            
                            if vinculo:
                                empresa = vinculo.empresa
                        
                        if empresa:
                            cliente.empresa = empresa
                        else:
                            messages.error(request, 'Usuário não está vinculado a nenhuma empresa. Por favor, contate o administrador.')
                            return redirect('clientes:create')
                    
                    cliente.save()
                    
                    # Salvar endereços
                    endereco_formset.instance = cliente
                    endereco_formset.save()
                    
                    # Salvar contatos
                    contato_formset.instance = cliente
                    contato_formset.save()
                    
                    messages.success(request, f'Cliente "{cliente}" criado com sucesso!')
                    return redirect('clientes:detail', pk=cliente.pk)
            
            except Exception as e:
                messages.error(request, f'Erro ao criar cliente: {str(e)}')
        else:
            # Debug: mostrar erros do formulário
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'Erro no campo {field}: {error}')
            
            # Debug: mostrar erros dos formsets
            if endereco_formset.errors:
                for i, form_errors in enumerate(endereco_formset.errors):
                    if form_errors:
                        messages.error(request, f'Erro no endereço {i+1}: {form_errors}')
            
            if contato_formset.errors:
                for i, form_errors in enumerate(contato_formset.errors):
                    if form_errors:
                        messages.error(request, f'Erro no contato {i+1}: {form_errors}')
    
    else:
        form = ClienteForm()
        endereco_formset = EnderecoFormSet(prefix='endereco')
        contato_formset = ContatoFormSet(prefix='contato')
    
    context = {
        'form': form,
        'endereco_formset': endereco_formset,
        'contato_formset': contato_formset,
        'title': 'Novo Cliente',
        'tipos_endereco': TipoEndereco.objects.filter(ativo=True),
        'tipos_contato': TipoContato.objects.filter(ativo=True),
    }
    
    return render(request, 'clientes/cliente_form.html', context)


@login_required
def cliente_update(request, pk):
    """
    Editar cliente existente
    """
    # Filtrar apenas clientes da empresa do usuário logado (multi-tenant)
    cliente = get_object_or_404(Cliente, pk=pk, empresa=request.user.perfil.empresa)
    
    if request.method == 'POST':
        form = ClienteForm(request.POST, instance=cliente)
        endereco_formset = EnderecoFormSet(request.POST, instance=cliente, prefix='endereco')
        contato_formset = ContatoFormSet(request.POST, instance=cliente, prefix='contato')
        
        if form.is_valid() and endereco_formset.is_valid() and contato_formset.is_valid():
            try:
                with transaction.atomic():
                    cliente = form.save()
                    endereco_formset.save()
                    contato_formset.save()
                    
                    messages.success(request, f'Cliente "{cliente}" atualizado com sucesso!')
                    return redirect('clientes:detail', pk=cliente.pk)
            
            except Exception as e:
                messages.error(request, f'Erro ao atualizar cliente: {str(e)}')
    
    else:
        form = ClienteForm(instance=cliente)
        endereco_formset = EnderecoFormSet(instance=cliente, prefix='endereco')
        contato_formset = ContatoFormSet(instance=cliente, prefix='contato')
    
    context = {
        'form': form,
        'endereco_formset': endereco_formset,
        'contato_formset': contato_formset,
        'cliente': cliente,
        'title': f'Editar Cliente: {cliente}',
        'tipos_endereco': TipoEndereco.objects.filter(ativo=True),
        'tipos_contato': TipoContato.objects.filter(ativo=True),
    }
    
    return render(request, 'clientes/cliente_form.html', context)


@login_required
def cliente_delete(request, pk):
    """
    Excluir cliente
    """
    # Filtrar apenas clientes da empresa do usuário logado (multi-tenant)
    cliente = get_object_or_404(Cliente, pk=pk, empresa=request.user.perfil.empresa)
    
    if request.method == 'POST':
        try:
            nome_cliente = str(cliente)
            cliente.delete()
            messages.success(request, f'Cliente "{nome_cliente}" excluído com sucesso!')
            return redirect('clientes:list')
        except Exception as e:
            messages.error(request, f'Erro ao excluir cliente: {str(e)}')
    
    context = {
        'cliente': cliente,
        'title': f'Excluir Cliente: {cliente}',
    }
    
    return render(request, 'clientes/cliente_confirm_delete.html', context)


@login_required
def cliente_create_user(request, pk):
    """
    Criar usuário para cliente existente
    """
    from usuarios.forms import UsuarioCreateForm
    
    # Filtrar apenas clientes da empresa do usuário logado (multi-tenant)
    cliente = get_object_or_404(Cliente, pk=pk, empresa=request.user.perfil.empresa)
    
    if cliente.usuario:
        messages.warning(request, 'Este cliente já possui um usuário vinculado.')
        return redirect('clientes:detail', pk=pk)
    
    if request.method == 'POST':
        # Pré-preencher dados do formulário com dados do cliente
        initial_data = {
            'email': cliente.email,
        }
        
        if cliente.tipo_pessoa == 'F':
            nome_partes = cliente.nome_completo.split(' ', 1)
            initial_data['first_name'] = nome_partes[0]
            if len(nome_partes) > 1:
                initial_data['last_name'] = nome_partes[1]
            initial_data['username'] = cliente.cpf.replace('.', '').replace('-', '') if cliente.cpf else ''
        else:
            initial_data['first_name'] = cliente.nome_fantasia or cliente.razao_social
            initial_data['username'] = cliente.cnpj.replace('.', '').replace('/', '').replace('-', '') if cliente.cnpj else ''
        
        form = UsuarioCreateForm(request.POST, initial=initial_data)
        
        if form.is_valid():
            try:
                with transaction.atomic():
                    # Desconectar temporariamente o signal para evitar criação automática de cliente
                    from django.db.models.signals import post_save
                    from django.contrib.auth.models import User
                    from clientes.signals import create_cliente_for_produtor
                    
                    post_save.disconnect(create_cliente_for_produtor, sender=User)
                    
                    try:
                        # Passar a empresa do cliente para o formulário
                        usuario = form.save(empresa=cliente.empresa)
                        
                        # Verificar se o signal criou um cliente automaticamente
                        if hasattr(usuario, 'cliente'):
                            # Se sim, deletar o cliente criado automaticamente
                            usuario.cliente.delete()
                        
                        # Vincular o usuário ao cliente existente
                        cliente.usuario = usuario
                        cliente.save()
                        
                    finally:
                        # Reconectar o signal
                        post_save.connect(create_cliente_for_produtor, sender=User)
                    
                    messages.success(request, f'Usuário criado e vinculado ao cliente "{cliente}" com sucesso!')
                    return redirect('clientes:detail', pk=pk)
            
            except Exception as e:
                messages.error(request, f'Erro ao criar usuário: {str(e)}')
    
    else:
        # Pré-preencher dados do formulário com dados do cliente
        initial_data = {
            'email': cliente.email,
        }
        
        if cliente.tipo_pessoa == 'F':
            nome_partes = cliente.nome_completo.split(' ', 1) if cliente.nome_completo else ['']
            initial_data['first_name'] = nome_partes[0]
            if len(nome_partes) > 1:
                initial_data['last_name'] = nome_partes[1]
            initial_data['username'] = cliente.cpf.replace('.', '').replace('-', '') if cliente.cpf else ''
        else:
            initial_data['first_name'] = cliente.nome_fantasia or cliente.razao_social or ''
            initial_data['username'] = cliente.cnpj.replace('.', '').replace('/', '').replace('-', '') if cliente.cnpj else ''
        
        form = UsuarioCreateForm(initial=initial_data)
    
    context = {
        'form': form,
        'cliente': cliente,
        'title': f'Criar Usuário para: {cliente}',
    }
    
    return render(request, 'clientes/cliente_create_user.html', context)


@login_required
def ajax_evolucao_cotacao_lotes(request):
    """
    API para gerar dados de série temporal da evolução de cotação dos lotes classificados
    Dividido em intervalos de 30 minutos nas últimas 24 horas
    """
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import datetime, timedelta
    from django.utils import timezone
    import json
    
    try:
        # Debug: verificar empresa do usuário
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({
                'success': False,
                'error': 'Usuário não possui empresa vinculada'
            })
        
        empresa = request.user.perfil.empresa
        
        # Buscar cliente vinculado ao usuário
        try:
            cliente = Cliente.objects.get(usuario=request.user)
        except Cliente.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Cliente não encontrado para o usuário'
            })
        
        # Buscar cotações atuais
        cotacao_bolsa = CotacaoBolsa.objects.filter(
            empresa=empresa
        ).order_by('-data_hora').first()
        
        cotacao_dolar = CotacaoDolar.objects.filter(
            empresa=empresa
        ).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({
                'success': False,
                'error': 'Cotações não disponíveis'
            })
        
        # Buscar classificações do produtor
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__entrada', 'item__tipo_cafe').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({
                'success': False,
                'error': 'Nenhum lote classificado encontrado'
            })
        
        # Definir janela de horário comercial (09:00 às 17:00) do dia corrente
        agora = timezone.now()
        inicio = agora.replace(hour=9, minute=0, second=0, microsecond=0)
        fim = agora.replace(hour=17, minute=0, second=0, microsecond=0)
        
        # Se ainda não abriu (antes das 09:00), usar o dia útil anterior (simplificado)
        if agora < inicio:
            inicio = inicio - timedelta(days=1)
            fim = fim - timedelta(days=1)
        # Se já passou do fechamento, limitar ao fechamento
        elif agora > fim:
            pass  # 'fim' já está no fechamento de hoje
        else:
            fim = agora  # durante o pregão: até o horário atual
        
        # Buscar cotações reais do período para gerar série temporal com base nos dados
        from produto.models import CotacaoBolsa, CotacaoDolar
        
        cotacoes_bolsa = CotacaoBolsa.objects.filter(
            empresa=empresa,
            data_hora__gte=inicio,
            data_hora__lte=fim
        ).order_by('data_hora')
        
        cotacoes_dolar = CotacaoDolar.objects.filter(
            empresa=empresa,
            data_hora__gte=inicio,
            data_hora__lte=fim
        ).order_by('data_hora')
        
        # Gerar timestamps baseados nas cotações existentes + intervalos de 5 segundos
        timestamps = set()
        
        # Adicionar timestamps das cotações existentes
        for cotacao in cotacoes_bolsa:
            timestamps.add(cotacao.data_hora)
        for cotacao in cotacoes_dolar:
            timestamps.add(cotacao.data_hora)
            
        # Adicionar pontos intermediários a cada 5 segundos para mostrar mais oscilações
        current_time = inicio
        while current_time <= fim:
            timestamps.add(current_time)
            current_time += timedelta(seconds=5)
        
        # Converter para lista ordenada
        timestamps = sorted(list(timestamps))
        
        # Limitar a 1000 pontos para performance (cerca de 1h20min em intervalos de 5s)
        if len(timestamps) > 1000:
            # Pegar os últimos 1000 pontos
            timestamps = timestamps[-1000:]
        
        # Agrupar classificações por qualidade
        qualidades_dados = {}
        for classificacao in classificacoes:
            qualidade_nome = classificacao.qualidade.codigo
            if qualidade_nome not in qualidades_dados:
                qualidades_dados[qualidade_nome] = {
                    'classificacao': classificacao,
                    'diferencial': 0.0,  # default; será substituído pelo diferencial da qualidade
                    'percentual': 0,
                    'hora_abertura': '09:00',
                    'hora_fechamento': '17:00',
                    'dados': []
                }
                
                # Diferencial vive em QualidadeCafe desde Fase 4
                q = classificacao.qualidade
                if q.diferencial is not None:
                    qualidades_dados[qualidade_nome]['diferencial'] = float(q.diferencial)
                    qualidades_dados[qualidade_nome]['percentual'] = float(q.valor_percentual or 0)
                    qualidades_dados[qualidade_nome]['hora_abertura'] = str(q.hora_abertura_pregao or '09:00')
                    qualidades_dados[qualidade_nome]['hora_fechamento'] = str(q.hora_fechamento_pregao or '17:00')
        
        # Função para obter cotação mais próxima ou interpolar
        def obter_cotacao_timestamp(timestamp, cotacoes_lista, campo_valor='valor'):
            if not cotacoes_lista:
                return None
                
            # Buscar cotação exata ou mais próxima
            cotacao_exata = None
            for cotacao in cotacoes_lista:
                if cotacao.data_hora <= timestamp:
                    cotacao_exata = cotacao
                else:
                    break
            
            return getattr(cotacao_exata, campo_valor) if cotacao_exata else None
        
        # Calcular preços para cada timestamp e qualidade
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento):
            # Buscar cotações para o timestamp
            valor_bolsa = obter_cotacao_timestamp(timestamp, list(cotacoes_bolsa))
            valor_dolar = obter_cotacao_timestamp(timestamp, list(cotacoes_dolar))
            
            # Se não tiver cotações, usar as últimas disponíveis
            if valor_bolsa is None:
                valor_bolsa = cotacao_bolsa.valor if cotacao_bolsa else 300
            if valor_dolar is None:
                valor_dolar = cotacao_dolar.valor if cotacao_dolar else 5.5
            
            # Lógica de cálculo baseada no horário
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()  # 0=Segunda, 6=Domingo
            fim_de_semana = dia_semana >= 5  # Sábado e Domingo
            
            # Verificar se está fora do pregão
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            
            # Aplicar diferencial base
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100))
            
            # Cálculo do preço da saca (mesma lógica dos cards)
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            
            return max(preco_saca, 0)
        
        # Gerar dados da série temporal para cada qualidade
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460', '#D2691E', '#B8860B', '#DAA520']
        cor_index = 0
        
        for qualidade_nome, dados in qualidades_dados.items():
            serie_precos = []
            labels = []
            
            for timestamp in timestamps:
                preco = calcular_preco_temporal(
                    timestamp,
                    dados['diferencial'],
                    dados['percentual'],
                    dados['hora_abertura'],
                    dados['hora_fechamento']
                )
                serie_precos.append(round(preco, 2))
                labels.append(timestamp.strftime('%H:%M:%S'))
            
            cor_linha = cores[cor_index % len(cores)]
            datasets.append({
                'label': f'{qualidade_nome} - {dados["classificacao"].item.tipo_cafe.nome if dados["classificacao"].item.tipo_cafe else "N/A"}',
                'data': serie_precos,
                'borderColor': cor_linha,
                'backgroundColor': cor_linha + '20',  # transparência
                'borderWidth': 3,
                'fill': False,
                'tension': 0.4,
                'pointRadius': 2,
                'pointHoverRadius': 6,
                'pointBackgroundColor': cor_linha,
                'pointBorderColor': '#ffffff',
                'pointBorderWidth': 2
            })
            cor_index += 1
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [timestamp.strftime('%H:%M:%S') for timestamp in timestamps],
                'datasets': datasets,
                'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {fim.strftime("%d/%m %H:%M")}',
                'total_qualidades': len(datasets),
                'cotacao_base': {
                    'bolsa': float(cotacao_bolsa.valor),
                    'dolar': float(cotacao_dolar.valor)
                },
                'intervalo': '5 segundos',
                'total_pontos': len(timestamps)
            }
        })
        
    except Cliente.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Cliente não encontrado para o usuário'
        })
    except AttributeError as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro de configuração do usuário: {str(e)}'
        })
    except Exception as e:
        import traceback
        return JsonResponse({
            'success': False,
            'error': f'Erro interno: {str(e)}',
            'debug': traceback.format_exc() if settings.DEBUG else None
        })


@login_required
def ajax_oscilacao_saca_30min(request):
    """
    API para gerar dados de oscilação da saca com intervalo de 30 minutos
    """
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada'})
        
        empresa = request.user.perfil.empresa
        
        try:
            cliente = Cliente.objects.get(usuario=request.user)
        except Cliente.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Cliente não encontrado'})
        
        # Cotações atuais
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        # Janela de 24 horas
        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        
        # Buscar classificações do produtor
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        # Gerar timestamps a cada 30 minutos
        timestamps = []
        current = inicio
        while current <= agora:
            timestamps.append(current)
            current += timedelta(minutes=30)
        
        # Buscar cotações do período
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento, usar_base_fixa=False, valor_base_saca=None):
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            
            # Modo FIXO: usar valor base saca diretamente
            if usar_base_fixa and valor_base_saca:
                valor_base = float(valor_base_saca)
                if fora_pregao and percentual > 0:
                    valor_base = valor_base * (1 + percentual / 100)
                return max(valor_base, 0)
            
            # Modo DINÂMICO: cálculo normal com bolsa e dólar
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar) or cotacao_dolar.valor
            
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100))
            
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0)
        
        # Calcular dados para cada classificação
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            # Calcular diferencial com regras aplicadas
            classificacao.calcular_diferencial()
            diferencial = float(classificacao.diferencial_total)
            
            percentual = 0
            hora_abertura = '09:00'
            hora_fechamento = '17:00'
            usar_base_fixa = False
            valor_base_saca = None
            
            if classificacao.qualidade:
                q = classificacao.qualidade
                percentual = float(q.valor_percentual or 0)
                hora_abertura = str(q.hora_abertura_pregao or '09:00')
                hora_fechamento = str(q.hora_fechamento_pregao or '17:00')
                usar_base_fixa = bool(q.usar_base_saca_fixa)
                valor_base_saca = q.valor_base_saca

            serie_precos = []
            for ts in timestamps:
                preco = calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento, usar_base_fixa, valor_base_saca)
                serie_precos.append(round(preco, 2))
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [ts.strftime('%d/%m %H:%M') for ts in timestamps],
                'datasets': datasets
            },
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {agora.strftime("%d/%m %H:%M")}',
            'intervalo': '30 minutos'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_oscilacao_saca_1h(request):
    """
    API para gerar dados de oscilação da saca com intervalo de 1 hora
    """
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada'})
        
        empresa = request.user.perfil.empresa
        
        try:
            cliente = Cliente.objects.get(usuario=request.user)
        except Cliente.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Cliente não encontrado'})
        
        # Cotações atuais
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        # Janela de 24 horas
        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        
        # Buscar classificações do produtor
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        # Gerar timestamps a cada 1 hora
        timestamps = []
        current = inicio
        while current <= agora:
            timestamps.append(current)
            current += timedelta(hours=1)
        
        # Buscar cotações do período
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento, usar_base_fixa=False, valor_base_saca=None):
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            
            # Modo FIXO: usar valor base saca diretamente
            if usar_base_fixa and valor_base_saca:
                valor_base = float(valor_base_saca)
                if fora_pregao and percentual > 0:
                    valor_base = valor_base * (1 + percentual / 100)
                return max(valor_base, 0)
            
            # Modo DINÂMICO: cálculo normal com bolsa e dólar
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar) or cotacao_dolar.valor
            
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100))
            
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0)
        
        # Calcular dados para cada classificação
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            # Calcular diferencial com regras aplicadas
            classificacao.calcular_diferencial()
            diferencial = float(classificacao.diferencial_total)
            
            percentual = 0
            hora_abertura = '09:00'
            hora_fechamento = '17:00'
            usar_base_fixa = False
            valor_base_saca = None
            
            if classificacao.qualidade:
                q = classificacao.qualidade
                percentual = float(q.valor_percentual or 0)
                hora_abertura = str(q.hora_abertura_pregao or '09:00')
                hora_fechamento = str(q.hora_fechamento_pregao or '17:00')
                usar_base_fixa = bool(q.usar_base_saca_fixa)
                valor_base_saca = q.valor_base_saca

            serie_precos = []
            for ts in timestamps:
                preco = calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento, usar_base_fixa, valor_base_saca)
                serie_precos.append(round(preco, 2))
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [ts.strftime('%d/%m %H:%M') for ts in timestamps],
                'datasets': datasets
            },
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {agora.strftime("%d/%m %H:%M")}',
            'intervalo': '1 hora'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_oscilacao_saca_diario(request):
    """
    API para gerar dados de oscilação da saca com valores de fechamento diário (últimos 30 dias)
    O valor de cada dia é o valor calculado no horário de fechamento do pregão (17:00)
    """
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta, datetime, time
    from django.utils import timezone

    try:
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada'})
        
        empresa = request.user.perfil.empresa
        
        try:
            cliente = Cliente.objects.get(usuario=request.user)
        except Cliente.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Cliente não encontrado'})
        
        # Buscar classificações do produtor
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        # Janela de 30 dias
        agora = timezone.now()
        inicio = agora - timedelta(days=30)
        
        # Gerar lista de datas (últimos 30 dias)
        datas = []
        current = inicio.date()
        while current <= agora.date():
            datas.append(current)
            current += timedelta(days=1)
        
        # Buscar todas as cotações do período
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        
        def obter_cotacao_fechamento(data, cotacoes_lista, hora_fechamento='17:00'):
            """Obtém a cotação mais próxima do horário de fechamento do pregão"""
            if not cotacoes_lista:
                return None
            
            # Converter hora_fechamento para time object
            hora_parts = hora_fechamento.split(':')
            hora_fecha = time(int(hora_parts[0]), int(hora_parts[1]))
            
            # Datetime do fechamento do pregão naquele dia
            fechamento_datetime = timezone.make_aware(
                datetime.combine(data, hora_fecha)
            )
            
            # Buscar cotação mais próxima (antes ou igual ao fechamento)
            cotacao_final = None
            for cot in cotacoes_lista:
                if cot.data_hora.date() <= data:
                    if cot.data_hora <= fechamento_datetime:
                        cotacao_final = cot
                    elif cot.data_hora.date() < data:
                        cotacao_final = cot
            
            return float(cotacao_final.valor) if cotacao_final else None
        
        def calcular_preco_fechamento(data, diferencial_base, ajustes_regras, hora_fechamento='17:00'):
            """Calcula o preço da saca no fechamento do pregão"""
            valor_bolsa = obter_cotacao_fechamento(data, cotacoes_bolsa, hora_fechamento)
            valor_dolar = obter_cotacao_fechamento(data, cotacoes_dolar, hora_fechamento)
            
            if valor_bolsa is None or valor_dolar is None:
                return None
            
            # Durante o pregão (fechamento), não aplica percentual adicional
            taxa_manual = 1.3228
            resultado1 = max(valor_bolsa - float(diferencial_base), 0)
            resultado2 = resultado1 * taxa_manual
            valor_base_saca = resultado2 * valor_dolar
            # Aplicar ajustes das regras em R$
            preco_saca = valor_base_saca + float(ajustes_regras)
            return max(preco_saca, 0)
        
        # Calcular dados para cada classificação
        datasets = []
        cores = ['#BC9B5F', '#1A1D35', '#8B4513', '#A0522D', '#CD853F']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            # Calcular diferencial com regras aplicadas
            classificacao.calcular_diferencial()
            diferencial_base = float(classificacao.diferencial_base)
            ajustes_regras = float(classificacao.ajustes_regras)
            
            hora_fechamento = '17:00'
            
            if classificacao.qualidade:
                hora_fechamento = str(classificacao.qualidade.hora_fechamento_pregao or '17:00')

            serie_precos = []
            for data in datas:
                preco = calcular_preco_fechamento(data, diferencial_base, ajustes_regras, hora_fechamento)
                serie_precos.append(round(preco, 2) if preco is not None else None)
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.3,
                'spanGaps': True
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [d.strftime('%d/%m') for d in datas],
                'datasets': datasets,
                'total_dias': len(datas)
            },
            'periodo': f'{inicio.strftime("%d/%m/%Y")} - {agora.strftime("%d/%m/%Y")}',
            'intervalo': 'diário'
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})

    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        # Verificar empresa do usuário
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada'})
        
        empresa = request.user.perfil.empresa
        
        # Buscar cliente vinculado ao usuário
        try:
            cliente = Cliente.objects.get(usuario=request.user)
        except Cliente.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Cliente não encontrado para o usuário'})
        
        # Cotações atuais
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        # Qualidade alvo (primeira classificação do produtor)
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado encontrado'})
        
        qualidade_alvo = classificacoes.first().qualidade
        
        # Diferencial/percentual e horários
        diferencial = 0.0
        percentual = 0.0
        hora_abertura = '09:00'
        hora_fechamento = '17:00'
        if qualidade_alvo and qualidade_alvo.diferencial is not None:
            diferencial = float(qualidade_alvo.diferencial)
            percentual = float(qualidade_alvo.valor_percentual or 0)
            hora_abertura = str(qualidade_alvo.hora_abertura_pregao or '09:00')
            hora_fechamento = str(qualidade_alvo.hora_fechamento_pregao or '17:00')
        
        # Janela de 24 horas
        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        fim = agora
        
        # Listas de cotações no período
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=fim
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=fim
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista, campo_valor='valor'):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return getattr(cotacao_exata, campo_valor) if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento):
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa)
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar)
            if valor_bolsa is None:
                valor_bolsa = cotacao_bolsa.valor if cotacao_bolsa else 300
            if valor_dolar is None:
                valor_dolar = cotacao_dolar.valor if cotacao_dolar else 5.5
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100.0))
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0.0)
        
        # Timestamps em passos de 5s (limitado para performance)
        timestamps = []
        current_time = inicio
        while current_time <= fim:
            timestamps.append(current_time)
            current_time += timedelta(seconds=5)
        if len(timestamps) > 600:
            timestamps = timestamps[-600:]
        
        serie = [
            {
                'timestamp': ts.isoformat(),
                'valor_saca': round(
                    calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento), 2
                )
            }
            for ts in timestamps
        ]
        
        return JsonResponse({
            'success': True,
            'data': serie,
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {fim.strftime("%d/%m %H:%M")}',
            'qualidade': getattr(qualidade_alvo, 'codigo', None)
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro interno: {str(e)}'})

@login_required
def ajax_cotacoes_atuais(request):
    """
    API para buscar cotações atuais e dados históricos para mini-gráficos
    Retorna dados do dia atual em intervalos de 2 em 2 horas (08h, 10h, 12h, 14h, 16h, 18h)
    """
    from produto.models import CotacaoBolsa, CotacaoDolar
    from datetime import timedelta, datetime, time
    from django.utils import timezone
    
    try:
        # Verificar empresa do usuário
        if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
            return JsonResponse({
                'success': False,
                'error': 'Usuário não possui empresa vinculada'
            })
        
        empresa = request.user.perfil.empresa
        
        # Buscar cotações atuais
        cotacao_bolsa = CotacaoBolsa.objects.filter(
            empresa=empresa
        ).order_by('-data_hora').first()
        
        cotacao_dolar = CotacaoDolar.objects.filter(
            empresa=empresa
        ).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({
                'success': False, 
                'error': 'Cotações não disponíveis'
            })
        
        # Definir intervalos de 2 em 2 horas para o dia de hoje (horário comercial)
        agora = timezone.now()
        inicio_dia = agora.replace(hour=8, minute=0, second=0, microsecond=0)
        intervalos_horas = [8, 10, 12, 14, 16, 18]
        
        # Buscar cotações do dia de hoje
        cotacoes_dolar_hoje = list(CotacaoDolar.objects.filter(
            empresa=empresa,
            data_hora__date=agora.date()
        ).order_by('data_hora').values('data_hora', 'valor'))
        
        cotacoes_bolsa_hoje = list(CotacaoBolsa.objects.filter(
            empresa=empresa,
            data_hora__date=agora.date()
        ).order_by('data_hora').values('data_hora', 'valor'))
        
        def obter_valor_intervalo(cotacoes_lista, hora_inicio, hora_fim):
            """Busca a última cotação dentro do intervalo de 2 horas"""
            valor = None
            for cot in cotacoes_lista:
                hora_cotacao = cot['data_hora'].hour
                if hora_inicio <= hora_cotacao < hora_fim:
                    valor = cot['valor']
            return valor
        
        # Gerar dados para cada intervalo de 2 horas
        dados_dolar = []
        dados_bolsa = []
        
        for i, hora in enumerate(intervalos_horas):
            hora_fim = hora + 2 if i < len(intervalos_horas) - 1 else 20
            hora_atual = agora.hour
            
            # Só incluir intervalos que já passaram ou estão em andamento
            if hora <= hora_atual:
                valor_dolar = obter_valor_intervalo(cotacoes_dolar_hoje, hora, hora_fim)
                valor_bolsa = obter_valor_intervalo(cotacoes_bolsa_hoje, hora, hora_fim)
                
                # Se não houver valor no intervalo, usar o último conhecido
                if valor_dolar is None and dados_dolar:
                    valor_dolar = dados_dolar[-1]['value']
                elif valor_dolar is None:
                    valor_dolar = float(cotacao_dolar.valor)
                    
                if valor_bolsa is None and dados_bolsa:
                    valor_bolsa = dados_bolsa[-1]['value']
                elif valor_bolsa is None:
                    valor_bolsa = float(cotacao_bolsa.valor)
                
                timestamp = inicio_dia.replace(hour=hora)
                
                dados_dolar.append({
                    'date': timestamp.isoformat(),
                    'value': float(valor_dolar),
                    'label': f'{hora:02d}h'
                })
                
                dados_bolsa.append({
                    'date': timestamp.isoformat(),
                    'value': float(valor_bolsa),
                    'label': f'{hora:02d}h'
                })
        
        return JsonResponse({
            'success': True,
            'data': {
                'cotacao_bolsa': float(cotacao_bolsa.valor),
                'cotacao_dolar': float(cotacao_dolar.valor),
                'ultima_atualizacao': cotacao_bolsa.data_hora.isoformat()
            },
            'historico_dolar': dados_dolar,
            'historico_bolsa': dados_bolsa
        })
        
    except AttributeError as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro de configuração do usuário: {str(e)}'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro interno: {str(e)}'
        })


def calcular_ajustes_regras_em_reais(classificacao) -> 'Decimal':
    """Calcula a soma dos ajustes das regras de preço de uma classificação em R$/saca.

    Algoritmo específico do dashboard do produtor (ajax_precos_lotes_produtor). Difere
    dos outros cálculos em dois pontos:
      - Faz matching TOLERANTE de bebidas (lowercase, split por '/' e '-', aceita
        nome ou código, aceita JSONField legado `bebida` além do M2M `bebidas_tipos`).
      - Aplica regras tipo BEBIDA tanto via `bebidas_aplicaveis` M2M quanto via
        `bebida_valor` (campo legado).

    Esta função foi extraída do closure em `ajax_precos_lotes_produtor` para ficar
    testável em isolamento. Migração ao serviço central `produto.services.regras`
    fica para Fase 2, quando o JSONField `bebida` DEPRECATED for removido — a
    lógica tolerante deixa de ser necessária.
    """
    from decimal import Decimal

    if not classificacao.qualidade_id:
        return Decimal('0')

    ajustes_totais = Decimal('0')
    regras = classificacao.qualidade.regras_preco.filter(ativo=True)

    bebidas_tipos_qs = list(classificacao.bebidas_tipos.all()) if classificacao.pk else []
    bebidas_json = []
    try:
        bebidas_json = list(getattr(classificacao, 'bebida', None) or [])
    except Exception:
        bebidas_json = []

    bebidas_codigos = []
    bebidas_tokens_lower = set()

    for b in bebidas_tipos_qs:
        codigo = getattr(b, 'codigo', None)
        nome = getattr(b, 'nome', None)
        if codigo:
            bebidas_codigos.append(codigo)
            bebidas_tokens_lower.add(str(codigo).strip().lower())
        if nome:
            bebidas_tokens_lower.add(str(nome).strip().lower())

    for item in bebidas_json:
        if isinstance(item, str):
            raw = item.strip()
            if raw:
                bebidas_tokens_lower.add(raw.lower())
                for part in raw.replace('-', '/').split('/'):
                    part = part.strip()
                    if part:
                        bebidas_tokens_lower.add(part.lower())
        elif isinstance(item, dict):
            codigo = (item.get('codigo') or '').strip()
            nome = (item.get('nome') or '').strip()
            if codigo:
                bebidas_codigos.append(codigo)
                bebidas_tokens_lower.add(codigo.lower())
            if nome:
                bebidas_tokens_lower.add(nome.lower())
                for part in nome.replace('-', '/').split('/'):
                    part = part.strip()
                    if part:
                        bebidas_tokens_lower.add(part.lower())

    CAMPOS_DA_CLASSIFICACAO = {
        'PENEIRA': classificacao.peneira_17,
        'CATACAO': classificacao.catacao,
        'FUNDO': classificacao.fundo,
        'BROCA': classificacao.broca,
        'IMPUREZA': classificacao.impureza,
        'CATACAO_TOTAL': classificacao.catacao_total,
    }

    for regra in regras:
        # Regras BEBIDA: desde Fase 3 o modo decide o que fazer (antes era
        # inferido de tipo_regra + eh_progressiva).
        if regra.modo == 'BEBIDA':
            if regra.bebidas_aplicaveis.exists():
                codigos_regra = set(
                    str(c).strip().lower()
                    for c in regra.bebidas_aplicaveis.values_list('codigo', flat=True)
                )
                if any(cod.lower() in codigos_regra for cod in bebidas_codigos):
                    ajustes_totais += regra.ajuste_preco
            continue

        # FAIXA / PROGRESSIVA: filtro por bebidas_aplicaveis (escopo de aplicação)
        if regra.bebidas_aplicaveis.exists():
            regras_codigos_lower = set(
                str(c).strip().lower() for c in regra.bebidas_aplicaveis.values_list('codigo', flat=True)
            )
            if not any(cod.lower() in regras_codigos_lower for cod in bebidas_codigos):
                continue

        valor = CAMPOS_DA_CLASSIFICACAO.get(regra.campo_classificacao)
        if not regra.aplica_regra(valor):
            continue

        if regra.modo == 'PROGRESSIVA':
            ajustes_totais += regra.calcular_ajuste_progressivo(valor)
        else:  # FAIXA
            ajustes_totais += regra.ajuste_preco

    return ajustes_totais


@login_required
@produtor_required
def ajax_precos_lotes_produtor(request):
    """Retorna o valor por saca (backend) para os cards do dashboard do produtor.

    Importante: este endpoint replica as MESMAS regras usadas na simulação refatorada:
    - modo fixo (base saca fixa) com regras de pregão
    - modo dinâmico (bolsa/dólar/diferencial) com regras de pregão
    - regras de qualidade aplicadas como ajuste direto em R$/saca

    Query params:
      - ids: lista separada por vírgula de UUIDs de ClassificacaoCafe
    """
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from decimal import Decimal
    from datetime import time
    from django.utils import timezone

    ids_param = (request.GET.get('ids') or '').strip()
    ids = [s.strip() for s in ids_param.split(',') if s.strip()]

    if not ids:
        return JsonResponse({'success': False, 'error': 'Parâmetro ids é obrigatório'})

    # Empresa do usuário
    if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
        return JsonResponse({'success': False, 'error': 'Usuário não possui empresa vinculada'})

    empresa = request.user.perfil.empresa

    # Garantir que o usuário é de fato o produtor dono das classificações
    try:
        cliente = Cliente.objects.get(usuario=request.user)
    except Cliente.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cliente não encontrado para o usuário'})

    cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
    cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()

    if not cotacao_bolsa or not cotacao_dolar:
        return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})

    # Buscar classificações do produtor apenas (evita vazamento multi-tenant)
    classificacoes = ClassificacaoCafe.objects.filter(
        id__in=ids,
        empresa=empresa,
        item__entrada__produtor=cliente,
    ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos', 'qualidade__regras_preco')

    precos = {}

    # Mesma taxa usada no sistema (mantida igual à existente)
    taxa_manual = Decimal('1.3228')

    agora = timezone.localtime()

    for c in classificacoes:
        valor_percentual = Decimal('0')
        hora_abertura = time(9, 0)
        hora_fechamento = time(17, 0)
        usar_base_saca_fixa = False
        valor_base_saca = None
        diferencial_base_cents_lb = Decimal('0')

        if c.qualidade_id:
            q = c.qualidade
            valor_percentual = q.valor_percentual or Decimal('0')
            hora_abertura = q.hora_abertura_pregao or hora_abertura
            hora_fechamento = q.hora_fechamento_pregao or hora_fechamento
            usar_base_saca_fixa = bool(q.usar_base_saca_fixa)
            valor_base_saca = q.valor_base_saca
            diferencial_base_cents_lb = Decimal(str(q.diferencial or 0))

        # Apenas para badge/UI
        dia_semana = agora.weekday()  # 0=seg, 6=dom
        fim_de_semana = dia_semana >= 5
        fora_pregao = fim_de_semana or (agora.time() < hora_abertura) or (agora.time() > hora_fechamento)

        # === CÁLCULO CORRETO: Modo Fixo vs Dinâmico ===
        # REGRA:
        # - Modo Fixo (usar_base_saca_fixa=True + valor_base_saca != None):
        #     valor_saca = valor_base_saca (com pregão) + ajustes_regras (R$/saca)
        #     NÃO usa bolsa, NÃO usa dólar, NÃO usa diferencial
        # - Modo Dinâmico:
        #     diferencial_aplicado = diferencial_base (cents/lb) com pregão
        #     valor_saca_base = (bolsa - diferencial_aplicado) * taxa * dolar
        #     valor_saca = valor_saca_base + ajustes_regras (R$/saca)
        
        from produto.services import aplicar_logica_horario_pregao
        
        ajustes_regras_rs = calcular_ajustes_regras_em_reais(c)
        
        if usar_base_saca_fixa and valor_base_saca is not None:
            # MODO FIXO: usa valor fixo como base, aplica pregão, depois soma regras
            modo_calculo = 'fixo'
            valor_base_com_pregao = aplicar_logica_horario_pregao(
                Decimal(str(valor_base_saca)),
                Decimal(str(valor_percentual or 0)),
                hora_abertura,
                hora_fechamento,
            )
            valor_saca_final = valor_base_com_pregao + ajustes_regras_rs
            diferencial_aplicado = Decimal('0')  # Não usa diferencial no modo fixo
        else:
            # MODO DINÂMICO: calcula com bolsa, dólar e diferencial
            modo_calculo = 'dinamico'
            diferencial_aplicado = aplicar_logica_horario_pregao(
                diferencial_base_cents_lb,  # diff_obj.diferencial (cents/lb)
                Decimal(str(valor_percentual or 0)),
                hora_abertura,
                hora_fechamento,
            )
            resultado1 = Decimal(str(cotacao_bolsa.valor)) - diferencial_aplicado
            if resultado1 < 0:
                resultado1 = Decimal('0')
            resultado2 = resultado1 * taxa_manual
            valor_saca_base = resultado2 * Decimal(str(cotacao_dolar.valor))
            valor_saca_final = valor_saca_base + ajustes_regras_rs
        
        if valor_saca_final < 0:
            valor_saca_final = Decimal('0')

        precos[str(c.id)] = {
            'valor_saca': float(valor_saca_final),
            'fora_pregao': bool(fora_pregao),
            'percentual': float(valor_percentual or 0),
            'modo_calculo': modo_calculo,
            # Debug info
            'debug': {
                'qualidade': getattr(getattr(c, 'qualidade', None), 'codigo', None),
                'usar_base_saca_fixa': bool(usar_base_saca_fixa),
                'valor_base_saca_config': float(valor_base_saca) if valor_base_saca is not None else None,
                'diferencial_base_cents_lb': float(diferencial_base_cents_lb),
                'diferencial_aplicado_cents_lb': float(diferencial_aplicado),
                'ajustes_regras_rs': float(ajustes_regras_rs),
                'valor_saca_final': float(valor_saca_final),
                'bebidas_json': list(getattr(c, 'bebida', None) or []),
                'bebidas_tipos': list(c.bebidas_tipos.values_list('codigo', flat=True)),
            },
        }

    return JsonResponse({
        'success': True,
        'data': {
            'cotacao_bolsa': float(cotacao_bolsa.valor),
            'cotacao_dolar': float(cotacao_dolar.valor),
            'ultima_atualizacao': cotacao_bolsa.data_hora.isoformat(),
            'precos': precos,
        }
    })



@login_required
def ajax_search_users(request):
    """
    Busca AJAX para usuários disponíveis
    """
    term = request.GET.get('term', '')
    
    if len(term) < 2:
        return JsonResponse({'results': []})
    
    users = User.objects.filter(
        models.Q(username__icontains=term) |
        models.Q(first_name__icontains=term) |
        models.Q(last_name__icontains=term) |
        models.Q(email__icontains=term),
        is_active=True,
        cliente__isnull=True  # Apenas usuários sem cliente vinculado
    )[:10]
    
    results = []
    for user in users:
        results.append({
            'id': user.id,
            'text': f'{user.get_full_name()} ({user.username}) - {user.email}'
        })
    
    return JsonResponse({'results': results})


@login_required
def ajax_buscar_cep(request):
    """
    Buscar dados de endereço por CEP via API ViaCEP
    """
    cep = request.GET.get('cep', '').replace('-', '').replace('.', '')
    
    if len(cep) != 8 or not cep.isdigit():
        return JsonResponse({
            'success': False,
            'error': 'CEP deve conter exatamente 8 dígitos numéricos'
        })
    
    try:
        # Buscar na API do ViaCEP
        response = requests.get(f'https://viacep.com.br/ws/{cep}/json/', timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            
            if 'erro' in data:
                return JsonResponse({
                    'success': False,
                    'error': 'CEP não encontrado'
                })
            
            return JsonResponse({
                'success': True,
                'data': {
                    'logradouro': data.get('logradouro', ''),
                    'bairro': data.get('bairro', ''),
                    'cidade': data.get('localidade', ''),
                    'estado': data.get('uf', ''),
                    'cep_formatado': f"{cep[:5]}-{cep[5:]}"
                }
            })
        else:
            return JsonResponse({
                'success': False,
                'error': 'Erro ao consultar CEP'
            })
            
    except requests.RequestException:
        return JsonResponse({
            'success': False,
            'error': 'Erro de conexão ao consultar CEP'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Erro interno: {str(e)}'
        })


@method_decorator([never_cache, produtor_required], name='dispatch')
class ProdutorDashboardView(ListView):
    """
    Dashboard exclusivo para produtores de café
    """
    template_name = 'clientes/produtor_dashboard.html'
    context_object_name = 'recent_entries'
    paginate_by = 5
    
    def get_queryset(self):
        # Importar aqui para evitar import circular
        from produto.models import EntradaCafe
        
        # Buscar cliente vinculado ao usuário
        try:
            cliente = Cliente.objects.get(usuario=self.request.user)
            return EntradaCafe.objects.filter(
                produtor=cliente
            ).select_related(
                'armazem'
            ).order_by('-data_entrada')[:5]
        except Cliente.DoesNotExist:
            return EntradaCafe.objects.none()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Importar aqui para evitar import circular
        from produto.models import EntradaCafe, ItemEntradaCafe, CotacaoBolsa, CotacaoDolar, NoticiaCafe, ClassificacaoCafe
        
        # Buscar cliente vinculado ao usuário
        try:
            cliente = Cliente.objects.get(usuario=self.request.user)
            
            # Calcular estatísticas do produtor
            entradas = EntradaCafe.objects.filter(produtor=cliente)
            
            total_entradas = entradas.count()
            total_sacas = sum(entrada.total_sacas or 0 for entrada in entradas)
            peso_total = sum(entrada.total_peso or 0 for entrada in entradas)
            
            # Valor estimado baseado na cotação atual
            cotacao_atual = CotacaoBolsa.objects.filter(
                empresa=self.request.user.perfil.empresa
            ).first()
            valor_estimado = 0
            if cotacao_atual and total_sacas:
                valor_estimado = float(cotacao_atual.valor) * float(total_sacas)
            
            context['stats'] = {
                'total_entradas': total_entradas,
                'total_sacas': total_sacas,
                'peso_total': peso_total,
                'valor_estimado': valor_estimado,
            }
            
            # Buscar cotações da bolsa para o gráfico (últimas 12)
            cotacoes_bolsa = CotacaoBolsa.objects.filter(
                empresa=self.request.user.perfil.empresa
            ).order_by('-data_hora')[:12]
            
            # Inverter para ordem cronológica no gráfico
            cotacoes_bolsa = list(reversed(cotacoes_bolsa))
            
            # Cotação atual e variação
            cotacao_atual_valor = cotacoes_bolsa[-1].valor if cotacoes_bolsa else 0
            variacao = 0
            if len(cotacoes_bolsa) >= 2:
                variacao = float(cotacoes_bolsa[-1].valor) - float(cotacoes_bolsa[-2].valor)
            
            # Buscar cotação do dólar atual
            cotacao_dolar = CotacaoDolar.objects.filter(
                empresa=self.request.user.perfil.empresa
            ).order_by('-data_hora').first()
            cotacao_dolar_valor = cotacao_dolar.valor if cotacao_dolar else 0
            
            # Classificações do café do produtor com dados de cotação
            classificacoes = ClassificacaoCafe.objects.filter(
                item__entrada__produtor=cliente
            ).select_related('item__tipo_cafe', 'item__entrada', 'qualidade').prefetch_related('bebidas_tipos').order_by('-criado_em')[:3]
            
            # Preparar dados para cálculo no frontend
            classificacoes_com_preco = []
            for classificacao in classificacoes:
                # Calcular diferencial aplicando regras de preço
                classificacao.calcular_diferencial()
                classificacao.save(update_fields=['diferencial_base', 'ajustes_regras', 'diferencial_total'])
                
                # Usar diferencial_total que já inclui base + ajustes das regras
                diferencial_valor = classificacao.diferencial_total
                percentual_valor = Decimal("0")
                hora_abertura = None
                hora_fechamento = None
                
                if classificacao.qualidade:
                    q = classificacao.qualidade
                    percentual_valor = q.valor_percentual or Decimal("0")
                    hora_abertura = q.hora_abertura_pregao
                    hora_fechamento = q.hora_fechamento_pregao
                    usar_base_saca_fixa = bool(q.usar_base_saca_fixa)
                    valor_base_saca = q.valor_base_saca
                else:
                    usar_base_saca_fixa = False
                    valor_base_saca = None
                
                classificacoes_com_preco.append({
                    'classificacao': classificacao,
                    'diferencial': float(diferencial_valor),
                    'diferencial_base': float(classificacao.diferencial_base),
                    'ajustes_regras': float(classificacao.ajustes_regras),
                    'percentual': float(percentual_valor),
                    'hora_abertura': hora_abertura,
                    'hora_fechamento': hora_fechamento,
                    # Novos campos para modo fixo
                    'usar_base_saca_fixa': usar_base_saca_fixa,
                    'valor_base_saca': float(valor_base_saca) if valor_base_saca else None,
                })
            
            context.update({
                'cotacao_atual': cotacao_atual_valor,
                'variacao_bolsa': variacao,
                'cotacao_dolar': cotacao_dolar_valor,
                'cotacoes_grafico': [
                    {
                        'data': cotacao.data_hora.strftime('%d/%m'),
                        'valor': float(cotacao.valor)
                    } for cotacao in cotacoes_bolsa
                ],
                # Notícias recentes
                'noticias': NoticiaCafe.objects.filter(
                    empresa=self.request.user.perfil.empresa
                ).order_by('-data_publicacao')[:5],
                
                # Classificações com dados de preço
                'classificacoes_com_preco': classificacoes_com_preco,
            })
            
        except Cliente.DoesNotExist:
            # Usuário não tem cliente vinculado
            context.update({
                'stats': {
                    'total_entradas': 0,
                    'total_sacas': 0,
                    'peso_total': 0,
                    'valor_estimado': 0,
                },
                'cotacao_atual': 0,
                'variacao_bolsa': 0,
                'cotacao_dolar': 0,
                'cotacoes_grafico': [],
                'noticias': [],
                'classificacoes': [],
            })
            messages.warning(
                self.request,
                'Seu usuário ainda não foi vinculado a um perfil de cliente. Contate o administrador.'
            )

        empresa_perfil = getattr(getattr(self.request.user, 'perfil', None), 'empresa', None)
        context['whatsapp_numero'] = getattr(empresa_perfil, 'whatsapp', '') or ''

        # Circuit Break — bloqueio visual de envio de propostas
        context['circuit_break_ativo'] = bool(
            empresa_perfil and not empresa_perfil.aceita_propostas
        )
        context['circuit_break_motivo'] = (
            empresa_perfil.circuit_break_motivo if empresa_perfil else ''
        )

        # Boletim Bellagio em destaque (mais recente publicado)
        from produto.models import BoletimBellagio
        if empresa_perfil:
            context['boletim_destaque'] = (
                BoletimBellagio.objects
                .filter(empresa=empresa_perfil, ativo=True)
                .order_by('-data_publicacao')
                .first()
            )
        else:
            context['boletim_destaque'] = None

        return context


# =============================================================================
# Simulador de preço para produtor — usa o service `produto.services.simular_preco`
# como fonte única do cálculo, garantindo paridade com o simulador admin.
# =============================================================================

def _qualidade_para_dict(qualidade):
    """Serializa uma QualidadeCafe para os campos *_padrao usados pelo lado esquerdo."""
    return {
        'id': str(qualidade.id),
        'codigo': qualidade.codigo,
        'descricao': qualidade.descricao or '',
        'usar_base_saca_fixa': bool(qualidade.usar_base_saca_fixa),
        'valor_base_saca': float(qualidade.valor_base_saca) if qualidade.valor_base_saca is not None else None,
        'peneira_17_padrao': float(qualidade.peneira_17_padrao) if qualidade.peneira_17_padrao is not None else None,
        'catacao_padrao': float(qualidade.catacao_padrao) if qualidade.catacao_padrao is not None else None,
        'fundo_padrao': float(qualidade.fundo_padrao) if qualidade.fundo_padrao is not None else None,
        'broca_padrao': float(qualidade.broca_padrao) if qualidade.broca_padrao is not None else None,
        'impureza_padrao': float(qualidade.impureza_padrao) if qualidade.impureza_padrao is not None else None,
        'bebidas_padrao': list(qualidade.bebidas_padrao.values_list('codigo', flat=True)),
    }


def _resultado_simular_para_dict(r):
    """Converte o dict do service para JSON-friendly (Decimal → float)."""
    return {
        'preco_saca': float(r['proposta']),
        'diferencial_aplicado': float(r['diferencial_aplicado']),
        'ajustes_regras': float(r['ajustes_regras']),
        'resultado1': float(r['resultado1']),
        'resultado2': float(r['resultado2']),
        'modo_calculo': r['modo_calculo'],
        'fora_pregao': bool(r['fora_pregao']),
    }


def _carregar_lote_do_produtor(request, lote_id):
    """Recupera o ItemEntradaCafe garantindo ownership e multi-tenant.

    Retorna (lote, cliente, empresa) ou (None, None, None) quando não encontrado.
    """
    from produto.models import ItemEntradaCafe

    if not hasattr(request.user, 'perfil') or not request.user.perfil.empresa:
        return None, None, None

    empresa = request.user.perfil.empresa
    try:
        cliente = Cliente.objects.get(usuario=request.user)
    except Cliente.DoesNotExist:
        return None, None, None

    try:
        lote = ItemEntradaCafe.objects.select_related('entrada__produtor', 'tipo_cafe').get(
            id=lote_id,
            empresa=empresa,
            entrada__produtor=cliente,
        )
    except ItemEntradaCafe.DoesNotExist:
        return None, cliente, empresa

    return lote, cliente, empresa


@produtor_required
def produtor_simular_lote(request, lote_id):
    """Renderiza a tela de simulação para um lote do produtor.

    Diferente do dashboard, aqui o produtor escolhe o padrão Bellagio e digita
    os atributos do café — todos começam em branco (sem usar a ClassificacaoCafe).
    """
    from produto.models import (
        CotacaoBolsa, CotacaoDolar, ItemEntradaCafe, QualidadeCafe, TipoCafe,
    )

    lote, cliente, empresa = _carregar_lote_do_produtor(request, lote_id)
    if cliente is None:
        messages.error(request, 'Cliente não encontrado para o usuário.')
        return redirect('clientes:produtor_dashboard')
    if lote is None:
        messages.error(request, 'Lote não encontrado ou indisponível.')
        return redirect('clientes:produtor_dashboard')

    qualidades = list(
        QualidadeCafe.objects.filter(empresa=empresa, ativo=True)
        .prefetch_related('bebidas_padrao')
        .order_by('codigo')
    )
    tipos_bebida = list(
        TipoCafe.objects.filter(empresa=empresa).order_by('codigo')
    )
    lotes_do_produtor = list(
        ItemEntradaCafe.objects.filter(empresa=empresa, entrada__produtor=cliente)
        .select_related('entrada')
        .order_by('-entrada__data_entrada', '-criado_em')
    )

    cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
    cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()

    context = {
        'lote': lote,
        'lotes_do_produtor': lotes_do_produtor,
        'qualidades': qualidades,
        'qualidades_json': [_qualidade_para_dict(q) for q in qualidades],
        'tipos_bebida': tipos_bebida,
        'cotacao_bolsa': cotacao_bolsa,
        'cotacao_dolar': cotacao_dolar,
    }
    return render(request, 'clientes/produtor_simular_lote.html', context)


def _parse_payload_simulacao(request):
    """Extrai e normaliza o payload comum dos endpoints AJAX de simulação.

    Retorna (data, erro). Quando há erro, `data` é None e `erro` é uma tupla
    (mensagem, status_http).
    """
    import json

    if request.method != 'POST':
        return None, ('Método não permitido', 405)

    try:
        body = json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        return None, ('Payload JSON inválido', 400)

    lote_id = body.get('lote_id')
    qualidade_id = body.get('qualidade_id')
    if not lote_id:
        return None, ('lote_id é obrigatório', 400)

    produtor_inputs = body.get('produtor') or {}

    def _to_decimal(valor):
        if valor in (None, '', []):
            return None
        try:
            return Decimal(str(valor))
        except (TypeError, ValueError):
            return None

    bebidas = produtor_inputs.get('bebidas') or []
    if not isinstance(bebidas, list):
        bebidas = []
    bebidas_codigos = [str(b) for b in bebidas if str(b).strip()]

    return {
        'lote_id': lote_id,
        'qualidade_id': qualidade_id,
        'peneira_17': _to_decimal(produtor_inputs.get('peneira_17')),
        'catacao': _to_decimal(produtor_inputs.get('catacao')),
        'fundo': _to_decimal(produtor_inputs.get('fundo')),
        'broca': _to_decimal(produtor_inputs.get('broca')),
        'impureza': _to_decimal(produtor_inputs.get('impureza')),
        'bebidas_codigos': bebidas_codigos,
    }, None


@produtor_required
def ajax_simular_preco_produtor(request):
    """Recalcula em tempo real o preço para a tela de simulação do produtor.

    Chama `produto.services.simular_preco(...)` duas vezes: uma com os atributos
    *_padrao da QualidadeCafe (lado padrão) e outra com os inputs do produtor.
    """
    from produto.models import CotacaoBolsa, CotacaoDolar, QualidadeCafe
    from produto.services import simular_preco, TAXA_MANUAL_PADRAO

    data, erro = _parse_payload_simulacao(request)
    if erro:
        return JsonResponse({'success': False, 'error': erro[0]}, status=erro[1])

    lote, cliente, empresa = _carregar_lote_do_produtor(request, data['lote_id'])
    if cliente is None:
        return JsonResponse({'success': False, 'error': 'Cliente não encontrado'}, status=403)
    if lote is None:
        return JsonResponse({'success': False, 'error': 'Lote não encontrado'}, status=404)

    if not data['qualidade_id']:
        return JsonResponse({'success': False, 'error': 'qualidade_id é obrigatório'}, status=400)

    try:
        qualidade = QualidadeCafe.objects.prefetch_related(
            'bebidas_padrao', 'regras_preco__bebidas_aplicaveis'
        ).get(id=data['qualidade_id'], empresa=empresa)
    except QualidadeCafe.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Qualidade não encontrada'}, status=400)

    cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
    cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
    if not cotacao_bolsa or not cotacao_dolar:
        return JsonResponse({'success': False, 'error': 'Cotações indisponíveis'}, status=400)

    bolsa_valor = Decimal(str(cotacao_bolsa.valor))
    dolar_valor = Decimal(str(cotacao_dolar.valor))

    # Lado Padrão: usa os campos *_padrao da QualidadeCafe e bebidas_padrao
    bebidas_padrao_codigos = list(qualidade.bebidas_padrao.values_list('codigo', flat=True))
    resultado_padrao = simular_preco(
        qualidade,
        peneira_17=qualidade.peneira_17_padrao,
        catacao=qualidade.catacao_padrao,
        fundo=qualidade.fundo_padrao,
        broca=qualidade.broca_padrao,
        impureza=qualidade.impureza_padrao,
        bebidas_codigos=bebidas_padrao_codigos,
        bolsa_valor=bolsa_valor,
        dolar_valor=dolar_valor,
        taxa_manual=TAXA_MANUAL_PADRAO,
    )

    # Lado Produtor: usa os inputs digitados pelo produtor
    resultado_produtor = simular_preco(
        qualidade,
        peneira_17=data['peneira_17'],
        catacao=data['catacao'],
        fundo=data['fundo'],
        broca=data['broca'],
        impureza=data['impureza'],
        bebidas_codigos=data['bebidas_codigos'],
        bolsa_valor=bolsa_valor,
        dolar_valor=dolar_valor,
        taxa_manual=TAXA_MANUAL_PADRAO,
    )

    preco_padrao = float(resultado_padrao['proposta'])
    preco_produtor = float(resultado_produtor['proposta'])
    diferenca_valor = preco_produtor - preco_padrao
    diferenca_percentual = (diferenca_valor / preco_padrao * 100) if preco_padrao else 0.0

    return JsonResponse({
        'success': True,
        'padrao': {
            **_resultado_simular_para_dict(resultado_padrao),
            'peneira_17': float(qualidade.peneira_17_padrao) if qualidade.peneira_17_padrao is not None else None,
            'catacao': float(qualidade.catacao_padrao) if qualidade.catacao_padrao is not None else None,
            'fundo': float(qualidade.fundo_padrao) if qualidade.fundo_padrao is not None else None,
            'broca': float(qualidade.broca_padrao) if qualidade.broca_padrao is not None else None,
            'impureza': float(qualidade.impureza_padrao) if qualidade.impureza_padrao is not None else None,
            'bebidas': bebidas_padrao_codigos,
        },
        'produtor': _resultado_simular_para_dict(resultado_produtor),
        'diferenca': {
            'valor': diferenca_valor,
            'percentual': diferenca_percentual,
        },
        'cotacoes': {
            'bolsa': float(cotacao_bolsa.valor),
            'dolar': float(cotacao_dolar.valor),
            'taxa': float(TAXA_MANUAL_PADRAO),
            'data_hora': cotacao_bolsa.data_hora.isoformat(),
        },
    })


@produtor_required
def ajax_salvar_simulacao_produtor(request):
    """Persiste a simulação do produtor em SimulacaoPreco.

    Preenche o lado *_padrao com os valores da QualidadeCafe e o lado *_produtor
    com os inputs digitados. O save() do model recalcula proposta/proposta_produtor
    pelo mesmo fluxo do admin (paridade garantida pelo teste de paridade).
    """
    from produto.models import (
        CotacaoBolsa, CotacaoDolar, QualidadeCafe, SimulacaoPreco, TipoCafe,
    )
    from produto.services import TAXA_MANUAL_PADRAO

    data, erro = _parse_payload_simulacao(request)
    if erro:
        return JsonResponse({'success': False, 'error': erro[0]}, status=erro[1])

    lote, cliente, empresa = _carregar_lote_do_produtor(request, data['lote_id'])
    if cliente is None:
        return JsonResponse({'success': False, 'error': 'Cliente não encontrado'}, status=403)
    if lote is None:
        return JsonResponse({'success': False, 'error': 'Lote não encontrado'}, status=404)
    if not data['qualidade_id']:
        return JsonResponse({'success': False, 'error': 'qualidade_id é obrigatório'}, status=400)

    try:
        qualidade = QualidadeCafe.objects.prefetch_related('bebidas_padrao').get(
            id=data['qualidade_id'], empresa=empresa,
        )
    except QualidadeCafe.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Qualidade não encontrada'}, status=400)

    cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
    cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
    if not cotacao_bolsa or not cotacao_dolar:
        return JsonResponse({'success': False, 'error': 'Cotações indisponíveis'}, status=400)

    classificacao = getattr(lote, 'classificacao', None)
    zero = Decimal('0')

    sim = SimulacaoPreco(
        empresa=empresa,
        qualidade_cafe=qualidade,
        classificacao_cafe=classificacao,
        cotacao_bolsa=cotacao_bolsa,
        cotacao_dolar=cotacao_dolar,
        bolsa_valor=Decimal(str(cotacao_bolsa.valor)),
        dolar_valor=Decimal(str(cotacao_dolar.valor)),
        taxa_manual=TAXA_MANUAL_PADRAO,
        peneira_17=qualidade.peneira_17_padrao or zero,
        catacao=qualidade.catacao_padrao or zero,
        fundo=qualidade.fundo_padrao or zero,
        broca=qualidade.broca_padrao or zero,
        impureza=qualidade.impureza_padrao or zero,
        peneira_17_produtor=data['peneira_17'] or zero,
        catacao_produtor=data['catacao'] or zero,
        fundo_produtor=data['fundo'] or zero,
        broca_produtor=data['broca'] or zero,
        impureza_produtor=data['impureza'] or zero,
    )
    sim.save()

    bebidas_padrao_qs = qualidade.bebidas_padrao.all()
    if bebidas_padrao_qs.exists():
        sim.bebidas_tipos.set(list(bebidas_padrao_qs))

    bebidas_produtor_qs = TipoCafe.objects.filter(
        empresa=empresa, codigo__in=data['bebidas_codigos'],
    )
    if bebidas_produtor_qs.exists():
        sim.bebidas_tipos_produtor.set(list(bebidas_produtor_qs))

    if bebidas_padrao_qs.exists() or bebidas_produtor_qs.exists():
        # save() do model recalcula novamente já com M2M acessível
        sim.calcular_proposta()
        sim.calcular_proposta_produtor()
        sim.save(update_fields=[
            'diferencial_aplicado', 'resultado1', 'resultado2', 'proposta', 'proposta_produtor',
        ])

    return JsonResponse({
        'success': True,
        'simulacao_id': str(sim.id),
        'proposta': float(sim.proposta),
        'proposta_produtor': float(sim.proposta_produtor),
    })


# View function para compatibilidade
@produtor_required
def produtor_dashboard(request):
    """
    Function-based view para dashboard do produtor
    """
    view = ProdutorDashboardView.as_view()
    return view(request)


@login_required
def perfil_produtor(request):
    """
    Perfil do produtor - template específico sem sidebar
    """
    try:
        perfil = request.user.perfil
    except PerfilUsuario.DoesNotExist:
        messages.error(request, 'Perfil de usuário não encontrado. Contate o administrador.')
        return redirect('clientes:produtor_dashboard')
    
    context = {
        'perfil': perfil,
        'user': request.user,
    }
    return render(request, 'clientes/produtor_perfil.html', context)


@login_required
def editar_perfil_produtor(request):
    """
    Edição do perfil do produtor - template específico sem sidebar
    """
    try:
        perfil = request.user.perfil
    except PerfilUsuario.DoesNotExist:
        messages.error(request, 'Perfil de usuário não encontrado. Contate o administrador.')
        return redirect('clientes:produtor_dashboard')
    
    if request.method == 'POST':
        from usuarios.forms import PerfilForm
        form = PerfilForm(request.POST, request.FILES, instance=perfil)
        if form.is_valid():
            form.save()
            messages.success(request, 'Perfil atualizado com sucesso!')
            return redirect('clientes:perfil_produtor')
    else:
        from usuarios.forms import PerfilForm
        form = PerfilForm(instance=perfil)
    
    context = {
        'form': form,
        'perfil': perfil,
        'user': request.user,
    }
    return render(request, 'clientes/produtor_perfil_editar.html', context)


# ============= ADMIN DASHBOARD - Visualizar como Produtor =============

@method_decorator([never_cache, login_required], name='dispatch')
class AdminProdutorDashboardView(ListView):
    """
    Dashboard para administrador visualizar dados de qualquer produtor
    """
    template_name = 'clientes/admin_produtor_dashboard.html'
    context_object_name = 'recent_entries'
    paginate_by = 5
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('usuarios:login')
        is_admin = request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()
        if not is_admin:
            messages.error(request, 'Acesso negado. Esta área é exclusiva para administradores.')
            return redirect('usuarios:perfil')
        return super().dispatch(request, *args, **kwargs)
    
    def get_queryset(self):
        from produto.models import EntradaCafe
        
        cliente_id = self.kwargs.get('cliente_id')
        if cliente_id:
            try:
                cliente = Cliente.objects.get(
                    id=cliente_id,
                    empresa=self.request.user.perfil.empresa
                )
                return EntradaCafe.objects.filter(
                    produtor=cliente
                ).select_related('armazem').order_by('-data_entrada')[:5]
            except Cliente.DoesNotExist:
                return EntradaCafe.objects.none()
        return EntradaCafe.objects.none()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        from produto.models import EntradaCafe, CotacaoBolsa, CotacaoDolar, NoticiaCafe, ClassificacaoCafe
        
        # Listar todos os clientes da empresa
        clientes = Cliente.objects.filter(
            empresa=self.request.user.perfil.empresa
        ).order_by('nome_completo', 'razao_social')
        
        context['clientes'] = clientes
        
        cliente_id = self.kwargs.get('cliente_id')
        if cliente_id:
            try:
                cliente = Cliente.objects.get(
                    id=cliente_id,
                    empresa=self.request.user.perfil.empresa
                )
                context['cliente_selecionado'] = cliente
                
                # Calcular estatísticas do produtor
                entradas = EntradaCafe.objects.filter(produtor=cliente)
                
                total_entradas = entradas.count()
                total_sacas = sum(entrada.total_sacas or 0 for entrada in entradas)
                peso_total = sum(entrada.total_peso or 0 for entrada in entradas)
                
                # Buscar cotações (ordenadas — usadas em stats + gráfico)
                cotacoes_bolsa = CotacaoBolsa.objects.filter(
                    empresa=self.request.user.perfil.empresa
                ).order_by('-data_hora')[:12]
                cotacoes_bolsa = list(reversed(cotacoes_bolsa))

                cotacao_atual_valor = cotacoes_bolsa[-1].valor if cotacoes_bolsa else 0
                variacao = 0
                if len(cotacoes_bolsa) >= 2:
                    variacao = float(cotacoes_bolsa[-1].valor) - float(cotacoes_bolsa[-2].valor)

                cotacao_dolar = CotacaoDolar.objects.filter(
                    empresa=self.request.user.perfil.empresa
                ).order_by('-data_hora').first()
                cotacao_dolar_valor = cotacao_dolar.valor if cotacao_dolar else 0

                # Valor estimado em R$: bolsa(¢/lb) × 1.3228(lb/saca÷100) × dólar(R$/US$) × sacas
                _fator_lb_saca = 1.3228
                valor_estimado = 0
                if cotacao_atual_valor and total_sacas and cotacao_dolar_valor:
                    valor_estimado = (
                        float(cotacao_atual_valor) * _fator_lb_saca
                        * float(cotacao_dolar_valor) * float(total_sacas)
                    )

                context['stats'] = {
                    'total_entradas': total_entradas,
                    'total_sacas': total_sacas,
                    'peso_total': peso_total,
                    'valor_estimado': valor_estimado,
                }
                
                # Classificações do café do produtor
                classificacoes = ClassificacaoCafe.objects.filter(
                    item__entrada__produtor=cliente
                ).select_related('item__tipo_cafe', 'item__entrada', 'qualidade').prefetch_related('bebidas_tipos').order_by('-criado_em')[:3]
                
                classificacoes_com_preco = []
                for classificacao in classificacoes:
                    classificacao.calcular_diferencial()
                    classificacao.save(update_fields=['diferencial_base', 'ajustes_regras', 'diferencial_total'])
                    
                    diferencial_valor = classificacao.diferencial_total
                    percentual_valor = Decimal("0")
                    hora_abertura = None
                    hora_fechamento = None
                    
                    if classificacao.qualidade:
                        q = classificacao.qualidade
                        percentual_valor = q.valor_percentual or Decimal("0")
                        hora_abertura = q.hora_abertura_pregao
                        hora_fechamento = q.hora_fechamento_pregao
                        usar_base_saca_fixa = bool(q.usar_base_saca_fixa)
                        valor_base_saca = q.valor_base_saca
                    else:
                        usar_base_saca_fixa = False
                        valor_base_saca = None
                    
                    classificacoes_com_preco.append({
                        'classificacao': classificacao,
                        'diferencial': float(diferencial_valor),
                        'diferencial_base': float(classificacao.diferencial_base),
                        'ajustes_regras': float(classificacao.ajustes_regras),
                        'percentual': float(percentual_valor),
                        'hora_abertura': hora_abertura,
                        'hora_fechamento': hora_fechamento,
                        # Novos campos para modo fixo
                        'usar_base_saca_fixa': usar_base_saca_fixa,
                        'valor_base_saca': float(valor_base_saca) if valor_base_saca else None,
                    })
                
                cotacao_bolsa_usd_saca = float(cotacao_atual_valor) * _fator_lb_saca

                context.update({
                    'cotacao_atual': cotacao_atual_valor,
                    'cotacao_bolsa_usd_saca': cotacao_bolsa_usd_saca,
                    'variacao_bolsa': variacao,
                    'cotacao_dolar': cotacao_dolar_valor,
                    'cotacoes_grafico': [
                        {
                            'data': cotacao.data_hora.strftime('%d/%m'),
                            'valor': float(cotacao.valor)
                        } for cotacao in cotacoes_bolsa
                    ],
                    'noticias': NoticiaCafe.objects.filter(
                        empresa=self.request.user.perfil.empresa
                    ).order_by('-data_publicacao')[:5],
                    'classificacoes_com_preco': classificacoes_com_preco,
                })
                
            except Cliente.DoesNotExist:
                context['cliente_selecionado'] = None
                context.update({
                    'stats': {'total_entradas': 0, 'total_sacas': 0, 'peso_total': 0, 'valor_estimado': 0},
                    'cotacao_atual': 0, 'cotacao_bolsa_usd_saca': 0, 'variacao_bolsa': 0, 'cotacao_dolar': 0,
                    'cotacoes_grafico': [], 'noticias': [], 'classificacoes_com_preco': [],
                })
        else:
            context['cliente_selecionado'] = None
            context.update({
                'stats': {'total_entradas': 0, 'total_sacas': 0, 'peso_total': 0, 'valor_estimado': 0},
                'cotacao_atual': 0, 'cotacao_bolsa_usd_saca': 0, 'variacao_bolsa': 0, 'cotacao_dolar': 0,
                'cotacoes_grafico': [], 'noticias': [], 'classificacoes_com_preco': [],
            })

        return context


@login_required
def ajax_admin_evolucao_cotacao_lotes(request, cliente_id):
    """
    Admin - API para evolução de cotação de lotes de um cliente específico
    """
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        return JsonResponse({'success': False, 'error': 'Acesso negado'})
    
    try:
        cliente = Cliente.objects.get(id=cliente_id, empresa=request.user.perfil.empresa)
    except Cliente.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Cliente não encontrado'})
    
    # Reutilizar a lógica da função original, substituindo request.user por cliente.usuario
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from django.utils import timezone
    from datetime import timedelta
    
    try:
        empresa = request.user.perfil.empresa
        
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        agora = timezone.now()
        inicio_dia = agora.replace(hour=9, minute=0, second=0, microsecond=0)
        fim_dia = agora.replace(hour=17, minute=0, second=0, microsecond=0)
        
        if agora < inicio_dia:
            inicio_dia = inicio_dia - timedelta(days=1)
            fim_dia = fim_dia - timedelta(days=1)
        elif agora > fim_dia:
            pass
        else:
            fim_dia = agora
        
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        timestamps = []
        current = inicio_dia
        while current <= fim_dia:
            timestamps.append(current)
            current += timedelta(minutes=5)
        
        cotacoes_bolsa_periodo = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio_dia, data_hora__lte=fim_dia
        ).order_by('data_hora'))
        cotacoes_dolar_periodo = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio_dia, data_hora__lte=fim_dia
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial):
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa_periodo) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar_periodo) or cotacao_dolar.valor
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diferencial), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0)
        
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            classificacao.calcular_diferencial()
            diferencial = float(classificacao.diferencial_total)
            
            serie_precos = []
            for ts in timestamps:
                preco = calcular_preco_temporal(ts, diferencial)
                serie_precos.append(round(preco, 2))
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [ts.strftime('%H:%M') for ts in timestamps],
                'datasets': datasets,
                'periodo': f'{inicio_dia.strftime("%d/%m %H:%M")} - {fim_dia.strftime("%d/%m %H:%M")}',
                'total_qualidades': len(datasets),
                'cotacao_base': {
                    'bolsa': float(cotacao_bolsa.valor),
                    'dolar': float(cotacao_dolar.valor)
                }
            }
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_admin_oscilacao_saca(request, cliente_id):
    """
    Admin - Oscilação da saca para um cliente específico
    """
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        return JsonResponse({'success': False, 'error': 'Acesso negado'})
    
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        cliente = Cliente.objects.get(id=cliente_id, empresa=request.user.perfil.empresa)
        empresa = request.user.perfil.empresa
        
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        qualidade_alvo = classificacoes.first().qualidade
        
        diferencial = 0.0
        percentual = 0.0
        hora_abertura = '09:00'
        hora_fechamento = '17:00'
        if qualidade_alvo and qualidade_alvo.diferencial is not None:
            diferencial = float(qualidade_alvo.diferencial)
            percentual = float(qualidade_alvo.valor_percentual or 0)
            hora_abertura = str(qualidade_alvo.hora_abertura_pregao or '09:00')
            hora_fechamento = str(qualidade_alvo.hora_fechamento_pregao or '17:00')

        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        fim = agora
        
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=fim
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=fim
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento):
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar) or cotacao_dolar.valor
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100.0))
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0.0)
        
        timestamps = []
        current_time = inicio
        while current_time <= fim:
            timestamps.append(current_time)
            current_time += timedelta(seconds=5)
        if len(timestamps) > 600:
            timestamps = timestamps[-600:]
        
        serie = [
            {
                'timestamp': ts.isoformat(),
                'valor_saca': round(
                    calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento), 2
                )
            }
            for ts in timestamps
        ]
        
        return JsonResponse({
            'success': True,
            'data': serie,
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {fim.strftime("%d/%m %H:%M")}',
            'qualidade': getattr(qualidade_alvo, 'codigo', None)
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_admin_oscilacao_saca_30min(request, cliente_id):
    """
    Admin - Oscilação 30min para um cliente específico
    """
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        return JsonResponse({'success': False, 'error': 'Acesso negado'})
    
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        cliente = Cliente.objects.get(id=cliente_id, empresa=request.user.perfil.empresa)
        empresa = request.user.perfil.empresa
        
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        timestamps = []
        current = inicio
        while current <= agora:
            timestamps.append(current)
            current += timedelta(minutes=30)
        
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento):
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar) or cotacao_dolar.valor
            
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100))
            
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0)
        
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            classificacao.calcular_diferencial()
            diferencial = float(classificacao.diferencial_total)
            
            percentual = 0
            hora_abertura = '09:00'
            hora_fechamento = '17:00'
            
            if classificacao.qualidade:
                q = classificacao.qualidade
                percentual = float(q.valor_percentual or 0)
                hora_abertura = str(q.hora_abertura_pregao or '09:00')
                hora_fechamento = str(q.hora_fechamento_pregao or '17:00')

            serie_precos = []
            for ts in timestamps:
                preco = calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento)
                serie_precos.append(round(preco, 2))
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [ts.strftime('%d/%m %H:%M') for ts in timestamps],
                'datasets': datasets
            },
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {agora.strftime("%d/%m %H:%M")}',
            'intervalo': '30 minutos'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_admin_oscilacao_saca_1h(request, cliente_id):
    """
    Admin - Oscilação 1h para um cliente específico
    """
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        return JsonResponse({'success': False, 'error': 'Acesso negado'})
    
    from produto.models import ClassificacaoCafe, CotacaoBolsa, CotacaoDolar
    from datetime import timedelta
    from django.utils import timezone

    try:
        cliente = Cliente.objects.get(id=cliente_id, empresa=request.user.perfil.empresa)
        empresa = request.user.perfil.empresa
        
        cotacao_bolsa = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora').first()
        cotacao_dolar = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora').first()
        
        if not cotacao_bolsa or not cotacao_dolar:
            return JsonResponse({'success': False, 'error': 'Cotações não disponíveis'})
        
        agora = timezone.now()
        inicio = agora - timedelta(hours=24)
        
        classificacoes = ClassificacaoCafe.objects.filter(
            item__entrada__produtor=cliente,
            qualidade__isnull=False
        ).select_related('qualidade', 'item__tipo_cafe').prefetch_related('bebidas_tipos').distinct()
        
        if not classificacoes.exists():
            return JsonResponse({'success': False, 'error': 'Nenhum lote classificado'})
        
        timestamps = []
        current = inicio
        while current <= agora:
            timestamps.append(current)
            current += timedelta(hours=1)
        
        cotacoes_bolsa = list(CotacaoBolsa.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        cotacoes_dolar = list(CotacaoDolar.objects.filter(
            empresa=empresa, data_hora__gte=inicio, data_hora__lte=agora
        ).order_by('data_hora'))
        
        def obter_cotacao_timestamp(timestamp, cotacoes_lista):
            if not cotacoes_lista:
                return None
            cotacao_exata = None
            for cot in cotacoes_lista:
                if cot.data_hora <= timestamp:
                    cotacao_exata = cot
                else:
                    break
            return cotacao_exata.valor if cotacao_exata else None
        
        def calcular_preco_temporal(timestamp, diferencial, percentual, hora_abertura, hora_fechamento):
            valor_bolsa = obter_cotacao_timestamp(timestamp, cotacoes_bolsa) or cotacao_bolsa.valor
            valor_dolar = obter_cotacao_timestamp(timestamp, cotacoes_dolar) or cotacao_dolar.valor
            
            hora_atual = timestamp.strftime('%H:%M')
            dia_semana = timestamp.weekday()
            fim_de_semana = dia_semana >= 5
            fora_pregao = fim_de_semana or hora_atual < hora_abertura or hora_atual >= hora_fechamento
            
            diff_aplicado = diferencial
            if fora_pregao and percentual > 0:
                diff_aplicado = diferencial + (diferencial * (percentual / 100))
            
            taxa_manual = 1.3228
            resultado1 = max(float(valor_bolsa) - float(diff_aplicado), 0)
            resultado2 = resultado1 * taxa_manual
            preco_saca = resultado2 * float(valor_dolar)
            return max(preco_saca, 0)
        
        datasets = []
        cores = ['#8B4513', '#A0522D', '#CD853F', '#DEB887', '#F4A460']
        
        for idx, classificacao in enumerate(classificacoes[:5]):
            classificacao.calcular_diferencial()
            diferencial = float(classificacao.diferencial_total)
            
            percentual = 0
            hora_abertura = '09:00'
            hora_fechamento = '17:00'
            
            if classificacao.qualidade:
                q = classificacao.qualidade
                percentual = float(q.valor_percentual or 0)
                hora_abertura = str(q.hora_abertura_pregao or '09:00')
                hora_fechamento = str(q.hora_fechamento_pregao or '17:00')

            serie_precos = []
            for ts in timestamps:
                preco = calcular_preco_temporal(ts, diferencial, percentual, hora_abertura, hora_fechamento)
                serie_precos.append(round(preco, 2))
            
            tipo_nome = classificacao.item.tipo_cafe.nome if classificacao.item.tipo_cafe else "N/A"
            qualidade_nome = classificacao.qualidade.codigo if classificacao.qualidade else "N/A"
            
            datasets.append({
                'label': f'{qualidade_nome} - {tipo_nome}',
                'data': serie_precos,
                'borderColor': cores[idx % len(cores)],
                'backgroundColor': cores[idx % len(cores)] + '20',
                'borderWidth': 2,
                'fill': False,
                'tension': 0.4
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'labels': [ts.strftime('%d/%m %H:%M') for ts in timestamps],
                'datasets': datasets
            },
            'periodo': f'{inicio.strftime("%d/%m %H:%M")} - {agora.strftime("%d/%m %H:%M")}',
            'intervalo': '1 hora'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Erro: {str(e)}'})


@login_required
def ajax_cafe_futuros(request):
    """
    Retorna OHLCV do Café Contrato C Futuros (ICE KC=F via yfinance) no formato
    consumido pelo TradingView Lightweight Charts.

    Query params:
        interval: 1m,5m,15m,30m,1h,5h,1d,1w,1mo (default: 15m)
        range:    1d,5d,1mo,3mo,6mo,1y,5y,max (opcional; default depende do interval)
    """
    from produto.services.cotacoes_futuros import get_ohlcv

    interval = request.GET.get('interval', '15m')
    range_ = request.GET.get('range') or None
    try:
        data = get_ohlcv(interval=interval, range_=range_)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
    return JsonResponse({'success': True, **data})


def ajax_cafe_futuros_publico(request):
    """
    Versão pública (sem autenticação) do gráfico de futuros para a landing page.
    Range fixo de 1h (interval=1m, range=1d) — usuário não pode alterar.
    Cache em get_ohlcv() já protege a origem yfinance.
    """
    from produto.services.cotacoes_futuros import get_ohlcv

    try:
        data = get_ohlcv(interval='1m', range_='1d')
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
    return JsonResponse({'success': True, **data})


@login_required
def ajax_cafe_noticias(request):
    """
    Retorna últimas notícias de café (model NoticiaCafe, alimentado pelo scraper
    do Investing em produto/news_crawler_service.py).

    Query params:
        limit: quantidade de itens (default 10, máx 30)
    """
    from produto.models import NoticiaCafe
    from django.utils import timezone

    try:
        limit = min(int(request.GET.get('limit', 10)), 30)
    except (TypeError, ValueError):
        limit = 10

    qs = NoticiaCafe.objects.all()
    perfil = getattr(request.user, 'perfil', None)
    if perfil and getattr(perfil, 'empresa_id', None):
        qs = qs.filter(empresa=perfil.empresa)

    now = timezone.now()

    def relative(dt):
        if not dt:
            return ''
        delta = now - dt
        s = int(delta.total_seconds())
        if s < 60:
            return 'agora'
        if s < 3600:
            return f'há {s // 60} min'
        if s < 86400:
            return f'há {s // 3600} h'
        d = s // 86400
        if d < 30:
            return f'há {d} d'
        return dt.strftime('%d/%m/%Y')

    items = []
    for n in qs.order_by('-data_publicacao')[:limit]:
        items.append({
            'titulo': n.titulo,
            'descricao': (n.descricao or '')[:200],
            'url': n.url_noticia,
            'fonte': n.fonte or 'Investing',
            'data_iso': n.data_publicacao.isoformat() if n.data_publicacao else '',
            'data_relativa': relative(n.data_publicacao),
            'imagem': n.imagem_url or '',
        })

    return JsonResponse({'success': True, 'items': items, 'count': len(items)})
