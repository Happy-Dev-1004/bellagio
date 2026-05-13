from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.contrib.auth.models import User, Group
from django.contrib import messages
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.core.paginator import Paginator

from empresas.middleware import get_current_empresa
from .models import PerfilUsuario
from .forms import UsuarioCreateForm, UsuarioUpdateForm, PerfilForm, LoginForm


class CustomLogoutView(LogoutView):
    """View customizada de logout"""
    template_name = 'usuarios/logout.html'
    next_page = None  # Permite controle personalizado
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if hasattr(self.request, '_logout_user_name'):
            context['user_name'] = self.request._logout_user_name
        return context
    
    def dispatch(self, request, *args, **kwargs):
        # Capturar informações do usuário antes do logout
        if request.user.is_authenticated:
            request._logout_user_name = request.user.get_full_name() or request.user.username
            request._logout_user_groups = list(request.user.groups.values_list('name', flat=True))
        
        return super().dispatch(request, *args, **kwargs)
    
    def get_next_page(self):
        """Determina para onde redirecionar após logout"""
        # Se foi fornecido um next_page, usa ele
        next_page = self.get_success_url()
        if next_page:
            return next_page
        
        # Para produtores, redireciona para login
        if hasattr(self.request, '_logout_user_groups'):
            if 'Clientes / Produtor de Café' in self.request._logout_user_groups:
                return reverse_lazy('usuarios:login')
        
        # Para outros usuários, também redireciona para login
        return reverse_lazy('usuarios:login')


class CustomLoginView(LoginView):
    """View customizada de login"""
    form_class = LoginForm
    template_name = 'usuarios/login.html'
    redirect_authenticated_user = True
    
    def get_success_url(self):
        user = self.request.user
        
        # Se for superuser ou admin, vai para dashboard administrativo
        if user.is_superuser or user.groups.filter(name='Administradores').exists():
            return reverse_lazy('produto:admin_dashboard')
        
        # Se for produtor, vai para portal do produtor
        elif user.groups.filter(name='Clientes / Produtor de Café').exists():
            return reverse_lazy('clientes:produtor_dashboard')
        
        # Padrão para outros casos
        return reverse_lazy('usuarios:perfil')


class IsAdminMixin(UserPassesTestMixin):
    """Mixin para verificar se usuário é administrador"""
    
    def test_func(self):
        return (
            self.request.user.is_authenticated and 
            (
                self.request.user.is_superuser or
                self.request.user.groups.filter(name='Administradores').exists()
            )
        )


class UsuarioListView(LoginRequiredMixin, IsAdminMixin, ListView):
    """Lista de usuários com filtros e busca"""
    model = User
    template_name = 'usuarios/usuario_list.html'
    context_object_name = 'usuarios'
    paginate_by = 15

    def get_queryset(self):
        queryset = User.objects.select_related('perfil', 'perfil__empresa').prefetch_related('groups')
        
        # Filtrar por empresa se não for superuser
        if not self.request.user.is_superuser:
            empresa_atual = get_current_empresa()
            if empresa_atual:
                queryset = queryset.filter(perfil__empresa=empresa_atual)
        
        # Busca por nome ou email
        busca = self.request.GET.get('busca')
        if busca:
            queryset = queryset.filter(
                Q(first_name__icontains=busca) |
                Q(last_name__icontains=busca) |
                Q(email__icontains=busca) |
                Q(username__icontains=busca)
            )
        
        # Filtro por grupo
        grupo_id = self.request.GET.get('grupo')
        if grupo_id:
            queryset = queryset.filter(groups__id=grupo_id)
        
        # Filtro por status ativo
        ativo = self.request.GET.get('ativo')
        if ativo in ['true', 'false']:
            queryset = queryset.filter(is_active=(ativo == 'true'))
        
        return queryset.distinct().order_by('-date_joined')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['grupos'] = Group.objects.filter(
            name__in=['Administradores', 'Clientes / Produtor de Café']
        )
        context['busca'] = self.request.GET.get('busca', '')
        context['grupo_selecionado'] = self.request.GET.get('grupo', '')
        context['ativo_selecionado'] = self.request.GET.get('ativo', '')
        return context


