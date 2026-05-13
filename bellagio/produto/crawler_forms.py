from django import forms
from django.core.validators import URLValidator
from .models import CrawlerConfig, CrawlerAgendamento


class CrawlerConfigForm(forms.ModelForm):
    """Formulário para configuração de crawlers."""
    
    class Meta:
        model = CrawlerConfig
        fields = [
            'nome', 'tipo', 'metodo', 'url_origem', 'css_selector', 'xpath_selector',
            'json_path', 'api_parametros',
            'periodicidade', 'horario_execucao', 'status', 'ativo',
            'timeout_segundos', 'user_agent', 'regex_validacao',
            'valor_minimo', 'valor_maximo', 'observacoes'
        ]
        
        widgets = {
            'nome': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome do crawler'
            }),
            'tipo': forms.Select(attrs={
                'class': 'form-select'
            }),
            'metodo': forms.Select(attrs={
                'class': 'form-select'
            }),
            'url_origem': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://exemplo.com/pagina'
            }),
            'css_selector': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '.price-value, #cotacao, [data-price]'
            }),
            'xpath_selector': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '//span[@class="price"]'
            }),
            'json_path': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'value[0].cotacaoVenda'
            }),
            'api_parametros': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': '{"data_hoje": "{{data_hoje}}", "formato": "json"}'
            }),
            'periodicidade': forms.Select(attrs={
                'class': 'form-select'
            }),
            'horario_execucao': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time'
            }),
            'status': forms.Select(attrs={
                'class': 'form-select'
            }),
            'ativo': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'timeout_segundos': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 5,
                'max': 300
            }),
            'user_agent': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }),
            'regex_validacao': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': r'^\d+[.,]\d+$'
            }),
            'valor_minimo': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01'
            }),
            'valor_maximo': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01'
            }),
            'observacoes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4
            }),
        }
        
        help_texts = {
            'metodo': 'Método para extrair dados: HTML Scraping ou JSON API',
            'css_selector': 'Seletor CSS para encontrar o elemento com o valor (apenas para HTML)',
            'xpath_selector': 'Alternativa ao CSS Selector usando XPath (apenas para HTML)',
            'json_path': 'Caminho para o valor no JSON (ex: value[0].cotacaoVenda)',
            'api_parametros': 'Parâmetros dinâmicos da API em formato JSON',
            'regex_validacao': 'Expressão regular para validar o valor extraído',
            'timeout_segundos': 'Tempo limite para a requisição (5-300 segundos)',
            'valor_minimo': 'Valor mínimo esperado para validação',
            'valor_maximo': 'Valor máximo esperado para validação',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Campos obrigatórios
        self.fields['nome'].required = True
        self.fields['tipo'].required = True
        self.fields['url_origem'].required = True
        self.fields['metodo'].required = True
    
    def clean(self):
        cleaned_data = super().clean()
        metodo = cleaned_data.get('metodo')
        css_selector = cleaned_data.get('css_selector')
        xpath_selector = cleaned_data.get('xpath_selector')
        json_path = cleaned_data.get('json_path')
        
        # Validação baseada no método selecionado
        if metodo == 'HTML_SCRAPING':
            # Para HTML scraping, pelo menos um seletor deve ser fornecido
            if not css_selector and not xpath_selector:
                raise forms.ValidationError(
                    'Para HTML Scraping, pelo menos um seletor (CSS ou XPath) deve ser fornecido.'
                )
        elif metodo == 'JSON_API':
            # Para JSON API, o json_path é obrigatório
            if not json_path:
                raise forms.ValidationError(
                    'Para JSON API, o caminho JSON (JSON Path) é obrigatório.'
                )
        
        # Validação de URL
        url_origem = cleaned_data.get('url_origem')
        if url_origem:
            validator = URLValidator()
            try:
                validator(url_origem)
            except forms.ValidationError:
                raise forms.ValidationError('URL de origem inválida.')
        
        # Validação de valores min/max
        valor_minimo = cleaned_data.get('valor_minimo')
        valor_maximo = cleaned_data.get('valor_maximo')
        
        if valor_minimo and valor_maximo and valor_minimo >= valor_maximo:
            raise forms.ValidationError(
                'Valor mínimo deve ser menor que o valor máximo.'
            )
        
        return cleaned_data


class CrawlerAgendamentoDirectForm(forms.ModelForm):
    """Formulário para agendamentos de crawlers com seleção de crawler."""
    
    crawler = forms.ModelChoiceField(
        queryset=None,  # Será definido na view
        empty_label="Selecione um crawler",
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        help_text='Selecione o crawler que será executado'
    )
    
    class Meta:
        model = CrawlerAgendamento
        fields = [
            'nome', 'crawler', 'descricao', 'data_inicio', 'data_fim',
            'periodicidade', 'horario_inicio', 'horario_fim', 'status'
        ]
        
        widgets = {
            'nome': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome do agendamento'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Descrição opcional do agendamento'
            }),
            'data_inicio': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'data_fim': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'periodicidade': forms.Select(attrs={
                'class': 'form-select'
            }),
            'horario_inicio': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time'
            }),
            'horario_fim': forms.TimeInput(attrs={
                'class': 'form-control', 
                'type': 'time'
            }),
            'status': forms.Select(attrs={
                'class': 'form-select'
            }),
        }
        
        help_texts = {
            'data_inicio': 'Data e hora para iniciar as execuções',
            'data_fim': 'Data e hora para parar as execuções (opcional)',
            'periodicidade': 'Frequência das execuções automáticas',
            'horario_inicio': 'Horário de início das execuções diárias (apenas para periodicidades < 1 dia)',
            'horario_fim': 'Horário de fim das execuções diárias (apenas para periodicidades < 1 dia)',
        }
    
    def __init__(self, *args, **kwargs):
        crawlers_queryset = kwargs.pop('crawlers_queryset', None)
        super().__init__(*args, **kwargs)
        
        if crawlers_queryset is not None:
            self.fields['crawler'].queryset = crawlers_queryset
        
        # Campos obrigatórios
        self.fields['nome'].required = True
        self.fields['crawler'].required = True
        self.fields['data_inicio'].required = True
        self.fields['periodicidade'].required = True
    
    def clean(self):
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')
        periodicidade = cleaned_data.get('periodicidade')
        horario_inicio = cleaned_data.get('horario_inicio')
        horario_fim = cleaned_data.get('horario_fim')
        
        if data_inicio and data_fim and data_inicio >= data_fim:
            raise forms.ValidationError(
                'Data de início deve ser anterior à data de fim.'
            )
            
        # Validar janela de horário para periodicidades intraday
        periodicidades_intraday = ['5SEG', '10SEG', '15SEG', '30SEG', '60SEG', '5MIN', '15MIN', '30MIN', '1HORA', '2HORAS', '4HORAS']
        
        if periodicidade in periodicidades_intraday:
            if horario_inicio and horario_fim:
                if horario_inicio >= horario_fim:
                    raise forms.ValidationError(
                        'Horário de início deve ser anterior ao horário de fim.'
                    )
            elif horario_inicio or horario_fim:
                raise forms.ValidationError(
                    'Para periodicidades menores que 1 dia, informe tanto o horário de início quanto o de fim, ou deixe ambos em branco.'
                )
        
        return cleaned_data


