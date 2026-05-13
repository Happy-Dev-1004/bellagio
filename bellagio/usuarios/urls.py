from django.urls import path, include, reverse_lazy
from django.contrib.auth.views import (
    LogoutView, PasswordChangeView, PasswordChangeDoneView,
    PasswordResetView, PasswordResetDoneView, 
    PasswordResetConfirmView, PasswordResetCompleteView
)
from .views import (
    CustomLoginView, CustomLogoutView, UsuarioListView, UsuarioCreateView, 
    UsuarioUpdateView, UsuarioDeleteView, UsuarioDetailView,
    perfil_view, perfil_editar_view, CustomPasswordChangeView, admin_set_password
)

app_name = 'usuarios'

urlpatterns = [
    # Autenticação
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', CustomLogoutView.as_view(), name='logout'),
    
    # Gestão de usuários (apenas admins)
    path('', UsuarioListView.as_view(), name='usuario_list'),
    path('novo/', UsuarioCreateView.as_view(), name='usuario_create'),
    path('<int:pk>/', UsuarioDetailView.as_view(), name='usuario_detail'),
    path('<int:pk>/editar/', UsuarioUpdateView.as_view(), name='usuario_update'),
    path('<int:pk>/excluir/', UsuarioDeleteView.as_view(), name='usuario_delete'),
    path('<int:pk>/redefinir-senha/', admin_set_password, name='usuario_set_password'),
    
    # Perfil do usuário logado
    path('perfil/', perfil_view, name='perfil'),
    path('perfil/editar/', perfil_editar_view, name='perfil_editar'),
    
    # Troca de senha
    path('password/change/', 
         CustomPasswordChangeView.as_view(), 
         name='password_change'),
    path('password/change/done/', 
         PasswordChangeDoneView.as_view(
             template_name='registration/password_change_done.html'
         ), 
         name='password_change_done'),
    
    # Reset de senha
    path('password/reset/', 
         PasswordResetView.as_view(
             template_name='registration/password_reset_form.html',
             email_template_name='registration/password_reset_email.html',
             success_url=reverse_lazy('usuarios:password_reset_done')
         ), 
         name='password_reset'),
    path('password/reset/done/', 
         PasswordResetDoneView.as_view(
             template_name='registration/password_reset_done.html'
         ), 
         name='password_reset_done'),
    path('password/reset/<uidb64>/<token>/', 
         PasswordResetConfirmView.as_view(
             template_name='registration/password_reset_confirm.html',
             success_url=reverse_lazy('usuarios:password_reset_complete')
         ), 
         name='password_reset_confirm'),
    path('password/reset/complete/', 
         PasswordResetCompleteView.as_view(
             template_name='registration/password_reset_complete.html'
         ), 
         name='password_reset_complete'),
]