class UsuarioCreateView(LoginRequiredMixin, IsAdminMixin, CreateView):
    """Criação de novo usuário"""
    form_class = UsuarioCreateForm
    template_name = 'usuarios/usuario_form.html'
    success_url = reverse_lazy('usuarios:usuario_list')

    def form_valid(self, form):
        try:
            # Obter empresa atual ou criar uma padrão
            empresa_atual = get_current_empresa()
            
            if not empresa_atual:
                # Busca primeira empresa ativa
                from empresas.models import Empresa
                empresa_atual = Empresa.objects.filter(ativa=True).first()
                
                # Se não existir nenhuma empresa, cria uma padrão
                if not empresa_atual:
                    empresa_atual = Empresa.objects.create(
                        razao_social="Bellagio Corretora Ltda",
                        nome_fantasia="Bellagio",
                        cnpj="00.000.000/0001-00",
                        email="admin@bellagio.com",
                        ativa=True
                    )
                    messages.info(self.request, 'Empresa padrão criada automaticamente.')

            # Salvar usuário com empresa
            user = form.save(empresa=empresa_atual)

            # Criar ou associar Cliente (apenas para produtores)
            grupo_selecionado = form.cleaned_data['grupo']
            if grupo_selecionado.name == 'Clientes / Produtor de Café':
                from clientes.models import Cliente
                cpf = form.cleaned_data.get('cpf', '').strip()
                cliente_existente = None
                if cpf:
                    cliente_existente = Cliente.objects.filter(cpf=cpf, usuario__isnull=True).first()
                if cliente_existente:
                    cliente_existente.usuario = user
                    cliente_existente.save()
                else:
                    Cliente.objects.create(
                        tipo_pessoa='F',
                        nome_completo=user.get_full_name() or user.username,
                        email=user.email,
                        cpf=cpf,
                        usuario=user,
                    )

            # Criar vínculo EmpresaUsuario (se não existir)
            from empresas.models import EmpresaUsuario
            vinculo, created = EmpresaUsuario.objects.get_or_create(
                usuario=user,
                empresa=empresa_atual,
                defaults={
                    'papel': 'PADRAO', 
                    'ativo': True,
                    'created_by': self.request.user
                }
            )
            
            # Mensagem de sucesso
            messages.success(
                self.request, 
                f'✅ Usuário {user.get_full_name()} criado com sucesso! '
                f'Empresa: {empresa_atual.nome_fantasia}'
            )
            
            return redirect(self.success_url)
            
        except Exception as e:
            # Log do erro para debug
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f'Erro ao criar usuário: {str(e)}')
            
            messages.error(
                self.request,
                f'❌ Erro ao criar usuário: {str(e)}. Verifique os dados e tente novamente.'
            )
            return self.form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Novo Usuário'
        context['acao'] = 'criar'
        return context


class UsuarioUpdateView(LoginRequiredMixin, IsAdminMixin, UpdateView):
    """Edição de usuário existente"""
    model = User
    form_class = UsuarioUpdateForm
    template_name = 'usuarios/usuario_form.html'
    success_url = reverse_lazy('usuarios:usuario_list')

    def get_queryset(self):
        queryset = super().get_queryset()
        # Filtrar por empresa se não for superuser
        if not self.request.user.is_superuser:
            empresa_atual = get_current_empresa()
            if empresa_atual:
                queryset = queryset.filter(perfil__empresa=empresa_atual)
        return queryset

    def form_valid(self, form):
        try:
            user = form.save()
            messages.success(
                self.request,
                f'Dados de {user.get_full_name()} atualizados com sucesso!'
            )
            return redirect(self.success_url)
        except Exception as e:
            messages.error(
                self.request,
                f'Erro ao atualizar usuário: {str(e)}. Verifique os dados e tente novamente.'
            )
            return self.form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Editar Usuário'
        context['acao'] = 'editar'
        return context


