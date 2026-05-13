from django import forms
from django.forms import inlineformset_factory
from django.contrib.auth.models import User
from .models import Cliente, Endereco, Contato, TipoEndereco, TipoContato
from .validators import format_cpf
from empresas.validators import format_cnpj


class ClienteForm(forms.ModelForm):
    """
    Formulário para criar/editar clientes
    """
    
    class Meta:
        model = Cliente
        fields = [
            'tipo_pessoa', 'nome_completo', 'cpf', 'rg', 'data_nascimento',
            'razao_social', 'nome_fantasia', 'cnpj', 'inscricao_estadual',
            'email', 'observacoes', 'ativo', 'usuario'
        ]
        widgets = {
            'tipo_pessoa': forms.Select(
                attrs={
                    'class': 'form-select',
                    'onchange': 'togglePessoaFields()'
                }
            ),
            'nome_completo': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Nome completo do cliente'
                }
            ),
            'cpf': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': '000.000.000-00',
                    'data-mask': '000.000.000-00'
                }
            ),
            'rg': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'RG do cliente'
                }
            ),
            'data_nascimento': forms.DateInput(
                attrs={
                    'class': 'form-control',
                    'type': 'date'
                }
            ),
            'razao_social': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Razão social da empresa'
                }
            ),
            'nome_fantasia': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Nome fantasia da empresa'
                }
            ),
            'cnpj': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': '00.000.000/0000-00',
                    'data-mask': '00.000.000/0000-00'
                }
            ),
            'inscricao_estadual': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Inscrição estadual'
                }
            ),
            'email': forms.EmailInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'email@exemplo.com'
                }
            ),
            'observacoes': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Observações sobre o cliente'
                }
            ),
            'ativo': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input'
                }
            ),
            'usuario': forms.Select(
                attrs={
                    'class': 'form-select'
                }
            )
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Configurar queryset para usuários
        self.fields['usuario'].queryset = User.objects.filter(
            is_active=True
        ).exclude(
            cliente__isnull=False  # Excluir usuários já vinculados a outros clientes
        )
        self.fields['usuario'].empty_label = "Nenhum usuário vinculado"
        
        # Se estamos editando, incluir o usuário atual se existir
        if self.instance.pk and self.instance.usuario:
            current_user = self.instance.usuario
            # Usar Q objects ao invés de union() para evitar problemas com get()
            from django.db.models import Q
            self.fields['usuario'].queryset = User.objects.filter(
                Q(is_active=True) & 
                (Q(cliente__isnull=True) | Q(pk=current_user.pk))
            )
    
    def clean_cpf(self):
        cpf = self.cleaned_data.get('cpf')
        if cpf:
            return format_cpf(cpf)
        return cpf
    
    def clean_cnpj(self):
        cnpj = self.cleaned_data.get('cnpj')
        if cnpj:
            return format_cnpj(cnpj)
        return cnpj
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            return email.lower().strip()
        return email
    
    def clean(self):
        cleaned_data = super().clean()
        tipo_pessoa = cleaned_data.get('tipo_pessoa')
        
        if tipo_pessoa == 'F':
            # Validações para pessoa física
            if not cleaned_data.get('nome_completo'):
                self.add_error('nome_completo', 'Nome completo é obrigatório para pessoa física.')
            if not cleaned_data.get('cpf'):
                self.add_error('cpf', 'CPF é obrigatório para pessoa física.')
        
        elif tipo_pessoa == 'J':
            # Validações para pessoa jurídica
            if not cleaned_data.get('razao_social'):
                self.add_error('razao_social', 'Razão social é obrigatória para pessoa jurídica.')
            if not cleaned_data.get('cnpj'):
                self.add_error('cnpj', 'CNPJ é obrigatório para pessoa jurídica.')
        
        return cleaned_data


class EnderecoForm(forms.ModelForm):
    """
    Formulário para endereços do cliente
    """
    
    def clean_estado(self):
        estado = self.cleaned_data.get('estado')
        if estado:
            # Converter para maiúsculo e remover espaços
            estado = estado.strip().upper()
            # Validar se tem exatamente 2 letras
            if len(estado) != 2 or not estado.isalpha():
                raise forms.ValidationError('Estado deve ter exatamente 2 letras (ex: SP)')
            return estado
        return estado
    
    class Meta:
        model = Endereco
        fields = [
            'tipo', 'cep', 'logradouro', 'numero', 'complemento',
            'bairro', 'cidade', 'estado', 'pais', 'principal'
        ]
        widgets = {
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'cep': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': '00000-000',
                    'data-mask': '00000-000'
                }
            ),
            'logradouro': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Rua, Avenida, etc.'
                }
            ),
            'numero': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Número'
                }
            ),
            'complemento': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Apto, Bloco, etc.'
                }
            ),
            'bairro': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Bairro'
                }
            ),
            'cidade': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Cidade'
                }
            ),
            'estado': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'SP',
                    'maxlength': '2',
                    'style': 'text-transform: uppercase;'
                }
            ),
            'pais': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'País'
                }
            ),
            'principal': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input'
                }
            )
        }


class ContatoForm(forms.ModelForm):
    """
    Formulário para contatos do cliente
    """
    
    class Meta:
        model = Contato
        fields = ['tipo', 'valor', 'observacoes', 'principal']
        widgets = {
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'valor': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Valor do contato'
                }
            ),
            'observacoes': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Observações (opcional)'
                }
            ),
            'principal': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input'
                }
            )
        }


# FormSets para múltiplos endereços e contatos
EnderecoFormSet = inlineformset_factory(
    Cliente,
    Endereco,
    form=EnderecoForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)

ContatoFormSet = inlineformset_factory(
    Cliente,
    Contato,
    form=ContatoForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False
)