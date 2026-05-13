from django import forms
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError
from .models import PerfilUsuario
from clientes.validators import validate_cpf, format_cpf


class LoginForm(AuthenticationForm):
    """Formulário customizado de login"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control form-control-lg',
            'placeholder': 'E-mail ou nome de usuário'
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control form-control-lg',
            'placeholder': 'Senha'
        })


class UsuarioCreateForm(UserCreationForm):
    """Formulário para criação de usuário com perfil"""
    
    # Campos do User
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'exemplo@email.com'
        })
    )
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nome'
        })
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Sobrenome'
        })
    )
    
    # Campos do Perfil
    telefone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '(11) 99999-9999'
        })
    )
    cargo = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: Gerente de Vendas'
        })
    )
    recebe_notificacoes = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input'
        })
    )
    
    # CPF (para produtores — verificação de duplicata no momento da criação)
    cpf = forms.CharField(
        max_length=14,
        required=False,
        validators=[validate_cpf],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '000.000.000-00'
        })
    )

    # Grupo
    grupo = forms.ModelChoiceField(
        queryset=Group.objects.filter(
            name__in=['Administradores', 'Clientes / Produtor de Café']
        ),
        required=True,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome de usuário'
            }),
        }

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('Este e-mail já está em uso.')
        return email

    def clean_cpf(self):
        cpf = self.cleaned_data.get('cpf', '').strip()
        return format_cpf(cpf) if cpf else ''

    def save(self, commit=True, empresa=None):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        
        if commit:
            user.save()
            
            # Adicionar ao grupo
            grupo = self.cleaned_data['grupo']
            user.groups.add(grupo)
            
            # Verificar se empresa foi fornecida
            if not empresa:
                from empresas.models import Empresa
                empresa = Empresa.objects.filter(ativa=True).first()

                if not empresa:
                    raise ValueError('Nenhuma empresa ativa encontrada para criar o usuário.')

            # Garantir que o perfil existe (criado pelo signal ou criado aqui)
            perfil, created = PerfilUsuario.objects.get_or_create(
                user=user,
                defaults={
                    'empresa': empresa,
                    'telefone': self.cleaned_data.get('telefone', ''),
                    'cargo': self.cleaned_data.get('cargo', ''),
                    'recebe_notificacoes': self.cleaned_data.get('recebe_notificacoes', True)
                }
            )
            
            # Se o perfil já existia, atualizar com os dados do form
            if not created:
                perfil.empresa = empresa
                perfil.telefone = self.cleaned_data.get('telefone', '')
                perfil.cargo = self.cleaned_data.get('cargo', '')
                perfil.recebe_notificacoes = self.cleaned_data.get('recebe_notificacoes', True)
                perfil.save()

        return user


class UsuarioUpdateForm(forms.ModelForm):
    """Formulário para edição de usuário existente"""
    
    # Campos do User
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    is_active = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    # Campos do Perfil
    telefone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    cargo = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    recebe_notificacoes = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    # Grupos
    grupos = forms.ModelMultipleChoiceField(
        queryset=Group.objects.filter(
            name__in=['Administradores', 'Clientes / Produtor de Café']
        ),
        widget=forms.CheckboxSelectMultiple,
        required=False
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'is_active')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and hasattr(self.instance, 'perfil'):
            perfil = self.instance.perfil
            self.fields['telefone'].initial = perfil.telefone
            self.fields['cargo'].initial = perfil.cargo
            self.fields['recebe_notificacoes'].initial = perfil.recebe_notificacoes
            self.fields['grupos'].initial = self.instance.groups.all()

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError('Este e-mail já está em uso.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        
        if commit:
            user.save()
            
            # Atualizar grupos
            user.groups.clear()
            grupos = self.cleaned_data.get('grupos', [])
            for grupo in grupos:
                user.groups.add(grupo)
            
            # Atualizar perfil
            if hasattr(user, 'perfil'):
                perfil = user.perfil
                perfil.telefone = self.cleaned_data.get('telefone', '')
                perfil.cargo = self.cleaned_data.get('cargo', '')
                perfil.recebe_notificacoes = self.cleaned_data.get('recebe_notificacoes', True)
                perfil.save()
                
        return user


class PerfilForm(forms.ModelForm):
    """Formulário para edição do próprio perfil"""
    
    # Campos do User (somente leitura para alguns)
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    first_name = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = PerfilUsuario
        fields = ('foto', 'telefone', 'cargo', 'recebe_notificacoes')
        widgets = {
            'foto': forms.ClearableFileInput(attrs={
                'class': 'form-control',
                'accept': 'image/jpeg,image/png,image/webp',
            }),
            'telefone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '(11) 99999-9999'
            }),
            'cargo': forms.TextInput(attrs={
                'class': 'form-control'
            }),
            'recebe_notificacoes': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            user = self.instance.user
            self.fields['email'].initial = user.email
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name

    def save(self, commit=True):
        perfil = super().save(commit=False)
        
        if commit:
            # Atualizar dados do User
            user = perfil.user
            user.email = self.cleaned_data['email']
            user.first_name = self.cleaned_data['first_name']
            user.last_name = self.cleaned_data['last_name']
            user.save()
            
            perfil.save()
            
        return perfil