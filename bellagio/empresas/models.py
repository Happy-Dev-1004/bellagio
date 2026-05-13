import uuid
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from corretora.storage_backends import MediaStorage
from .validators import validate_cnpj, format_cnpj
from .tenant import EmpresaManager




def logo_upload_path(instance, filename):
    return f'empresas/fotos/{instance.id}/{filename}'

class AuditMixin(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    null=True, blank=True,
    on_delete=models.SET_NULL,
    related_name='%(class)s_created',
    verbose_name=_('Criado por'),
    )
    updated_by = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    null=True, blank=True,
    on_delete=models.SET_NULL,
    related_name='%(class)s_updated',
    verbose_name=_('Atualizado por'),
    )


    class Meta:
        abstract = True

class Empresa(models.Model):

    PALETA_CHOICES = [
        ("verde", "Verde Padrão"),
        ("azul", "Azul Profissional"),
        ("laranja", "Laranja Neutra"),
        ("cinza", "Cinza Neutro"),
    ]
    

    paleta_visual = models.CharField(
        "Paleta Visual",
        max_length=20,
        choices=PALETA_CHOICES,
        default="verde",
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Personalização
    logo = models.ImageField(
    storage=MediaStorage(),
    upload_to=logo_upload_path,
    blank=True,
    null=True
    )

    # Identificação
    razao_social = models.CharField("Razão Social", max_length=255)
    nome_fantasia = models.CharField("Nome Fantasia", max_length=255)
    cnpj = models.CharField("CNPJ", max_length=18, unique=True, validators=[validate_cnpj])
    inscricao_estadual = models.CharField("Inscrição Estadual", max_length=20, blank=True, null=True)
    inscricao_municipal = models.CharField("Inscrição Municipal", max_length=20, blank=True, null=True)


    # Contato
    telefone = models.CharField("Telefone", max_length=20, blank=True)
    telefone_secundario = models.CharField("Telefone Secundário", max_length=20, blank=True)
    whatsapp = models.CharField(
        "WhatsApp",
        max_length=20,
        blank=True,
        help_text="Número com código do país, sem formatação. Ex: 5535999999999",
    )
    email = models.EmailField("E-mail", max_length=100, blank=True)
    site = models.URLField("Site", max_length=100, blank=True, null=True)


    # Endereço
    cep = models.CharField("CEP", max_length=9, blank=True)
    endereco = models.CharField("Endereço", max_length=255, blank=True)
    numero = models.CharField("Número", max_length=10, blank=True)
    complemento = models.CharField("Complemento", max_length=100, blank=True)
    bairro = models.CharField("Bairro", max_length=100, blank=True)
    cidade = models.CharField("Cidade", max_length=100, blank=True)
    estado = models.CharField("Estado", max_length=2, blank=True)
    pais = models.CharField("País", max_length=100, default='Brasil')


    # Faturamento e registros
    data_abertura = models.DateField("Data de Abertura", blank=True, null=True)
    natureza_juridica = models.CharField("Natureza Jurídica", max_length=100, blank=True)
    regime_tributario = models.CharField("Regime Tributário", max_length=100, blank=True)
    capital_social = models.DecimalField("Capital Social", max_digits=15, decimal_places=2, blank=True, null=True)


    # Auditoria
    ativa = models.BooleanField(default=True)
    data_cadastro = models.DateTimeField(auto_now_add=True)
    ultima_atualizacao = models.DateTimeField(auto_now=True)


    # Coordenadas do Pátio
    patio_latitude = models.FloatField(null=True, blank=True, verbose_name="Latitude do Pátio")
    patio_longitude = models.FloatField(null=True, blank=True, verbose_name="Longitude do Pátio")

    # Circuit Break (controle de aceitação de propostas)
    aceita_propostas = models.BooleanField("Aceitando propostas", default=True)
    circuit_break_motivo = models.CharField("Motivo do bloqueio", max_length=255, blank=True)
    circuit_break_atualizado_em = models.DateTimeField(null=True, blank=True)
    circuit_break_atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="circuit_breaks_alterados",
    )


    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"


    def __str__(self):
        return f"{self.nome_fantasia or self.razao_social or 'Empresa sem nome'}"


    def clean(self):
    # normaliza máscara do CNPJ na validação (opcional)
        self.cnpj = format_cnpj(self.cnpj)

class EmpresaBaseModel(AuditMixin):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, db_index=True)


    # Manager com filtro por empresa
    objects = EmpresaManager()


    class Meta:
     abstract = True




class EmpresaUsuario(EmpresaBaseModel):
    PAPEL_CHOICES = [
    ('MESTRE', 'Mestre (admin da empresa)'),
    ('PADRAO', 'Usuário padrão'),
    ('ESCRITORIO', 'Escritório'),
    ('MOTORISTA', 'Motorista'),
    ]


    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='empresas_vinculos')
    papel = models.CharField(max_length=20, choices=PAPEL_CHOICES, default='PADRAO')
    ativo = models.BooleanField(default=True)


    class Meta:
        unique_together = ("empresa", "usuario")
        verbose_name = "Usuário da Empresa"
        verbose_name_plural = "Usuários da Empresa"


    def __str__(self):
        return f"{self.usuario} @ {self.empresa} ({self.papel})"


class EmpresaCircuitBreakLog(models.Model):
    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, related_name="circuit_break_logs"
    )
    aceita_propostas = models.BooleanField()
    motivo = models.CharField(max_length=255, blank=True)
    alterado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    alterado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-alterado_em"]
        verbose_name = "Log de Circuit Break"
        verbose_name_plural = "Logs de Circuit Break"

    def __str__(self):
        acao = "Ativou" if self.aceita_propostas else "Desativou"
        return f"{acao} compras — {self.empresa} ({self.alterado_em:%d/%m/%Y %H:%M})"