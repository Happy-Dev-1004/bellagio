import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

User = get_user_model()
PRODUTOR_MODEL = getattr(settings, "PRODUTOR_MODEL", "clientes.Cliente")  # seu model de produtor/cliente


# =============== Base ===============
class TimeStampedTenantAudited(models.Model):
    """Base com multi-tenant e auditoria."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    empresa = models.ForeignKey(
        "empresas.Empresa", on_delete=models.PROTECT, related_name="%(class)s"
    )

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="%(class)s_criados"
    )
    atualizado_por = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="%(class)s_atualizados"
    )

    class Meta:
        abstract = True


# =============== Tabelas de cotação (simples) ===============
class CotacaoDolar(TimeStampedTenantAudited):
    """Apenas data/hora, valor do dólar e observações."""
    data_hora = models.DateTimeField(db_index=True)
    valor = models.DecimalField(max_digits=12, decimal_places=4, validators=[MinValueValidator(0)])
    observacoes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-data_hora"]
        unique_together = ("empresa", "data_hora")

    def __str__(self):
        return f"Dólar {self.data_hora:%d/%m/%Y %H:%M} = {self.valor}"


class NoticiaCafe(TimeStampedTenantAudited):
    """Notícias sobre café extraídas do Investing.com"""
    titulo = models.CharField(max_length=300)
    descricao = models.TextField(blank=True)
    url_noticia = models.URLField(unique=True)  # URL da notícia original
    fonte = models.CharField(max_length=100)  # Reuters, Poder360, etc
    data_publicacao = models.DateTimeField()
    url_imagem_original = models.URLField(blank=True)  # URL original da imagem
    imagem = models.ImageField(upload_to='noticias/cafe/', blank=True, null=True)  # Imagem baixada
    hash_conteudo = models.CharField(max_length=64, unique=True)  # Para evitar duplicatas
    
    class Meta:
        ordering = ["-data_publicacao"]
        indexes = [
            models.Index(fields=['-data_publicacao']),
            models.Index(fields=['fonte']),
        ]
    
    def __str__(self):
        return f"{self.titulo[:50]}... - {self.fonte}"

    @property
    def imagem_url(self):
        """Retorna URL da imagem local ou original"""
        if self.imagem:
            return self.imagem.url
        return self.url_imagem_original


class CotacaoBolsa(TimeStampedTenantAudited):
    """Apenas data/hora, valor da bolsa e observações."""
    data_hora = models.DateTimeField(db_index=True)
    valor = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    observacoes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-data_hora"]
        unique_together = ("empresa", "data_hora")

    def __str__(self):
        return f"Bolsa {self.data_hora:%d/%m/%Y %H:%M} = {self.valor}"


class BoletimBellagio(TimeStampedTenantAudited):
    """Boletins/informativos publicados pela Bellagio para os produtores."""
    titulo = models.CharField("Título", max_length=200)
    conteudo = models.TextField("Conteúdo")
    ativo = models.BooleanField("Publicado", default=True)
    data_publicacao = models.DateTimeField("Data de publicação")
    niveis_resistencia = models.TextField(
        "Níveis de resistência", blank=True,
        help_text="Um valor por linha. Ex.: 300,00 / 305,00 / 310,00",
    )
    niveis_suporte = models.TextField(
        "Níveis de suporte", blank=True,
        help_text="Um valor por linha. Ex.: 297,00 / 294,00 / 288,00",
    )
    destaques_dia = models.TextField(
        "Destaques do dia", blank=True,
        help_text="Pontos principais do dia em formato livre. Aparece no card de destaque ao produtor.",
    )

    class Meta:
        ordering = ["-data_publicacao"]
        verbose_name = "Boletim Bellagio"
        verbose_name_plural = "Boletins Bellagio"
        indexes = [
            models.Index(fields=["-data_publicacao"]),
            models.Index(fields=["ativo", "-data_publicacao"]),
        ]

    def __str__(self):
        return f"{self.titulo} ({self.data_publicacao:%d/%m/%Y})"


# =============== Tipos de café ===============
class TipoCafe(TimeStampedTenantAudited):
    """Cadastro de tipos (ex.: B1B, B2B, Duro, Riado, Rio, etc)."""
    codigo = models.CharField(max_length=20, db_index=True)     # ex.: B1B, DURO
    nome = models.CharField(max_length=100)                      # ex.: Bebida Dura
    descricao = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("empresa", "codigo")
        ordering = ["codigo"]

    def __str__(self):
        return f"{self.codigo} - {self.nome}"


# =============== Qualidade do café ===============
class QualidadeCafe(TimeStampedTenantAudited):
    """Cadastro de qualidades de café B1B até B10B."""
    
    QUALIDADE_CHOICES = [
        ('B1B', 'B1B'),
        ('B2B', 'B2B'),
        ('B3B', 'B3B'),
        ('B4B', 'B4B'),
        ('B5B', 'B5B'),
        ('B6B', 'B6B'),
        ('B7B', 'B7B'),
        ('B8B', 'B8B'),
        ('B9B', 'B9B'),
        ('B10B', 'B10B'),
    ]
    
    codigo = models.CharField("Código", max_length=10, choices=QUALIDADE_CHOICES, db_index=True)
    descricao = models.TextField("Descrição", blank=True, default="")
    ativo = models.BooleanField("Ativo", default=True)

    # === Diferencial (absorvido de DiferencialQualidade na Fase 4) ===
    # null=True preserva a semântica "ainda não configurado" que o código
    # consumidor usa hoje (ex.: ClassificacaoCafe.calcular_diferencial e
    # SimulacaoPreco.calcular_proposta tratam ausência como diferencial_base=0).
    diferencial = models.DecimalField(
        "Diferencial (cents/lb)", max_digits=10, decimal_places=4,
        null=True, blank=True,
        help_text="Prêmio/desconto base desta qualidade (positivo ou negativo).",
    )
    valor_percentual = models.DecimalField(
        "Valor Percentual (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
        help_text="Percentual adicional aplicado fora do pregão ou em fim de semana.",
    )
    hora_abertura_pregao = models.TimeField(
        "Abertura do pregão", null=True, blank=True,
    )
    hora_fechamento_pregao = models.TimeField(
        "Fechamento do pregão", null=True, blank=True,
    )
    usar_base_saca_fixa = models.BooleanField(
        "Usar base saca fixa", default=False,
    )
    valor_base_saca = models.DecimalField(
        "Valor base por saca (R$)", max_digits=12, decimal_places=2,
        null=True, blank=True,
    )

    # === Template/padrão (absorvido de TemplateQualidadeCafe na Fase 4) ===
    peneira_17_padrao = models.DecimalField(
        "Peneira 17 padrão (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
    )
    catacao_padrao = models.DecimalField(
        "Catação padrão (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
    )
    fundo_padrao = models.DecimalField(
        "Fundo padrão (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
    )
    broca_padrao = models.DecimalField(
        "Broca padrão (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
    )
    impureza_padrao = models.DecimalField(
        "Impureza padrão (%)", max_digits=5, decimal_places=2,
        null=True, blank=True,
    )
    bebidas_padrao = models.ManyToManyField(
        "TipoCafe",
        blank=True,
        related_name="qualidades_padrao",
        verbose_name="Bebidas padrão",
        help_text="Tipos de café/bebida padrão para esta qualidade.",
    )

    class Meta:
        unique_together = ("empresa", "codigo")
        ordering = ["codigo"]
        verbose_name = "Qualidade do Café"
        verbose_name_plural = "Qualidades do Café"

    def __str__(self):
        return self.codigo

    # Propriedade pra compat com código legado que acessa `qualidade.diferenciais.first()`.
    # Durante a migração Fase 4, alguns call-sites ainda podem usar esse atalho.
    # Será removido assim que todos migrarem.
    @property
    def catacao_total_padrao(self):
        """Soma de catação + fundo padrão (para comparar com regra CATACAO_TOTAL)."""
        from decimal import Decimal
        return (self.catacao_padrao or Decimal("0")) + (self.fundo_padrao or Decimal("0"))


# DiferencialQualidade e TemplateQualidadeCafe foram absorvidos em QualidadeCafe
# na Fase 4. Os dois models não existem mais — seus campos vivem em QualidadeCafe
# diretamente (diferencial, valor_percentual, hora_*, usar_base_saca_fixa,
# valor_base_saca, peneira_17_padrao, catacao_padrao, fundo_padrao, broca_padrao,
# impureza_padrao, bebidas_padrao M2M).


# =============== Regras de Preço ===============  
class RegraPrecoQualidade(TimeStampedTenantAudited):
    """
    Regras de preço para cada qualidade.

    Desde Fase 3, o modelo foi simplificado para 3 modos mutuamente exclusivos
    via campo `modo`:
      - FAIXA       → valor_minimo ≤ campo_classificacao ≤ valor_maximo → soma ajuste_preco
      - PROGRESSIVA → a cada intervalo (acima/abaixo de valor_referencia) do campo_classificacao
      - BEBIDA      → se bebidas_aplicaveis ∩ bebidas da classificação ≠ ∅ → soma ajuste_preco

    Os campos legados `tipo_regra` e `eh_progressiva` foram removidos.
    """
    MODO_CHOICES = [
        ('FAIXA', 'Faixa numérica'),
        ('PROGRESSIVA', 'Progressiva'),
        ('BEBIDA', 'Bebida'),
    ]

    CAMPO_CLASSIFICACAO_CHOICES = [
        ('PENEIRA', 'Peneira 17'),
        ('CATACAO', 'Catação'),
        ('FUNDO', 'Fundo'),
        ('BROCA', 'Broca'),
        ('IMPUREZA', 'Impureza'),
        ('CATACAO_TOTAL', 'Catação Total'),
    ]

    DIRECAO_PROGRESSIVA_CHOICES = [
        ('MENOS', 'A menos'),
        ('MAIS', 'A mais'),
    ]

    qualidade = models.ForeignKey(
        QualidadeCafe,
        on_delete=models.CASCADE,
        verbose_name='Qualidade do Café',
        related_name='regras_preco'
    )

    # === Novos campos (Fase 3) ===
    modo = models.CharField(
        'Modo',
        max_length=15,
        choices=MODO_CHOICES,
        null=True,
        blank=True,
        help_text='FAIXA, PROGRESSIVA ou BEBIDA.',
    )
    campo_classificacao = models.CharField(
        'Campo de classificação',
        max_length=15,
        choices=CAMPO_CLASSIFICACAO_CHOICES,
        blank=True,
        default='',
        help_text='Para modo FAIXA ou PROGRESSIVA: qual campo da classificação avaliar.',
    )

    
    # Para regras de faixa numérica (peneira, catação, fundo, broca, impureza)
    valor_minimo = models.DecimalField(
        'Valor Mínimo (%)',
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Valor mínimo da faixa (em %)'
    )
    valor_maximo = models.DecimalField(
        'Valor Máximo (%)',
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Valor máximo da faixa (em %)'
    )
    
    # Para regras de bebida (M2M)
    bebidas_aplicaveis = models.ManyToManyField(
        TipoCafe,
        blank=True,
        verbose_name="Bebidas Aplicáveis",
        help_text="Selecione as bebidas para as quais esta regra se aplica"
    )
    
    # Ajuste de preço
    ajuste_preco = models.DecimalField(
        'Ajuste de Preço (R$)',
        max_digits=12,
        decimal_places=2,
        help_text='Valor do ajuste (positivo = bonificação, negativo = desconto)'
    )
    
    # Campos para regras progressivas
    intervalo_progressivo = models.DecimalField(
        'Intervalo (%)',
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='A cada X% (ex: 5 para "a cada 5%")'
    )
    direcao_progressiva = models.CharField(
        'Direção',
        max_length=10,
        choices=DIRECAO_PROGRESSIVA_CHOICES,
        blank=True,
        help_text='Se "a mais" ou "a menos" que o valor de referência'
    )
    valor_referencia = models.DecimalField(
        'Valor de Referência (%)',
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Valor base para comparação (ex: 70% para peneira)'
    )
    
    descricao = models.CharField(
        'Descrição',
        max_length=200,
        help_text='Descrição da regra (ex: "Fundo de 7% a 9%" ou "A cada 5% a menos de peneira tirar R$ 10,00")'
    )
    observacoes = models.TextField('Observações', blank=True)
    ativo = models.BooleanField('Ativo', default=True)

    class Meta:
        verbose_name = 'Regra de Preço'
        verbose_name_plural = 'Regras de Preço'
        ordering = ['qualidade__codigo', 'modo', 'campo_classificacao', 'valor_minimo']

    def __str__(self):
        if self.modo == 'PROGRESSIVA':
            direcao = (self.direcao_progressiva or '').lower()
            return f"{self.qualidade.codigo} - A cada {self.intervalo_progressivo}% {direcao} de {self.valor_referencia}%: R$ {self.ajuste_preco}"
        elif self.modo == 'BEBIDA':
            bebidas_nomes = [bebida.codigo for bebida in self.bebidas_aplicaveis.all()]
            bebidas_str = ', '.join(bebidas_nomes) if bebidas_nomes else 'Não especificada'
            return f"{self.qualidade.codigo} - Bebida {bebidas_str}: R$ {self.ajuste_preco}"
        else:
            return f"{self.qualidade.codigo} - {self.descricao}: R$ {self.ajuste_preco}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.modo == 'PROGRESSIVA':
            if not self.campo_classificacao:
                raise ValidationError({'campo_classificacao': 'Campo de classificação é obrigatório para regras progressivas.'})
            if not self.intervalo_progressivo:
                raise ValidationError({'intervalo_progressivo': 'Intervalo é obrigatório para regras progressivas.'})
            if not self.direcao_progressiva:
                raise ValidationError({'direcao_progressiva': 'Direção é obrigatória para regras progressivas.'})
            if self.valor_referencia is None:
                raise ValidationError({'valor_referencia': 'Valor de referência é obrigatório para regras progressivas.'})
        elif self.modo == 'BEBIDA':
            # Validação de bebidas_aplicaveis M2M é feita no form (clean M2M exige pk).
            pass
        elif self.modo == 'FAIXA':
            if not self.campo_classificacao:
                raise ValidationError({'campo_classificacao': 'Campo de classificação é obrigatório para regras de faixa.'})
            if self.valor_minimo is None:
                raise ValidationError({'valor_minimo': 'Valor mínimo é obrigatório para regras de faixa.'})
            if self.valor_maximo is None:
                raise ValidationError({'valor_maximo': 'Valor máximo é obrigatório para regras de faixa.'})
            if self.valor_minimo >= self.valor_maximo:
                raise ValidationError({'valor_maximo': 'Valor máximo deve ser maior que o mínimo.'})

    def aplica_regra(self, valor_classificacao, bebida_classificacao=None):
        """
        Verifica se esta regra se aplica aos valores da classificação.

        Desde Fase 3, decide a partir do campo `modo`.
        """
        if not self.ativo:
            return False

        if self.modo == 'PROGRESSIVA':
            return valor_classificacao is not None
        elif self.modo == 'BEBIDA':
            if bebida_classificacao and isinstance(bebida_classificacao, list):
                codigos_regra = self.bebidas_aplicaveis.values_list('codigo', flat=True)
                return any(c in bebida_classificacao for c in codigos_regra)
            return False
        else:  # FAIXA
            if valor_classificacao is None:
                return False
            return self.valor_minimo <= valor_classificacao <= self.valor_maximo

    def calcular_ajuste_progressivo(self, valor_classificacao):
        """
        Calcula o ajuste para regras progressivas.
        Ex: "A cada 5% a menos de 70% tirar R$ 10,00"
        Se valor_classificacao = 60%, diferença = 10%, intervalos = 2, ajuste = 2 * (-10) = -20
        """
        if self.modo != 'PROGRESSIVA' or valor_classificacao is None:
            return Decimal('0')
            
        diferenca = valor_classificacao - self.valor_referencia
        
        # Se é "a menos", diferença negativa gera ajuste
        # Se é "a mais", diferença positiva gera ajuste
        if self.direcao_progressiva == 'MENOS' and diferenca >= 0:
            return Decimal('0')
        elif self.direcao_progressiva == 'MAIS' and diferenca <= 0:
            return Decimal('0')
            
        # Calcular quantos intervalos completos
        diferenca_abs = abs(diferenca)
        intervalos_completos = int(diferenca_abs // self.intervalo_progressivo)
        
        if intervalos_completos == 0:
            return Decimal('0')
            
        # Aplicar o ajuste (negativo para "a menos", positivo para "a mais")
        multiplicador = intervalos_completos
        if self.direcao_progressiva == 'MENOS':
            multiplicador = -multiplicador
            
        return self.ajuste_preco * multiplicador


# =============== Entrada/Recebimento do café ===============
class EntradaCafe(TimeStampedTenantAudited):
    """
    Documento de entrada do café do produtor (cabeçalho).
    """
    produtor = models.ForeignKey(PRODUTOR_MODEL, on_delete=models.PROTECT, related_name="entradas_cafe")
    armazem = models.ForeignKey("Armazem", on_delete=models.PROTECT, related_name="entradas_cafe")
    data_entrada = models.DateField(db_index=True)
    numero_documento = models.CharField(max_length=40, blank=True, default="")  # se quiser controlar um código
    observacoes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-data_entrada", "-criado_em"]
        indexes = [models.Index(fields=["empresa", "data_entrada"])]

    def __str__(self):
        prod = getattr(self.produtor, "nome", None) or str(self.produtor)
        return f"Entrada {self.data_entrada:%d/%m/%Y} - {prod}"
    
    @property
    def total_sacas(self):
        """Retorna o total de sacas de todos os itens desta entrada."""
        return self.itens.aggregate(
            total=models.Sum('quantidade_sacas')
        )['total'] or 0
    
    @property
    def total_peso(self):
        """Retorna o peso total de todos os itens desta entrada."""
        return self.itens.aggregate(
            total=models.Sum('peso_total_kg')
        )['total'] or 0
    
    @property
    def total_peso_kg(self):
        """Alias para total_peso (mantém compatibilidade)."""
        return self.total_peso
    
    @property
    def peso_medio_por_saca(self):
        """Retorna o peso médio por saca."""
        total_sacas = self.total_sacas
        if total_sacas > 0:
            return self.total_peso_kg / total_sacas
        return 0


class ItemEntradaCafe(TimeStampedTenantAudited):
    """
    Itens/lotes recebidos na entrada (detalhe). Mantém a separação cabeçalho/itens.
    """
    entrada = models.ForeignKey(EntradaCafe, on_delete=models.CASCADE, related_name="itens")
    codigo_lote = models.CharField(max_length=50, db_index=True)
    tipo_cafe = models.ForeignKey("TipoCafe", on_delete=models.SET_NULL, null=True, blank=True, related_name="itens")
    quantidade_sacas = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    peso_total_kg = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])
    peso_saca = models.DecimalField(max_digits=8, decimal_places=3, validators=[MinValueValidator(0)], null=True, blank=True, help_text="Peso individual da saca em kg")
    tipo_preparo = models.CharField(max_length=10, choices=[("COCO", "Coco"), ("BENEF", "Beneficiado")], default="BENEF")
    padrao = models.CharField(max_length=50, blank=True, default="")
    observacoes = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("empresa", "codigo_lote")
        ordering = ["-criado_em"]

    @property
    def peso_medio_saca(self):
        try:
            return self.peso_total_kg / self.quantidade_sacas
        except Exception:
            return None

    def __str__(self):
        return f"Lote {self.codigo_lote} (Entrada {self.entrada_id})"


# =============== Classificação do café (imagens da ficha) ===============
class ClassificacaoCafe(TimeStampedTenantAudited):
    """
    Classificação simplificada de café com campos essenciais.
    """
    
    item = models.OneToOneField(ItemEntradaCafe, on_delete=models.CASCADE, related_name="classificacao")
    qualidade = models.ForeignKey("QualidadeCafe", on_delete=models.SET_NULL, null=True, blank=True, 
                                  related_name="classificacoes", verbose_name="Qualidade")

    # Campos simplificados
    peneira_17 = models.DecimalField("Peneira 17", max_digits=6, decimal_places=2, 
                                    validators=[MinValueValidator(0), MaxValueValidator(100)], default=0)
    catacao = models.DecimalField("Catação", max_digits=6, decimal_places=2, 
                                 validators=[MinValueValidator(0), MaxValueValidator(100)], default=0)
    fundo = models.DecimalField("Fundo", max_digits=6, decimal_places=2, 
                               validators=[MinValueValidator(0), MaxValueValidator(100)], default=0)
    broca = models.DecimalField("Broca", max_digits=6, decimal_places=2, 
                               validators=[MinValueValidator(0), MaxValueValidator(100)], default=0)
    impureza = models.DecimalField("Impureza", max_digits=6, decimal_places=2, 
                                  validators=[MinValueValidator(0), MaxValueValidator(100)], default=0)
    bebidas_tipos = models.ManyToManyField(
        TipoCafe,
        blank=True,
        verbose_name="Tipos de Café/Bebida",
        help_text="Selecione os tipos de café/bebida para esta classificação"
    )
    
    # Campo calculado - será preenchido automaticamente
    catacao_total = models.DecimalField("Catação Total", max_digits=6, decimal_places=2, 
                                       validators=[MinValueValidator(0), MaxValueValidator(100)], 
                                       default=0, editable=False)
    
    # Campos para armazenar diferencial calculado
    diferencial_base = models.DecimalField(
        "Diferencial Base", max_digits=12, decimal_places=4, default=0, editable=False,
        help_text="Diferencial base da qualidade"
    )
    ajustes_regras = models.DecimalField(
        "Ajustes das Regras", max_digits=12, decimal_places=4, default=0, editable=False,
        help_text="Soma dos ajustes aplicados pelas regras de preço"
    )
    diferencial_total = models.DecimalField(
        "Diferencial Total", max_digits=12, decimal_places=4, default=0, editable=False,
        help_text="Diferencial base + ajustes das regras"
    )

    observacoes = models.TextField("Observações", blank=True, default="")

    def calcular_diferencial(self):
        """Calcula o diferencial aplicando regras de preço baseadas nas bebidas selecionadas.

        Delega para produto.services.regras.aplicar_regras_qualidade — ponto único
        de verdade. Preserva o bug pré-existente de M2M no primeiro save (self.pk
        None → bebidas_codigos vazio), documentado em tests.
        """
        from produto.services.regras import aplicar_regras_qualidade

        if not self.qualidade:
            self.diferencial_base = Decimal("0")
            self.ajustes_regras = Decimal("0")
            self.diferencial_total = Decimal("0")
            return

        bebidas_codigos = (
            [b.codigo for b in self.bebidas_tipos.all()] if self.pk else []
        )
        base, ajustes = aplicar_regras_qualidade(
            self.qualidade,
            peneira_17=self.peneira_17,
            catacao=self.catacao,
            fundo=self.fundo,
            broca=self.broca,
            impureza=self.impureza,
            catacao_total=self.catacao_total,
            bebidas_codigos=bebidas_codigos,
            respeitar_bebidas_aplicaveis=True,
        )
        self.diferencial_base = base
        self.ajustes_regras = ajustes
        self.diferencial_total = base + ajustes

    def save(self, *args, **kwargs):
        # Garantir empresa herdando de relacionamentos ou do middleware (fallback)
        if not self.empresa_id:
            # 1) Herdar do item (mesma empresa da entrada/lote)
            try:
                if self.item_id and hasattr(self.item, 'empresa_id') and self.item.empresa_id:
                    self.empresa_id = self.item.empresa_id
            except Exception:
                pass
            
            # 2) Herdar da qualidade
            if not self.empresa_id:
                try:
                    if self.qualidade_id and hasattr(self.qualidade, 'empresa_id') and self.qualidade.empresa_id:
                        self.empresa_id = self.qualidade.empresa_id
                except Exception:
                    pass
            
            # 3) Fallback: usar empresa corrente do middleware
            if not self.empresa_id:
                from empresas.middleware import get_current_empresa
                emp = get_current_empresa()
                if emp:
                    self.empresa_id = emp.id
        
        # Calcular catação total (catação + fundo)
        self.catacao_total = (self.catacao or 0) + (self.fundo or 0)
        
        # Calcular diferencial baseado nas regras
        self.calcular_diferencial()
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Classificação Lote {self.item.codigo_lote}"


# =============== Simulação de cálculo refatorada ===============
class SimulacaoPreco(TimeStampedTenantAudited):
    """
    Simulação de preço refatorada com integração a templates e regras de qualidade.
    Permite usar dados padrão do template ou inserir valores personalizados.
    """
    # Referências opcionais às cotações vigentes (apenas para rastreio)
    cotacao_bolsa = models.ForeignKey("CotacaoBolsa", null=True, blank=True, on_delete=models.SET_NULL, related_name="simulacoes")
    cotacao_dolar = models.ForeignKey("CotacaoDolar", null=True, blank=True, on_delete=models.SET_NULL, related_name="simulacoes")
    
    # Referência a café classificado ou qualidade
    classificacao_cafe = models.ForeignKey(
        "ClassificacaoCafe",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="simulacoes",
        verbose_name="Café Classificado",
        help_text="Selecione um café já classificado"
    )
    
    qualidade_cafe = models.ForeignKey(
        "QualidadeCafe",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="simulacoes",
        verbose_name="Qualidade do Café",
        help_text="Ou selecione uma qualidade para usar template padrão"
    )

    # Valores de mercado
    bolsa_valor = models.DecimalField("Valor da Bolsa", max_digits=12, decimal_places=4, validators=[MinValueValidator(0)])
    dolar_valor = models.DecimalField("Valor do Dólar", max_digits=12, decimal_places=6, validators=[MinValueValidator(0)])
    taxa_manual = models.DecimalField(
        "Taxa Manual", max_digits=12, decimal_places=6, validators=[MinValueValidator(0)],
        help_text='Taxa multiplicativa (ex.: 1.3228)'
    )

    # Atributos do Padrão Bellagio (lado direito da simulação)
    peneira_17 = models.DecimalField("Peneira 17 (%) - Padrão", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    catacao = models.DecimalField("Catação (%) - Padrão", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    fundo = models.DecimalField("Fundo (%) - Padrão", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    broca = models.DecimalField("Broca (%) - Padrão", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    impureza = models.DecimalField("Impureza (%) - Padrão", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    bebidas_tipos = models.ManyToManyField(
        TipoCafe,
        blank=True,
        verbose_name="Tipos de Café/Bebida - Padrão",
        help_text="Tipos de café/bebida do lado Padrão Bellagio"
    )
    catacao_total = models.DecimalField("Catação Total (%) - Padrão", max_digits=6, decimal_places=2, default=0, editable=False)

    # Atributos do Produtor (lado esquerdo da simulação — snapshot editado pelo operador)
    peneira_17_produtor = models.DecimalField("Peneira 17 (%) - Produtor", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    catacao_produtor = models.DecimalField("Catação (%) - Produtor", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    fundo_produtor = models.DecimalField("Fundo (%) - Produtor", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    broca_produtor = models.DecimalField("Broca (%) - Produtor", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    impureza_produtor = models.DecimalField("Impureza (%) - Produtor", max_digits=6, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    bebidas_tipos_produtor = models.ManyToManyField(
        TipoCafe,
        blank=True,
        related_name="simulacoes_produtor",
        verbose_name="Tipos de Café/Bebida - Produtor",
        help_text="Tipos de café/bebida do lado Produtor"
    )
    catacao_total_produtor = models.DecimalField("Catação Total (%) - Produtor", max_digits=6, decimal_places=2, default=0, editable=False)

    # Resultados calculados (lado Padrão Bellagio — internos, não expostos ao produtor)
    diferencial_aplicado = models.DecimalField("Diferencial Aplicado", max_digits=12, decimal_places=4, editable=False, default=Decimal("0"))
    resultado1 = models.DecimalField("Resultado 1", max_digits=14, decimal_places=6, editable=False, default=Decimal("0"))
    resultado2 = models.DecimalField("Resultado 2", max_digits=14, decimal_places=6, editable=False, default=Decimal("0"))
    proposta = models.DecimalField("Proposta Final Padrão (R$/saca)", max_digits=14, decimal_places=6, editable=False, default=Decimal("0"))

    # Proposta calculada a partir dos atributos do Produtor (lado esquerdo) — é a que será exibida ao produtor
    proposta_produtor = models.DecimalField("Proposta Produtor (R$/saca)", max_digits=14, decimal_places=6, editable=False, default=Decimal("0"))

    observacoes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-criado_em"]
        indexes = [models.Index(fields=["empresa", "criado_em"])]

    def clean(self):
        """Validação customizada"""
        super().clean()
        if not self.classificacao_cafe and not self.qualidade_cafe:
            raise ValidationError("Selecione uma classificação do produtor ou um padrão Bellagio.")

    def save(self, *args, **kwargs):
        # Se a classificação está preenchida, garante que qualidade_cafe aponta para a qualidade da classificação
        if self.classificacao_cafe and not self.qualidade_cafe_id:
            self.qualidade_cafe = self.classificacao_cafe.qualidade

        # Totais calculados a partir dos valores que vieram do form
        self.catacao_total = (self.catacao or 0) + (self.fundo or 0)
        self.catacao_total_produtor = (self.catacao_produtor or 0) + (self.fundo_produtor or 0)

        # Cálculo inicial das propostas (sem bebidas M2M, que só existem após save)
        self.calcular_proposta()
        self.calcular_proposta_produtor()

        super().save(*args, **kwargs)

        # Recalcular após save para considerar bebidas M2M (se houver)
        self.calcular_proposta()
        self.calcular_proposta_produtor()
        super().save(update_fields=[
            'diferencial_aplicado', 'resultado1', 'resultado2', 'proposta', 'proposta_produtor'
        ])

    def calcular_proposta(self):
        """Calcula a proposta (lado Padrão Bellagio) aplicando regras de preço.

        Delega aplicação das regras ao serviço produto.services.regras. A fórmula
        final depende do modo da QualidadeCafe:
          - Modo dinâmico: (bolsa − diferencial) × taxa × dólar + ajustes
          - Modo fixo (`usar_base_saca_fixa`): valor_base_saca (com pregão) + ajustes
        """
        from produto.services.regras import aplicar_regras_qualidade

        if not self.qualidade_cafe:
            return

        bebidas_codigos = (
            [b.codigo for b in self.bebidas_tipos.all()] if self.pk else []
        )
        base, ajustes = aplicar_regras_qualidade(
            self.qualidade_cafe,
            peneira_17=self.peneira_17,
            catacao=self.catacao,
            fundo=self.fundo,
            broca=self.broca,
            impureza=self.impureza,
            catacao_total=self.catacao_total,
            bebidas_codigos=bebidas_codigos,
            respeitar_bebidas_aplicaveis=True,
        )
        self._aplicar_modo_calculo(base, ajustes, lado="padrao")

    def calcular_proposta_produtor(self):
        """Calcula a proposta do lado Produtor (mesma fórmula, valores *_produtor)."""
        from produto.services.regras import aplicar_regras_qualidade

        if not self.qualidade_cafe:
            self.proposta_produtor = Decimal("0")
            return

        bebidas_codigos = (
            [b.codigo for b in self.bebidas_tipos_produtor.all()] if self.pk else []
        )
        base, ajustes = aplicar_regras_qualidade(
            self.qualidade_cafe,
            peneira_17=self.peneira_17_produtor,
            catacao=self.catacao_produtor,
            fundo=self.fundo_produtor,
            broca=self.broca_produtor,
            impureza=self.impureza_produtor,
            catacao_total=self.catacao_total_produtor,
            bebidas_codigos=bebidas_codigos,
            respeitar_bebidas_aplicaveis=True,
        )
        self._aplicar_modo_calculo(base, ajustes, lado="produtor")

    def _aplicar_modo_calculo(self, base: Decimal, ajustes: Decimal, *, lado: str):
        """Persiste resultado/proposta respeitando modo fixo vs dinâmico da qualidade.

        `lado` define se grava nos campos do Padrão Bellagio (`padrao`) — que também
        gravam diferencial_aplicado/resultado1/resultado2 — ou apenas em
        `proposta_produtor`.
        """
        from datetime import time as _time
        from produto.services.pricing import aplicar_logica_horario_pregao

        q = self.qualidade_cafe

        if q.usar_base_saca_fixa and q.valor_base_saca is not None:
            bruto = aplicar_logica_horario_pregao(
                q.valor_base_saca,
                q.valor_percentual or Decimal("0"),
                q.hora_abertura_pregao or _time(9, 0),
                q.hora_fechamento_pregao or _time(17, 0),
            )
            proposta = bruto + ajustes
            if lado == "padrao":
                self.diferencial_aplicado = Decimal("0")
                self.resultado1 = Decimal("0")
                self.resultado2 = Decimal("0")
                self.proposta = proposta
            else:
                self.proposta_produtor = proposta
            return

        diferencial_total = base + ajustes
        r1 = self.bolsa_valor - diferencial_total
        r2 = r1 * self.taxa_manual
        proposta = r2 * self.dolar_valor
        if lado == "padrao":
            self.diferencial_aplicado = diferencial_total
            self.resultado1 = r1
            self.resultado2 = r2
            self.proposta = proposta
        else:
            self.proposta_produtor = proposta

    def __str__(self):
        if self.classificacao_cafe:
            return f"Simulação - {self.classificacao_cafe.item.codigo_lote}"
        elif self.qualidade_cafe:
            return f"Simulação - {self.qualidade_cafe.codigo}"
        return f"Simulação #{self.id}"


# =============== Armazém (nova versão multitenant) ===============
class Armazem(TimeStampedTenantAudited):
    """Armazém com endereço completo e suporte multitenant."""
    nome = models.CharField("Nome do Armazém", max_length=120)
    cnpj = models.CharField("CNPJ", max_length=18, blank=True, default="")
    
    # Endereço completo
    cep = models.CharField("CEP", max_length=10, blank=True, default="")
    logradouro = models.CharField("Logradouro", max_length=200, blank=True, default="")
    numero = models.CharField("Número", max_length=20, blank=True, default="")
    complemento = models.CharField("Complemento", max_length=100, blank=True, default="")
    bairro = models.CharField("Bairro", max_length=100, blank=True, default="")
    cidade = models.CharField("Cidade", max_length=100, blank=True, default="")
    estado = models.CharField("Estado (UF)", max_length=2, blank=True, default="")
    pais = models.CharField("País", max_length=50, default="Brasil")
    
    # Coordenadas geográficas (opcional)
    latitude = models.FloatField("Latitude", null=True, blank=True)
    longitude = models.FloatField("Longitude", null=True, blank=True)
    
    # Capacidade e características
    capacidade_sacas = models.DecimalField(
        "Capacidade (sacas)", max_digits=12, decimal_places=2, 
        null=True, blank=True, validators=[MinValueValidator(0)]
    )
    
    ativo = models.BooleanField("Ativo", default=True)
    observacoes = models.TextField("Observações", blank=True, default="")

    class Meta:
        unique_together = ("empresa", "nome")
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    @property
    def endereco_completo(self):
        """Retorna o endereço formatado."""
        partes = []
        if self.logradouro:
            endereco_base = self.logradouro
            if self.numero:
                endereco_base += f", {self.numero}"
            if self.complemento:
                endereco_base += f", {self.complemento}"
            partes.append(endereco_base)
        
        if self.bairro:
            partes.append(self.bairro)
            
        if self.cidade or self.estado:
            cidade_estado = []
            if self.cidade:
                cidade_estado.append(self.cidade)
            if self.estado:
                cidade_estado.append(self.estado)
            partes.append("/".join(cidade_estado))
            
        if self.cep:
            partes.append(f"CEP: {self.cep}")
            
        return " - ".join(partes) if partes else "Endereço não informado"


# =============== Models legados para compatibilidade (deprecated) ===============
class ArmazemLegado(models.Model):
    """DEPRECATED: Mantido apenas para compatibilidade. Use Armazem."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField(max_length=120)
    cnpj = models.CharField(max_length=18, blank=True)
    cidade = models.CharField(max_length=80, blank=True)
    uf = models.CharField(max_length=2, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        db_table = 'produto_armazem_legado'

    def __str__(self):
        return self.nome


# =============== Sistema de Crawlers ===============
class CrawlerConfig(TimeStampedTenantAudited):
    """Configuração dos crawlers para cotações."""
    TIPO_CHOICES = [
        ('DOLAR', 'Cotação Dólar'),
        ('BOLSA', 'Cotação Bolsa'),
        ('NOTICIAS', 'Notícias de Café'),
    ]
    
    STATUS_CHOICES = [
        ('ATIVO', 'Ativo'),
        ('INATIVO', 'Inativo'),
        ('MANUTENCAO', 'Manutenção'),
    ]
    
    PERIODICIDADE_CHOICES = [
        ('MANUAL', 'Manual'),
        ('5SEG', 'A cada 5 segundos'),
        ('10SEG', 'A cada 10 segundos'),
        ('15SEG', 'A cada 15 segundos'),
        ('30SEG', 'A cada 30 segundos'),
        ('60SEG', 'A cada 60 segundos'),
        ('5MIN', 'A cada 5 minutos'),
        ('15MIN', 'A cada 15 minutos'),
        ('30MIN', 'A cada 30 minutos'),
        ('1HORA', 'A cada 1 hora'),
        ('2HORAS', 'A cada 2 horas'),
        ('4HORAS', 'A cada 4 horas'),
        ('DIARIO', 'Diário'),
    ]
    
    METODO_CHOICES = [
        ('HTML_SCRAPING', 'Scraping HTML'),
        ('JSON_API', 'API JSON'),
    ]
    
    nome = models.CharField("Nome do Crawler", max_length=100)
    tipo = models.CharField("Tipo", max_length=10, choices=TIPO_CHOICES)
    metodo = models.CharField("Método de Extração", max_length=20, choices=METODO_CHOICES, default='HTML_SCRAPING')
    url_origem = models.URLField("URL de Origem", max_length=500)
    css_selector = models.CharField("CSS Selector", max_length=200, blank=True, help_text="Seletor CSS para extrair o valor (apenas para HTML)")
    xpath_selector = models.CharField("XPath Selector", max_length=200, blank=True, help_text="Alternativa ao CSS Selector (apenas para HTML)")
    
    # Configurações para JSON API
    json_path = models.CharField("JSON Path", max_length=200, blank=True, help_text="Caminho para o valor no JSON (ex: value[0].cotacaoVenda)")
    api_parametros = models.JSONField("Parâmetros da API", blank=True, null=True, help_text="Parâmetros dinâmicos para a URL da API")
    
    periodicidade = models.CharField("Periodicidade", max_length=15, choices=PERIODICIDADE_CHOICES, default='MANUAL')
    horario_execucao = models.TimeField("Horário de Execução", null=True, blank=True, help_text="Para execuções diárias")
    
    status = models.CharField("Status", max_length=15, choices=STATUS_CHOICES, default='ATIVO')
    ativo = models.BooleanField("Crawler Ativo", default=True)
    
    # Configurações avançadas
    timeout_segundos = models.IntegerField("Timeout (segundos)", default=30)
    user_agent = models.CharField("User Agent", max_length=300, blank=True, default="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    headers_customizados = models.JSONField("Headers Customizados", blank=True, null=True)
    
    # Validações
    regex_validacao = models.CharField("Regex de Validação", max_length=200, blank=True, help_text="Regex para validar o valor extraído")
    valor_minimo = models.DecimalField("Valor Mínimo", max_digits=12, decimal_places=4, null=True, blank=True)
    valor_maximo = models.DecimalField("Valor Máximo", max_digits=12, decimal_places=4, null=True, blank=True)
    
    observacoes = models.TextField("Observações", blank=True, default="")
    
    class Meta:
        unique_together = ("empresa", "nome")
        ordering = ["tipo", "nome"]
    
    def __str__(self):
        return f"{self.get_tipo_display()} - {self.nome}"


class CrawlerExecucao(TimeStampedTenantAudited):
    """Registro das execuções dos crawlers."""
    STATUS_CHOICES = [
        ('INICIADA', 'Iniciada'),
        ('EXECUTANDO', 'Executando'),
        ('SUCESSO', 'Sucesso'),
        ('ERRO', 'Erro'),
        ('TIMEOUT', 'Timeout'),
        ('CANCELADA', 'Cancelada'),
    ]
    
    crawler = models.ForeignKey(CrawlerConfig, on_delete=models.CASCADE, related_name="execucoes")
    
    data_inicio = models.DateTimeField("Data/Hora Início", auto_now_add=True)
    data_fim = models.DateTimeField("Data/Hora Fim", null=True, blank=True)
    
    status = models.CharField("Status", max_length=15, choices=STATUS_CHOICES, default='INICIADA')
    
    # Dados da execução
    valor_extraido = models.CharField("Valor Extraído", max_length=100, blank=True)
    valor_processado = models.DecimalField("Valor Processado", max_digits=12, decimal_places=4, null=True, blank=True)
    
    # Informações técnicas
    tempo_execucao_ms = models.IntegerField("Tempo Execução (ms)", null=True, blank=True)
    codigo_http = models.IntegerField("Código HTTP", null=True, blank=True)
    tamanho_resposta = models.IntegerField("Tamanho Resposta (bytes)", null=True, blank=True)
    
    # Logs e erros
    log_execucao = models.TextField("Log da Execução", blank=True, default="")
    erro_detalhado = models.TextField("Erro Detalhado", blank=True, default="")
    
    # Resultado
    cotacao_criada = models.BooleanField("Cotação Criada", default=False)
    cotacao_dolar = models.ForeignKey(CotacaoDolar, on_delete=models.SET_NULL, null=True, blank=True)
    cotacao_bolsa = models.ForeignKey(CotacaoBolsa, on_delete=models.SET_NULL, null=True, blank=True)
    
    class Meta:
        ordering = ["-data_inicio"]
        indexes = [
            models.Index(fields=["crawler", "data_inicio"]),
            models.Index(fields=["status", "data_inicio"]),
        ]
    
    def __str__(self):
        return f"{self.crawler.nome} - {self.data_inicio:%d/%m/%Y %H:%M} ({self.get_status_display()})"
    
    @property
    def duracao_formatada(self):
        """Retorna a duração da execução formatada."""
        if self.tempo_execucao_ms:
            if self.tempo_execucao_ms < 1000:
                return f"{self.tempo_execucao_ms}ms"
            else:
                return f"{self.tempo_execucao_ms / 1000:.1f}s"
        return "-"


class CrawlerAgendamento(TimeStampedTenantAudited):
    """Agendamentos dos crawlers."""
    STATUS_CHOICES = [
        ('ATIVO', 'Ativo'),
        ('PAUSADO', 'Pausado'),
        ('CANCELADO', 'Cancelado'),
    ]
    
    crawler = models.ForeignKey(CrawlerConfig, on_delete=models.CASCADE, related_name="agendamentos")
    
    nome = models.CharField("Nome do Agendamento", max_length=100)
    descricao = models.TextField("Descrição", blank=True, default="")
    
    # Configuração do agendamento
    data_inicio = models.DateTimeField("Data/Hora Início")
    data_fim = models.DateTimeField("Data/Hora Fim", null=True, blank=True)
    
    periodicidade = models.CharField("Periodicidade", max_length=15, choices=CrawlerConfig.PERIODICIDADE_CHOICES)
    horarios = models.JSONField("Horários", blank=True, null=True, help_text="Lista de horários para execução")
    
    # Janela de execução diária (apenas para periodicidades < 1 dia)
    horario_inicio = models.TimeField(
        "Horário Início", 
        null=True, 
        blank=True, 
        help_text="Horário para iniciar execuções diárias (ex: 09:00)"
    )
    horario_fim = models.TimeField(
        "Horário Fim", 
        null=True, 
        blank=True, 
        help_text="Horário para parar execuções diárias (ex: 18:30)"
    )
    
    # Controle
    status = models.CharField("Status", max_length=15, choices=STATUS_CHOICES, default='ATIVO')
    proxima_execucao = models.DateTimeField("Próxima Execução", null=True, blank=True)
    
    # Estatísticas
    total_execucoes = models.IntegerField("Total Execuções", default=0)
    total_sucessos = models.IntegerField("Total Sucessos", default=0)
    total_erros = models.IntegerField("Total Erros", default=0)
    ultima_execucao = models.DateTimeField("Última Execução", null=True, blank=True)
    
    # Circuit Breaker - Controle de falhas consecutivas
    circuit_breaker_estado = models.CharField(
        "Estado Circuit Breaker",
        max_length=15,
        choices=[
            ('CLOSED', 'Fechado (Normal)'),
            ('OPEN', 'Aberto (Pausado)'),
            ('HALF_OPEN', 'Semi-Aberto (Teste)'),
        ],
        default='CLOSED',
        help_text="Estado do circuit breaker para controle de falhas"
    )
    circuit_breaker_falhas_consecutivas = models.IntegerField(
        "Falhas Consecutivas",
        default=0,
        help_text="Contador de falhas consecutivas"
    )
    circuit_breaker_aberto_em = models.DateTimeField(
        "Circuit Breaker Aberto Em",
        null=True,
        blank=True,
        help_text="Data/hora em que o circuit breaker foi aberto"
    )
    circuit_breaker_ultimo_erro = models.DateTimeField(
        "Último Erro",
        null=True,
        blank=True,
        help_text="Data/hora do último erro registrado"
    )
    
    class Meta:
        ordering = ["nome"]
        indexes = [
            models.Index(fields=["status", "proxima_execucao"]),
        ]
    
    def __str__(self):
        return f"{self.nome} ({self.crawler.nome})"
    
    def calcular_proxima_execucao(self, base_datetime=None):
        """Calcula a próxima execução baseada na periodicidade."""
        from django.utils import timezone
        from datetime import timedelta, time, datetime, date
        
        if not base_datetime:
            base_datetime = timezone.now()
            
        # Se há data de início definida e ainda não passou, usar ela
        if self.data_inicio and base_datetime < self.data_inicio:
            base_datetime = self.data_inicio
            
        # Para periodicidades menores que 1 dia, verificar janela de execução
        periodicidades_intraday = ['5SEG', '10SEG', '15SEG', '30SEG', '60SEG', '5MIN', '15MIN', '30MIN', '1HORA', '2HORAS', '4HORAS']
        
        if self.periodicidade in periodicidades_intraday and self.horario_inicio and self.horario_fim:
            # Calcular próxima execução considerando a janela de horário
            proxima = self._calcular_proxima_com_janela(base_datetime)
            if proxima:
                return proxima
            
        if self.periodicidade == '5SEG':
            return base_datetime + timedelta(seconds=5)
        elif self.periodicidade == '10SEG':
            return base_datetime + timedelta(seconds=10)
        elif self.periodicidade == '15SEG':
            return base_datetime + timedelta(seconds=15)
        elif self.periodicidade == '30SEG':
            return base_datetime + timedelta(seconds=30)
        elif self.periodicidade == '60SEG':
            return base_datetime + timedelta(seconds=60)
        elif self.periodicidade == '5MIN':
            return base_datetime + timedelta(minutes=5)
        elif self.periodicidade == '15MIN':
            return base_datetime + timedelta(minutes=15)
        elif self.periodicidade == '30MIN':
            return base_datetime + timedelta(minutes=30)
        elif self.periodicidade == '1HORA':
            return base_datetime + timedelta(hours=1)
        elif self.periodicidade == '2HORAS':
            return base_datetime + timedelta(hours=2)
        elif self.periodicidade == '4HORAS':
            return base_datetime + timedelta(hours=4)
        elif self.periodicidade == 'DIARIO':
            return base_datetime + timedelta(days=1)
        else:
            return None  # MANUAL não tem próxima execução automática
    
    def _calcular_proxima_com_janela(self, base_datetime):
        """Calcula próxima execução respeitando janela de horário diária."""
        from django.utils import timezone
        from datetime import timedelta, datetime, time, date
        
        # Obter intervalo da periodicidade
        intervalos = {
            '5SEG': timedelta(seconds=5),
            '10SEG': timedelta(seconds=10),
            '15SEG': timedelta(seconds=15),
            '30SEG': timedelta(seconds=30),
            '60SEG': timedelta(seconds=60),
            '5MIN': timedelta(minutes=5),
            '15MIN': timedelta(minutes=15),
            '30MIN': timedelta(minutes=30),
            '1HORA': timedelta(hours=1),
            '2HORAS': timedelta(hours=2),
            '4HORAS': timedelta(hours=4),
        }
        
        intervalo = intervalos.get(self.periodicidade)
        if not intervalo:
            return None
            
        # Converter para datetime local para facilitar cálculos
        data_local = base_datetime.date()
        hora_atual = base_datetime.time()
        
        # Se estamos dentro da janela hoje
        if self.horario_inicio <= hora_atual <= self.horario_fim:
            # Próxima execução é base + intervalo
            proxima = base_datetime + intervalo
            # Verificar se ainda está dentro da janela
            if proxima.time() <= self.horario_fim:
                return proxima
        
        # Se não está na janela ou saiu dela, ir para próximo dia no horário de início
        proxima_data = data_local + timedelta(days=1)
        proxima = datetime.combine(proxima_data, self.horario_inicio)
        
        # Converter de volta para timezone aware
        if timezone.is_aware(base_datetime):
            proxima = timezone.make_aware(proxima, timezone=base_datetime.tzinfo)
            
        return proxima
    
    def atualizar_proxima_execucao(self):
        """Atualiza a próxima execução e salva."""
        self.proxima_execucao = self.calcular_proxima_execucao()
        self.save(update_fields=['proxima_execucao'])
        
    def pode_executar_agora(self):
        """Verifica se o agendamento pode ser executado agora."""
        from django.utils import timezone
        
        if self.status != 'ATIVO':
            return False
            
        if not self.proxima_execucao:
            return False
            
        now = timezone.now()
        
        # Verificar se passou da próxima execução
        if now < self.proxima_execucao:
            return False
            
        # Verificar se ainda está no período válido
        if self.data_fim and now > self.data_fim:
            return False
            
        # Verificar janela de execução diária para periodicidades intraday
        periodicidades_intraday = ['5SEG', '10SEG', '15SEG', '30SEG', '60SEG', '5MIN', '15MIN', '30MIN', '1HORA', '2HORAS', '4HORAS']
        
        if (self.periodicidade in periodicidades_intraday and 
            self.horario_inicio and self.horario_fim):
            
            hora_atual = now.time()
            
            # Verificar se estamos dentro da janela de execução
            if not (self.horario_inicio <= hora_atual <= self.horario_fim):
                return False
            
        return True
    
    def registrar_execucao(self, sucesso=True):
        """Registra uma execução e atualiza estatísticas."""
        from django.utils import timezone
        
        self.total_execucoes += 1
        if sucesso:
            self.total_sucessos += 1
        else:
            self.total_erros += 1
            
        self.ultima_execucao = timezone.now()
        self.atualizar_proxima_execucao()
        
    def save(self, *args, **kwargs):
        """Override save para calcular próxima execução se não estiver definida."""
        if not self.proxima_execucao and self.status == 'ATIVO':
            self.proxima_execucao = self.calcular_proxima_execucao()
        super().save(*args, **kwargs)


# Aliases para compatibilidade
RecebimentoCafe = EntradaCafe
Lote = ItemEntradaCafe
ClassificacaoFisica = ClassificacaoCafe
PerfilBebida = ClassificacaoCafe  # campos de bebida estão na ClassificacaoCafe
MercadoDiario = CotacaoDolar  # simplificado para CotacaoDolar
TabelaDiferencial = TipoCafe  # simplificado para TipoCafe
PropostaCompra = SimulacaoPreco
ResumoCartao = ClassificacaoCafe  # integrado na ClassificacaoCafe