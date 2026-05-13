from django import forms
from django.core.exceptions import ValidationError
from .models import Empresa, EmpresaUsuario
from .validators import format_cnpj, validate_cnpj


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        fields = [
            'logo', 'paleta_visual',
            'razao_social', 'nome_fantasia', 'cnpj', 'inscricao_estadual', 'inscricao_municipal',
            'telefone', 'telefone_secundario', 'whatsapp', 'email', 'site',
            'cep', 'endereco', 'numero', 'complemento', 'bairro', 'cidade', 'estado', 'pais',
            'data_abertura', 'natureza_juridica', 'regime_tributario', 'capital_social',
            'ativa', 'patio_latitude', 'patio_longitude',
        ]
        widgets = {
            'cnpj': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'XX.XXX.XXX/XXXX-XX',
                'data-mask': '00.000.000/0000-00',
                'maxlength': '18'
            }),
            'cep': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'XXXXX-XXX',
                'data-mask': '00000-000',
                'maxlength': '9'
            }),
            'telefone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '(XX) XXXXX-XXXX',
                'data-mask': '(00) 00000-0000',
                'maxlength': '15'
            }),
            'telefone_secundario': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '(XX) XXXXX-XXXX',
                'data-mask': '(00) 00000-0000',
                'maxlength': '15'
            }),
            'whatsapp': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '5535999999999',
                'maxlength': '20',
            }),
            'data_abertura': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control'
            }),
            'capital_social': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0'
            }),
            'razao_social': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Razão social da empresa'
            }),
            'nome_fantasia': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome fantasia da empresa'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'empresa@exemplo.com'
            }),
            'site': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://www.exemplo.com'
            }),
        }

    def clean_cnpj(self):
        """Valida e formata o CNPJ."""
        cnpj = self.cleaned_data.get('cnpj')
        if cnpj:
            # Valida o CNPJ (levanta ValidationError se inválido)
            validate_cnpj(cnpj)
            # Retorna formatado
            return format_cnpj(cnpj)
        return cnpj

    def clean_razao_social(self):
        """Remove espaços extras da razão social."""
        razao_social = self.cleaned_data.get('razao_social')
        if razao_social:
            return ' '.join(razao_social.split())
        return razao_social

    def clean_nome_fantasia(self):
        """Remove espaços extras do nome fantasia."""
        nome_fantasia = self.cleaned_data.get('nome_fantasia')
        if nome_fantasia:
            return ' '.join(nome_fantasia.split())
        return nome_fantasia

    def clean_email(self):
        """Normaliza o email para minúsculas."""
        email = self.cleaned_data.get('email')
        if email:
            return email.lower().strip()
        return email


class EmpresaUsuarioForm(forms.ModelForm):
    class Meta:
        model = EmpresaUsuario
        fields = ['usuario', 'papel', 'ativo']
        widgets = {
            'usuario': forms.Select(attrs={'class': 'form-select'}),
            'papel': forms.Select(attrs={'class': 'form-select'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }