from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse_lazy, reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import ListView, CreateView, UpdateView, DetailView, DeleteView, TemplateView, View
from .models import Empresa, EmpresaUsuario, EmpresaCircuitBreakLog
from .forms import EmpresaForm, EmpresaUsuarioForm
from .tenant import EmpresaManager
from .middleware import get_current_empresa


class IndexView(TemplateView):
    """View para servir a página inicial"""
    template_name = 'index.html'


# Empresa não herda da base multi-tenant pois ela é o tenant em si.
class EmpresaListView(LoginRequiredMixin, ListView):
    model = Empresa
    paginate_by = 20
    template_name = 'empresas/empresa_list.html'

    def get_queryset(self):
        # lista apenas as empresas que o usuário tem vínculo (quando não for superuser)
        qs = Empresa.objects.all()
        user = self.request.user
        if not user.is_superuser:
            qs = qs.filter(empresausuario__usuario=user, empresausuario__ativo=True).distinct()
        return qs.order_by('nome_fantasia', 'razao_social')


class EmpresaCreateView(LoginRequiredMixin, CreateView):
    model = Empresa
    form_class = EmpresaForm
    template_name = 'empresas/empresa_form.html'
    success_url = reverse_lazy('empresas:empresa_list')


class EmpresaUpdateView(LoginRequiredMixin, UpdateView):
    model = Empresa
    form_class = EmpresaForm
    template_name = 'empresas/empresa_form.html'
    success_url = reverse_lazy('empresas:empresa_list')


class EmpresaDetailView(LoginRequiredMixin, DetailView):
    model = Empresa
    template_name = 'empresas/empresa_detail.html'


class EmpresaDeleteView(LoginRequiredMixin, DeleteView):
    model = Empresa
    template_name = 'empresas/empresa_confirm_delete.html'
    success_url = reverse_lazy('empresas:empresa_list')


# CRUD de vínculo usuário x empresa (multi-tenant)
class EmpresaUsuarioListView(LoginRequiredMixin, ListView):
    model = EmpresaUsuario
    paginate_by = 20
    template_name = 'empresas/empresausuario_list.html'

    def get_queryset(self):
        return EmpresaUsuario.objects.da_empresa().select_related('usuario', 'empresa').order_by('-ativo', 'usuario__username')


class EmpresaUsuarioCreateView(LoginRequiredMixin, CreateView):
    model = EmpresaUsuario
    form_class = EmpresaUsuarioForm
    template_name = 'empresas/empresausuario_form.html'
    success_url = reverse_lazy('empresas:empresausuario_list')


class EmpresaUsuarioUpdateView(LoginRequiredMixin, UpdateView):
    model = EmpresaUsuario
    form_class = EmpresaUsuarioForm
    template_name = 'empresas/empresausuario_form.html'
    success_url = reverse_lazy('empresas:empresausuario_list')


class EmpresaUsuarioDeleteView(LoginRequiredMixin, DeleteView):
    model = EmpresaUsuario
    template_name = "empresas/empresausuario_confirm_delete.html"
    context_object_name = "vinculo"

    def get_success_url(self):
        """
        Depois de excluir, volta para a lista de usuários da empresa.
        Supõe que o model tem FK 'empresa'.
        """
        return reverse_lazy("empresas:empresausuario_list")

    def get_queryset(self):
        # (Opcional) se quiser garantir que só veja/exclua itens da empresa da rota:
        qs = super().get_queryset()
        empresa_id = self.kwargs.get("empresa_id")
        if empresa_id:
            qs = qs.filter(empresa_id=empresa_id)
        return qs


# ----------------------------------------------------------------------------
# Circuit Break — controle de aceitação de propostas pela Bellagio
# ----------------------------------------------------------------------------

class _IsAdminMixin(UserPassesTestMixin):
    def test_func(self):
        u = self.request.user
        return u.is_authenticated and (
            u.is_superuser or u.groups.filter(name="Administradores").exists()
        )


def _user_is_admin(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name="Administradores").exists()
    )


def _empresa_para_circuit_break():
    """Resolve a empresa onde aplicar o circuit break.

    Tenta o middleware (set_current_empresa). Se não houver, cai para a
    primeira empresa ativa — mesmo fallback usado no signal de criação de
    usuário em [usuarios/signals.py].
    """
    empresa = get_current_empresa()
    if empresa is None:
        empresa = Empresa.objects.filter(ativa=True).first()
    return empresa


@require_POST
def circuit_break_toggle(request):
    """Liga/desliga o circuit break da empresa corrente.

    Body: aceita_propostas=on/off (checkbox) ou true/false; motivo (opcional).
    Retorna JSON quando chamada via AJAX, redireciona caso contrário.
    """
    if not _user_is_admin(request.user):
        return HttpResponseForbidden("Apenas administradores podem alterar o circuit break.")

    empresa = _empresa_para_circuit_break()
    if empresa is None:
        msg = "Nenhuma empresa ativa encontrada."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "erro": msg}, status=400)
        messages.error(request, msg)
        return redirect("produto:admin_dashboard")

    raw = (request.POST.get("aceita_propostas") or "").strip().lower()
    aceita = raw in ("on", "true", "1", "yes", "sim")
    motivo = (request.POST.get("motivo") or "").strip()[:255]

    empresa.aceita_propostas = aceita
    empresa.circuit_break_motivo = "" if aceita else motivo
    empresa.circuit_break_atualizado_em = timezone.now()
    empresa.circuit_break_atualizado_por = request.user
    empresa.save(update_fields=[
        "aceita_propostas",
        "circuit_break_motivo",
        "circuit_break_atualizado_em",
        "circuit_break_atualizado_por",
        "ultima_atualizacao",
    ])

    EmpresaCircuitBreakLog.objects.create(
        empresa=empresa,
        aceita_propostas=aceita,
        motivo="" if aceita else motivo,
        alterado_por=request.user,
    )

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "aceita_propostas": aceita,
            "motivo": empresa.circuit_break_motivo,
        })

    if aceita:
        messages.success(request, "Compras retomadas. Bellagio voltou a aceitar propostas.")
    else:
        messages.warning(request, "Compras pausadas. Os produtores não conseguirão enviar propostas.")

    next_url = request.POST.get("next") or reverse("empresas:circuit_break_config")
    return redirect(next_url)


class CircuitBreakConfigView(LoginRequiredMixin, _IsAdminMixin, ListView):
    """Página de Configurações > Circuit Break — form + histórico."""
    template_name = "empresas/circuit_break_config.html"
    context_object_name = "logs"
    paginate_by = 20

    def get_queryset(self):
        empresa = _empresa_para_circuit_break()
        if empresa is None:
            return EmpresaCircuitBreakLog.objects.none()
        return (
            EmpresaCircuitBreakLog.objects
            .filter(empresa=empresa)
            .select_related("alterado_por")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["empresa"] = _empresa_para_circuit_break()
        return ctx