class CrawlerAgendamentoForm(forms.ModelForm):
    """Formulário para agendamentos de crawlers."""
    
    class Meta:
        model = CrawlerAgendamento
        fields = [
            'nome', 'descricao', 'data_inicio', 'data_fim',
            'periodicidade', 'horario_inicio', 'horario_fim', 'status'
        ]
        
        widgets = {
            'nome': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome do agendamento'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Descrição opcional do agendamento'
            }),
            'data_inicio': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'data_fim': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'periodicidade': forms.Select(attrs={
                'class': 'form-select'
            }),
            'horario_inicio': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time'
            }),
            'horario_fim': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time'
            }),
            'status': forms.Select(attrs={
                'class': 'form-select'
            }),
        }
        
        help_texts = {
            'data_inicio': 'Data e hora para iniciar as execuções',
            'data_fim': 'Data e hora para parar as execuções (opcional)',
            'periodicidade': 'Frequência das execuções automáticas',
            'horario_inicio': 'Horário de início das execuções diárias (apenas para periodicidades < 1 dia)',
            'horario_fim': 'Horário de fim das execuções diárias (apenas para periodicidades < 1 dia)',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Campos obrigatórios
        self.fields['nome'].required = True
        self.fields['data_inicio'].required = True
        self.fields['periodicidade'].required = True
    
    def clean(self):
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')
        periodicidade = cleaned_data.get('periodicidade')
        horario_inicio = cleaned_data.get('horario_inicio')
        horario_fim = cleaned_data.get('horario_fim')
        
        if data_inicio and data_fim and data_inicio >= data_fim:
            raise forms.ValidationError(
                'Data de início deve ser anterior à data de fim.'
            )
            
        # Validar janela de horário para periodicidades intraday
        periodicidades_intraday = ['5SEG', '10SEG', '15SEG', '30SEG', '60SEG', '5MIN', '15MIN', '30MIN', '1HORA', '2HORAS', '4HORAS']
        
        if periodicidade in periodicidades_intraday:
            if horario_inicio and horario_fim:
                if horario_inicio >= horario_fim:
                    raise forms.ValidationError(
                        'Horário de início deve ser anterior ao horário de fim.'
                    )
            elif horario_inicio or horario_fim:
                raise forms.ValidationError(
                    'Para periodicidades menores que 1 dia, informe tanto o horário de início quanto o de fim, ou deixe ambos em branco.'
                )
        
        return cleaned_data


class CrawlerTesteForm(forms.Form):
    """Formulário para testar configurações de crawler."""
    
    url_origem = forms.URLField(
        label='URL de Teste',
        widget=forms.URLInput(attrs={
            'class': 'form-control',
            'placeholder': 'https://exemplo.com/pagina'
        })
    )
    
    css_selector = forms.CharField(
        label='CSS Selector',
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '.price-value, #cotacao'
        })
    )
    
    xpath_selector = forms.CharField(
        label='XPath Selector',
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '//span[@class="price"]'
        })
    )
    
    usar_selenium = forms.BooleanField(
        label='Usar Selenium (JavaScript)',
        required=False,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        css_selector = cleaned_data.get('css_selector')
        xpath_selector = cleaned_data.get('xpath_selector')
        
        if not css_selector and not xpath_selector:
            raise forms.ValidationError(
                'Pelo menos um seletor (CSS ou XPath) deve ser fornecido.'
            )
        
        return cleaned_data