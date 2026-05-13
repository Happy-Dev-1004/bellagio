from django import forms
from django.contrib.auth import get_user_model
from decimal import Decimal
from .models import (
    CotacaoDolar, CotacaoBolsa, TipoCafe, QualidadeCafe, EntradaCafe, ItemEntradaCafe,
    ClassificacaoCafe, SimulacaoPreco, Armazem, RegraPrecoQualidade, BoletimBellagio
)
from empresas.middleware import get_current_empresa

User = get_user_model()


class BoletimBellagioForm(forms.ModelForm):
    class Meta:
        model = BoletimBellagio
        fields = ['titulo', 'conteudo', 'data_publicacao', 'ativo',
                  'destaques_dia', 'niveis_resistencia', 'niveis_suporte']
        widgets = {
            'titulo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Atualização da bolsa, Comunicado importante...',
                'maxlength': 200,
            }),
            'conteudo': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 8,
                'placeholder': 'Texto do boletim. As quebras de linha serão preservadas.',
            }),
            'data_publicacao': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }, format='%Y-%m-%dT%H:%M'),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'destaques_dia': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': '- Os futuros do café arábica seguem avançando...\n- Geopolítica e safra ainda no radar.',
            }),
            'niveis_resistencia': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': '300,00\n305,00\n310,00',
            }),
            'niveis_suporte': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': '297,00\n294,00\n288,00',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['data_publicacao'].input_formats = ['%Y-%m-%dT%H:%M']
        self.fields['ativo'].help_text = 'Desmarque para ocultar dos produtores sem deletar.'


class CotacaoDolarForm(forms.ModelForm):
    class Meta:
        model = CotacaoDolar
        fields = ['data_hora', 'valor', 'observacoes']
        widgets = {
            'data_hora': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'form-control'}
            ),
            'valor': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0001'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class CotacaoBolsaForm(forms.ModelForm):
    class Meta:
        model = CotacaoBolsa
        fields = ['data_hora', 'valor', 'observacoes']
        widgets = {
            'data_hora': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'form-control'}
            ),
            'valor': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class TipoCafeForm(forms.ModelForm):
    class Meta:
        model = TipoCafe
        fields = ['codigo', 'nome', 'descricao']
        widgets = {
            'codigo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: B1B, DURO'}),
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Bebida Dura'}),
            'descricao': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class QualidadeCafeForm(forms.ModelForm):
    """Form consolidado de QualidadeCafe (Fase 5 light).

    Agrupa em um único submit: identificação, diferencial/pregão, padrões de
    classificação e bebidas padrão. Substitui os 3 forms legados de Fases 0-3
    (Qualidade, Diferencial, Template).
    """
    class Meta:
        model = QualidadeCafe
        fields = [
            'codigo', 'descricao', 'ativo',
            # Diferencial & pregão
            'diferencial', 'valor_percentual',
            'hora_abertura_pregao', 'hora_fechamento_pregao',
            'usar_base_saca_fixa', 'valor_base_saca',
            # Padrões de classificação
            'peneira_17_padrao', 'catacao_padrao', 'fundo_padrao',
            'broca_padrao', 'impureza_padrao',
            'bebidas_padrao',
        ]
        widgets = {
            'codigo': forms.Select(attrs={'class': 'form-control'}),
            'descricao': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Descrição da qualidade (opcional)'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'diferencial': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0001', 'placeholder': 'Ex: 150.0000'}),
            'valor_percentual': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'placeholder': 'Ex: 2.50'}),
            'hora_abertura_pregao': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'hora_fechamento_pregao': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'usar_base_saca_fixa': forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_usar_base_saca_fixa'}),
            'valor_base_saca': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'placeholder': 'Ex: 1500.00'}),
            'peneira_17_padrao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'catacao_padrao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'fundo_padrao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'broca_padrao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'impureza_padrao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'bebidas_padrao': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        from empresas.middleware import get_current_empresa
        empresa = None
        if user and hasattr(user, 'perfil') and hasattr(user.perfil, 'empresa'):
            empresa = user.perfil.empresa
        elif get_current_empresa():
            empresa = get_current_empresa()

        if empresa:
            self.fields['bebidas_padrao'].queryset = TipoCafe.objects.filter(
                empresa=empresa
            ).order_by('codigo')

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('usar_base_saca_fixa') and not cleaned.get('valor_base_saca'):
            self.add_error(
                'valor_base_saca',
                'Valor Base Saca é obrigatório quando "Usar Base Saca Fixa" está ativado.',
            )
        return cleaned