class UsuarioDeleteView(LoginRequiredMixin, IsAdminMixin, DeleteView):
    """Exclusão de usuário (desativar)"""
    model = User
    template_name = 'usuarios/usuario_confirm_delete.html'
    success_url = reverse_lazy('usuarios:usuario_list')

    def get_queryset(self):
        queryset = super().get_queryset()
        # Filtrar por empresa se não for superuser
        if not self.request.user.is_superuser:
            empresa_atual = get_current_empresa()
            if empresa_atual:
                queryset = queryset.filter(perfil__empresa=empresa_atual)
        return queryset

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        
        # Soft delete - apenas desativa o usuário
        self.object.is_active = False
        self.object.save()
        
        messages.success(
            request, 
            f'Usuário {self.object.get_full_name()} foi desativado com sucesso!'
        )
        return redirect(self.success_url)


@login_required
def perfil_view(request):
    """Visualização do próprio perfil"""
    try:
        perfil = request.user.perfil
    except PerfilUsuario.DoesNotExist:
        messages.error(request, 'Perfil não encontrado.')
        return redirect('usuarios:login')
    
    return render(request, 'usuarios/perfil.html', {'perfil': perfil})


@login_required
def perfil_editar_view(request):
    """Edição do próprio perfil"""
    try:
        perfil = request.user.perfil
    except PerfilUsuario.DoesNotExist:
        messages.error(request, 'Perfil não encontrado.')
        return redirect('usuarios:login')

    if request.method == 'POST':
        form = PerfilForm(request.POST, request.FILES, instance=perfil)
        if form.is_valid():
            form.save()
            messages.success(request, 'Perfil atualizado com sucesso!')
            return redirect('usuarios:perfil')
    else:
        form = PerfilForm(instance=perfil)

    return render(request, 'usuarios/perfil_form.html', {
        'form': form,
        'perfil': perfil
    })


class UsuarioDetailView(LoginRequiredMixin, IsAdminMixin, DetailView):
    """Detalhes do usuário"""
    model = User
    template_name = 'usuarios/usuario_detail.html'
    context_object_name = 'usuario'

    def get_queryset(self):
        queryset = super().get_queryset().select_related('perfil', 'perfil__empresa').prefetch_related('groups')
        # Filtrar por empresa se não for superuser
        if not self.request.user.is_superuser:
            empresa_atual = get_current_empresa()
            if empresa_atual:
                queryset = queryset.filter(perfil__empresa=empresa_atual)
        return queryset


class CustomPasswordChangeView(PasswordChangeView):
    """View customizada para alterar senha"""
    template_name = 'registration/password_change_form.html'
    success_url = reverse_lazy('usuarios:password_change_done')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Alterar Senha'
        return context


@login_required
def admin_set_password(request, pk):
    """
    View para admin redefinir senha de outro usuário
    """
    from django.contrib.auth.forms import SetPasswordForm
    
    # Verificar se usuário é admin
    if not (request.user.is_superuser or request.user.groups.filter(name='Administradores').exists()):
        messages.error(request, 'Você não tem permissão para redefinir senhas.')
        return redirect('usuarios:usuario_list')
    
    # Filtrar por empresa se não for superuser
    queryset = User.objects.all()
    if not request.user.is_superuser:
        empresa_atual = get_current_empresa()
        if empresa_atual:
            queryset = queryset.filter(perfil__empresa=empresa_atual)
    
    usuario = get_object_or_404(queryset, pk=pk)
    
    if request.method == 'POST':
        form = SetPasswordForm(usuario, request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request, 
                f'Senha de {usuario.get_full_name() or usuario.username} redefinida com sucesso!'
            )
            return redirect('usuarios:usuario_update', pk=pk)
    else:
        form = SetPasswordForm(usuario)
    
    # Adicionar classes Bootstrap aos campos
    for field in form.fields.values():
        field.widget.attrs.update({'class': 'form-control'})
    
    return render(request, 'usuarios/usuario_set_password.html', {
        'form': form,
        'usuario': usuario,
        'titulo': f'Redefinir Senha: {usuario.get_full_name() or usuario.username}'
    })