# DiferencialQualidadeForm removido na Fase 4: campos foram absorvidos em
# QualidadeCafe. O cadastro passa a ser feito na tela consolidada (Fase 5).


class ArmazemForm(forms.ModelForm):
    class Meta:
        model = Armazem
        fields = [
            'nome', 'cnpj', 'cep', 'logradouro', 'numero', 'complemento',
            'bairro', 'cidade', 'estado', 'capacidade_sacas', 'ativo', 'observacoes'
        ]
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control'}),
            'cnpj': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '00.000.000/0000-00'}),
            'cep': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '00000-000'}),
            'logradouro': forms.TextInput(attrs={'class': 'form-control'}),
            'numero': forms.TextInput(attrs={'class': 'form-control'}),
            'complemento': forms.TextInput(attrs={'class': 'form-control'}),
            'bairro': forms.TextInput(attrs={'class': 'form-control'}),
            'cidade': forms.TextInput(attrs={'class': 'form-control'}),
            'estado': forms.TextInput(attrs={'class': 'form-control', 'maxlength': '2', 'placeholder': 'SP'}),
            'capacidade_sacas': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class EntradaCafeForm(forms.ModelForm):
    class Meta:
        model = EntradaCafe
        fields = ['produtor', 'armazem', 'data_entrada', 'numero_documento', 'observacoes']
        widgets = {
            'produtor': forms.Select(attrs={'class': 'form-control'}),
            'armazem': forms.Select(attrs={'class': 'form-control'}),
            'data_entrada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'numero_documento': forms.TextInput(attrs={'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Preencher data de entrada com a data atual para novas entradas
        if not self.instance.pk:  # Nova entrada
            from datetime import date
            self.fields['data_entrada'].initial = date.today()
        
        # Filtrar produtores e armazéns pela empresa do usuário
        empresa = None
        if user and hasattr(user, 'empresa'):
            empresa = user.empresa
        elif get_current_empresa():
            empresa = get_current_empresa()
            
        if empresa:
            from clientes.models import Cliente
            self.fields['produtor'].queryset = Cliente.objects.filter(
                empresa=empresa, ativo=True
            )
            self.fields['armazem'].queryset = Armazem.objects.filter(
                empresa=empresa, ativo=True
            )


class ItemEntradaCafeForm(forms.ModelForm):
    class Meta:
        model = ItemEntradaCafe
        fields = ['entrada', 'codigo_lote', 'tipo_cafe', 'quantidade_sacas', 'peso_saca', 
                  'peso_total_kg', 'tipo_preparo', 'observacoes']
        widgets = {
            'entrada': forms.Select(attrs={'class': 'form-control'}),
            'codigo_lote': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo_cafe': forms.Select(attrs={'class': 'form-control'}),
            'quantidade_sacas': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'peso_total_kg': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'peso_saca': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'tipo_preparo': forms.Select(attrs={'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filtrar entradas pela empresa do usuário
        empresa = None
        if user and hasattr(user, 'empresa'):
            empresa = user.empresa
        elif get_current_empresa():
            empresa = get_current_empresa()
            
        if empresa:
            self.fields['entrada'].queryset = EntradaCafe.objects.filter(empresa=empresa)
            self.fields['tipo_cafe'].queryset = TipoCafe.objects.filter(empresa=empresa)


class ClassificacaoCafeForm(forms.ModelForm):
    class Meta:
        model = ClassificacaoCafe
        fields = [
            'item', 'qualidade', 'peneira_17', 'catacao', 'fundo', 'broca', 'impureza', 'bebidas_tipos', 'observacoes'
        ]
        widgets = {
            'item': forms.Select(attrs={'class': 'form-control'}),
            'qualidade': forms.Select(attrs={'class': 'form-control'}),
            'bebidas_tipos': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filtrar apenas itens e qualidades da empresa do usuário com tratamento de erro
        try:
            if hasattr(self, 'request') and hasattr(self.request, 'user'):
                user = self.request.user
                if hasattr(user, 'perfil') and hasattr(user.perfil, 'empresa'):
                    empresa = user.perfil.empresa
                    self.fields['item'].queryset = ItemEntradaCafe.objects.select_related('entrada', 'tipo_cafe').filter(empresa=empresa)
                    self.fields['qualidade'].queryset = QualidadeCafe.objects.filter(empresa=empresa, ativo=True)
                    self.fields['bebidas_tipos'].queryset = TipoCafe.objects.filter(empresa=empresa).order_by('codigo')
            
            # Obter empresa através do middleware se não foi obtida via user
            empresa = get_current_empresa()
            if empresa:
                self.fields['item'].queryset = ItemEntradaCafe.objects.select_related('entrada', 'tipo_cafe').filter(empresa=empresa)
                self.fields['qualidade'].queryset = QualidadeCafe.objects.filter(empresa=empresa, ativo=True)
                self.fields['bebidas_tipos'].queryset = TipoCafe.objects.filter(empresa=empresa).order_by('codigo')
        except Exception:
            # Se houver erro, usar queryset vazio para evitar crash
            self.fields['item'].queryset = ItemEntradaCafe.objects.none()
            self.fields['qualidade'].queryset = QualidadeCafe.objects.none()
            self.fields['bebidas_tipos'].queryset = TipoCafe.objects.none()
        
        # Armazenar user para auditoria
        self._user = user
        
        # Adicionar classes CSS para campos numéricos
        for field_name in ['peneira_17', 'catacao', 'fundo', 'broca', 'impureza']:
            self.fields[field_name].widget.attrs.update({
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'max': '100'
            })
            
        # Adicionar classes CSS para campos select
        self.fields['item'].widget.attrs.update({'class': 'form-control'})
        self.fields['qualidade'].widget.attrs.update({'class': 'form-control'})

    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Garantir empresa (herdar do item/qualidade, ou middleware)
        if not instance.empresa_id:
            # 1) herdar do item
            try:
                if instance.item_id and getattr(instance.item, 'empresa_id', None):
                    instance.empresa_id = instance.item.empresa_id
            except Exception:
                pass
            # 2) herdar da qualidade
            if not instance.empresa_id:
                try:
                    if instance.qualidade_id and getattr(instance.qualidade, 'empresa_id', None):
                        instance.empresa_id = instance.qualidade.empresa_id
                except Exception:
                    pass
            # 3) fallback: middleware
            if not instance.empresa_id:
                current_empresa = get_current_empresa()
                if current_empresa:
                    instance.empresa_id = current_empresa.id
        
        # Auditoria
        if self._user:
            if not instance.pk and hasattr(instance, 'criado_por'):
                instance.criado_por = self._user
            if hasattr(instance, 'atualizado_por'):
                instance.atualizado_por = self._user
        
        if commit:
            instance.save()
            # Salvar relacionamento ManyToMany
            if 'bebidas_tipos' in self.cleaned_data:
                instance.bebidas_tipos.set(self.cleaned_data['bebidas_tipos'])
                # Recalcular diferencial após salvar as bebidas
                instance.calcular_diferencial()
                instance.save(update_fields=['diferencial_base', 'ajustes_regras', 'diferencial_total'])
        else:
            # Para commit=False, configurar save_m2m
            original_save_m2m = self.save_m2m
            def _save_m2m():
                if original_save_m2m:
                    original_save_m2m()
                if 'bebidas_tipos' in self.cleaned_data:
                    instance.bebidas_tipos.set(self.cleaned_data['bebidas_tipos'])
                    # Recalcular diferencial após salvar as bebidas
                    instance.calcular_diferencial()
                    instance.save(update_fields=['diferencial_base', 'ajustes_regras', 'diferencial_total'])
            self.save_m2m = _save_m2m
        
        return instance


class SimulacaoPrecoForm(forms.ModelForm):
    class Meta:
        model = SimulacaoPreco
        fields = [
            'cotacao_bolsa', 'cotacao_dolar', 'classificacao_cafe', 'qualidade_cafe',
            'bolsa_valor', 'dolar_valor', 'taxa_manual',
            'peneira_17', 'catacao', 'fundo', 'broca', 'impureza', 'bebidas_tipos',
            'peneira_17_produtor', 'catacao_produtor', 'fundo_produtor', 'broca_produtor',
            'impureza_produtor', 'bebidas_tipos_produtor',
            'observacoes'
        ]
        widgets = {
            'cotacao_bolsa': forms.Select(attrs={'class': 'form-control'}),
            'cotacao_dolar': forms.Select(attrs={'class': 'form-control'}),
            'classificacao_cafe': forms.Select(attrs={'class': 'form-control', 'placeholder': 'Selecione um café classificado'}),
            'qualidade_cafe': forms.Select(attrs={'class': 'form-control', 'placeholder': 'Ou selecione uma qualidade'}),
            'bolsa_valor': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.0001'}),
            'dolar_valor': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'taxa_manual': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'peneira_17': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'catacao': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'fundo': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'broca': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'impureza': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0', 'max': '100'}),
            'bebidas_tipos': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
            'peneira_17_produtor': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '—'}),
            'catacao_produtor': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '—'}),
            'fundo_produtor': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '—'}),
            'broca_produtor': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '—'}),
            'impureza_produtor': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '—'}),
            'bebidas_tipos_produtor': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input cliente-bebida-cb'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filtrar querysets pela empresa do usuário
        empresa = None
        if user and hasattr(user, 'empresa'):
            empresa = user.empresa
        elif get_current_empresa():
            empresa = get_current_empresa()

        self._user = user  # Armazenar para auditoria
            
        if empresa:
            # Buscar cotações (no POST usar lista completa para evitar erro de escolha inválida)
            if self.data:
                cotacoes_bolsa_qs = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora')
                cotacoes_dolar_qs = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora')
            else:
                cotacoes_bolsa_qs = CotacaoBolsa.objects.filter(empresa=empresa).order_by('-data_hora')[:10]
                cotacoes_dolar_qs = CotacaoDolar.objects.filter(empresa=empresa).order_by('-data_hora')[:10]
            
            self.fields['cotacao_bolsa'].queryset = cotacoes_bolsa_qs
            self.fields['cotacao_dolar'].queryset = cotacoes_dolar_qs
            self.fields['qualidade_cafe'].queryset = QualidadeCafe.objects.filter(empresa=empresa, ativo=True).order_by('codigo')
            if self.data:
                classificacoes_qs = ClassificacaoCafe.objects.filter(
                    empresa=empresa
                ).select_related('item', 'qualidade').order_by('-criado_em')
            else:
                classificacoes_qs = ClassificacaoCafe.objects.filter(
                    empresa=empresa
                ).select_related('item', 'qualidade').order_by('-criado_em')[:50]
            self.fields['classificacao_cafe'].queryset = classificacoes_qs
            
            # Verificar se há cotações disponíveis
            if not cotacoes_bolsa_qs.exists():
                self.fields['cotacao_bolsa'].widget.attrs['disabled'] = True
                self.fields['cotacao_bolsa'].help_text = "Nenhuma cotação da bolsa encontrada. Cadastre uma nova cotação."
                
            if not cotacoes_dolar_qs.exists():
                self.fields['cotacao_dolar'].widget.attrs['disabled'] = True
                self.fields['cotacao_dolar'].help_text = "Nenhuma cotação do dólar encontrada. Cadastre uma nova cotação."
            
            # Preenchimento automático para nova simulação
            if not self.instance.pk:  # Nova simulação
                # Buscar cotação da bolsa mais recente
                cotacao_bolsa_recente = cotacoes_bolsa_qs.first()
                if cotacao_bolsa_recente:
                    self.fields['cotacao_bolsa'].initial = cotacao_bolsa_recente
                    self.fields['bolsa_valor'].initial = cotacao_bolsa_recente.valor
                    
                # Buscar cotação do dólar mais recente
                cotacao_dolar_recente = cotacoes_dolar_qs.first()
                if cotacao_dolar_recente:
                    self.fields['cotacao_dolar'].initial = cotacao_dolar_recente
                    self.fields['dolar_valor'].initial = cotacao_dolar_recente.valor
                    
                # Taxa padrão
                self.fields['taxa_manual'].initial = Decimal('1.3228')
                
            # Adicionar tipos de café da empresa
            tipos_qs = TipoCafe.objects.filter(empresa=empresa).order_by('codigo')
            self.fields['bebidas_tipos'].queryset = tipos_qs
            self.fields['bebidas_tipos_produtor'].queryset = tipos_qs

        # Campos do Produtor são todos opcionais (o formulário preenche via JS quando há classificação)
        for f in ('peneira_17_produtor', 'catacao_produtor', 'fundo_produtor',
                  'broca_produtor', 'impureza_produtor', 'bebidas_tipos_produtor'):
            self.fields[f].required = False

        # Configurar labels e help_text
        self.fields['classificacao_cafe'].label = "Café Classificado"
        self.fields['classificacao_cafe'].help_text = "Selecione um café já classificado"
        self.fields['qualidade_cafe'].label = "Qualidade do Café"
        self.fields['qualidade_cafe'].help_text = "Ou selecione uma qualidade para usar template padrão"
        
        # Tornar campos opcionais
        self.fields['classificacao_cafe'].required = False
        self.fields['qualidade_cafe'].required = False
        self.fields['cotacao_bolsa'].required = False
        self.fields['cotacao_dolar'].required = False

    def clean(self):
        cleaned_data = super().clean()
        classificacao_cafe = cleaned_data.get('classificacao_cafe')
        qualidade_cafe = cleaned_data.get('qualidade_cafe')

        if not classificacao_cafe and not qualidade_cafe:
            raise forms.ValidationError("Selecione uma classificação do produtor ou um padrão Bellagio.")

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Garantir multi-tenant e auditoria
        if hasattr(self, '_user') and self._user:
            # Definir empresa se não estiver definida
            if not getattr(instance, 'empresa_id', None):
                if hasattr(self._user, 'empresa'):
                    instance.empresa = self._user.empresa
                elif get_current_empresa():
                    instance.empresa = get_current_empresa()
            
            # Auditoria
            if not instance.pk and hasattr(instance, 'criado_por'):
                instance.criado_por = self._user
            if hasattr(instance, 'atualizado_por'):
                instance.atualizado_por = self._user
        
        if commit:
            instance.save()
            # Salvar relacionamento ManyToMany
            if 'bebidas_tipos' in self.cleaned_data:
                instance.bebidas_tipos.set(self.cleaned_data['bebidas_tipos'])
                # Recalcular proposta após salvar as bebidas
                instance.calcular_proposta()
                instance.save(update_fields=['diferencial_aplicado', 'resultado1', 'resultado2', 'proposta'])
        else:
            # Para commit=False, configurar save_m2m
            original_save_m2m = self.save_m2m
            def _save_m2m():
                if original_save_m2m:
                    original_save_m2m()
                if 'bebidas_tipos' in self.cleaned_data:
                    instance.bebidas_tipos.set(self.cleaned_data['bebidas_tipos'])
                    # Recalcular proposta após salvar as bebidas
                    instance.calcular_proposta()
                    instance.save(update_fields=['diferencial_aplicado', 'resultado1', 'resultado2', 'proposta'])
            self.save_m2m = _save_m2m
        
        return instance


# Formulário para itens da entrada (para JavaScript dinâmico)
class ItemEntradaCafeInlineForm(forms.ModelForm):
    """Formulário simplificado para uso em JavaScript inline."""
    class Meta:
        model = ItemEntradaCafe
        fields = ['codigo_lote', 'tipo_cafe', 'quantidade_sacas', 'peso_saca', 
                  'peso_total_kg', 'tipo_preparo', 'observacoes']
        widgets = {
            'codigo_lote': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
            'tipo_cafe': forms.Select(attrs={'class': 'form-control form-control-sm'}),
            'quantidade_sacas': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.01'}),
            'peso_total_kg': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.001'}),
            'peso_saca': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'step': '0.001'}),
            'tipo_preparo': forms.Select(attrs={'class': 'form-control form-control-sm'}),
            'observacoes': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
        }

    def __init__(self, *args, **kwargs):
        empresa = kwargs.pop('empresa', None)
        super().__init__(*args, **kwargs)
        
        if empresa:
            self.fields['tipo_cafe'].queryset = TipoCafe.objects.filter(empresa=empresa)


# Aliases para compatibilidade
RecebimentoCafeForm = EntradaCafeForm
LoteForm = ItemEntradaCafeForm
ClassificacaoFisicaForm = ClassificacaoCafeForm
PerfilBebidaForm = ClassificacaoCafeForm
MercadoDiarioForm = CotacaoDolarForm
TabelaDiferencialForm = TipoCafeForm
PropostaCompraForm = SimulacaoPrecoForm
ResumoCartaoForm = ClassificacaoCafeForm


# TemplateQualidadeCafeForm removido na Fase 4: os campos padrão foram absorvidos
# em QualidadeCafe e serão editados na tela consolidada (Fase 5).


class RegraPrecoQualidadeForm(forms.ModelForm):
    class Meta:
        model = RegraPrecoQualidade
        fields = [
            'qualidade', 'modo', 'campo_classificacao', 'valor_minimo', 'valor_maximo',
            'intervalo_progressivo', 'direcao_progressiva', 'valor_referencia',
            'bebidas_aplicaveis', 'ajuste_preco', 'descricao', 'observacoes', 'ativo'
        ]
        widgets = {
            'qualidade': forms.Select(attrs={'class': 'form-control'}),
            'modo': forms.Select(attrs={'class': 'form-control'}),
            'campo_classificacao': forms.Select(attrs={'class': 'form-control'}),
            'valor_minimo': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'min': '0', 'max': '100'}),
            'valor_maximo': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'min': '0', 'max': '100'}),
            'intervalo_progressivo': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'min': '0.01', 'max': '100'}),
            'direcao_progressiva': forms.Select(attrs={'class': 'form-control'}),
            'valor_referencia': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'min': '0', 'max': '100'}),
            'bebidas_aplicaveis': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
            'ajuste_preco': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'descricao': forms.TextInput(attrs={'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Filtrar qualidades pela empresa do usuário e reter contexto para o save()
        empresa = None
        if user and hasattr(user, 'empresa'):
            empresa = user.empresa
        elif get_current_empresa():
            empresa = get_current_empresa()
        
        if empresa:
            self.fields['qualidade'].queryset = QualidadeCafe.objects.filter(
                empresa=empresa, ativo=True
            ).order_by('codigo')
            self.fields['bebidas_aplicaveis'].queryset = TipoCafe.objects.filter(
                empresa=empresa
            ).order_by('codigo')
        
        self._empresa = empresa
        self._user = user

    def clean(self):
        from django.core.exceptions import ValidationError
        cleaned_data = super().clean()
        modo = cleaned_data.get('modo')
        campo_classificacao = cleaned_data.get('campo_classificacao')
        valor_minimo = cleaned_data.get('valor_minimo')
        valor_maximo = cleaned_data.get('valor_maximo')
        intervalo_progressivo = cleaned_data.get('intervalo_progressivo')
        direcao_progressiva = cleaned_data.get('direcao_progressiva')
        valor_referencia = cleaned_data.get('valor_referencia')

        if modo == 'PROGRESSIVA':
            if not campo_classificacao:
                raise ValidationError({'campo_classificacao': 'Campo é obrigatório para regras progressivas.'})
            if not intervalo_progressivo:
                raise ValidationError({'intervalo_progressivo': 'Intervalo é obrigatório para regras progressivas.'})
            if not direcao_progressiva:
                raise ValidationError({'direcao_progressiva': 'Direção é obrigatória para regras progressivas.'})
            if valor_referencia is None:
                raise ValidationError({'valor_referencia': 'Valor de referência é obrigatório para regras progressivas.'})
            cleaned_data['valor_minimo'] = None
            cleaned_data['valor_maximo'] = None
        elif modo == 'BEBIDA':
            if not cleaned_data.get('bebidas_aplicaveis'):
                raise ValidationError({'bebidas_aplicaveis': 'Selecione ao menos uma bebida para regras de bebida.'})
            cleaned_data['valor_minimo'] = None
            cleaned_data['valor_maximo'] = None
            cleaned_data['intervalo_progressivo'] = None
            cleaned_data['direcao_progressiva'] = ''
            cleaned_data['valor_referencia'] = None
            cleaned_data['campo_classificacao'] = ''
        elif modo == 'FAIXA':
            if not campo_classificacao:
                raise ValidationError({'campo_classificacao': 'Campo é obrigatório para regras de faixa.'})
            if valor_minimo is None:
                raise ValidationError({'valor_minimo': 'Valor mínimo é obrigatório para regras de faixa.'})
            if valor_maximo is None:
                raise ValidationError({'valor_maximo': 'Valor máximo é obrigatório para regras de faixa.'})
            if valor_minimo >= valor_maximo:
                raise ValidationError({'valor_maximo': 'Valor máximo deve ser maior que o mínimo.'})
            cleaned_data['intervalo_progressivo'] = None
            cleaned_data['direcao_progressiva'] = ''
            cleaned_data['valor_referencia'] = None
        else:
            raise ValidationError({'modo': 'Modo é obrigatório.'})

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Garantir multi-tenant e auditoria
        if not getattr(instance, 'empresa_id', None) and self._empresa:
            instance.empresa = self._empresa
        if not instance.pk and self._user:
            # Campos do modelo base: criado_por / atualizado_por
            if hasattr(instance, 'criado_por'):
                instance.criado_por = self._user
        if self._user and hasattr(instance, 'atualizado_por'):
            instance.atualizado_por = self._user
        
        if commit:
            instance.save()
            # Salvar relacionamentos ManyToMany após salvar a instância
            if 'bebidas_aplicaveis' in self.cleaned_data:
                instance.bebidas_aplicaveis.set(self.cleaned_data['bebidas_aplicaveis'])
        else:
            # Para commit=False, precisamos configurar o save_m2m para salvar depois
            original_save_m2m = self.save_m2m
            def _save_m2m():
                if original_save_m2m:
                    original_save_m2m()
                if 'bebidas_aplicaveis' in self.cleaned_data:
                    instance.bebidas_aplicaveis.set(self.cleaned_data['bebidas_aplicaveis'])
            self.save_m2m = _save_m2m
            
        return instance