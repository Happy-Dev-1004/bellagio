from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from empresas.models import EmpresaBaseModel
from .validators import validate_cpf
from empresas.validators import validate_cnpj


class Cliente(EmpresaBaseModel):
    """
    Model para clientes que podem ser pessoa física ou jurídica
    """
    TIPO_PESSOA_CHOICES = [
        ('F', 'Pessoa Física'),
        ('J', 'Pessoa Jurídica'),
    ]
    
    # Dados básicos
    tipo_pessoa = models.CharField(
        'Tipo de Pessoa',
        max_length=1,
        choices=TIPO_PESSOA_CHOICES,
        default='F'
    )
    
    # Pessoa Física
    nome_completo = models.CharField(
        'Nome Completo',
        max_length=200,
        blank=True,
        help_text='Para pessoa física'
    )
    cpf = models.CharField(
        'CPF',
        max_length=14,
        blank=True,
        validators=[validate_cpf],
        help_text='Formato: XXX.XXX.XXX-XX'
    )
    rg = models.CharField(
        'RG',
        max_length=20,
        blank=True
    )
    data_nascimento = models.DateField(
        'Data de Nascimento',
        null=True,
        blank=True
    )
    
    # Pessoa Jurídica
    razao_social = models.CharField(
        'Razão Social',
        max_length=200,
        blank=True,
        help_text='Para pessoa jurídica'
    )
    nome_fantasia = models.CharField(
        'Nome Fantasia',
        max_length=200,
        blank=True
    )
    cnpj = models.CharField(
        'CNPJ',
        max_length=18,
        blank=True,
        validators=[validate_cnpj],
        help_text='Formato: XX.XXX.XXX/XXXX-XX'
    )
    inscricao_estadual = models.CharField(
        'Inscrição Estadual',
        max_length=20,
        blank=True
    )
    
    # Dados gerais
    email = models.EmailField('E-mail', blank=True)
    observacoes = models.TextField('Observações', blank=True)
    ativo = models.BooleanField('Ativo', default=True)
    
    # Relacionamento com usuário (opcional)
    usuario = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Usuário do Sistema',
        help_text='Usuário de acesso ao sistema (opcional)'
    )
    
    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['nome_completo', 'razao_social']
        
    def __str__(self):
        if self.tipo_pessoa == 'F':
            return self.nome_completo or 'Cliente sem nome'
        else:
            return self.nome_fantasia or self.razao_social or 'Empresa sem nome'
    
    @property
    def nome_display(self):
        """Nome para exibição"""
        return str(self)
    
    @property
    def documento_principal(self):
        """Documento principal (CPF ou CNPJ)"""
        if self.tipo_pessoa == 'F':
            return self.cpf
        else:
            return self.cnpj
    
    def clean(self):
        from django.core.exceptions import ValidationError
        
        if self.tipo_pessoa == 'F':
            if not self.nome_completo:
                raise ValidationError({'nome_completo': 'Nome completo é obrigatório para pessoa física.'})
            if not self.cpf:
                raise ValidationError({'cpf': 'CPF é obrigatório para pessoa física.'})
        elif self.tipo_pessoa == 'J':
            if not self.razao_social:
                raise ValidationError({'razao_social': 'Razão social é obrigatória para pessoa jurídica.'})
            if not self.cnpj:
                raise ValidationError({'cnpj': 'CNPJ é obrigatório para pessoa jurídica.'})


class TipoEndereco(models.Model):
    """
    Tipos de endereço disponíveis
    """
    nome = models.CharField('Nome', max_length=50, unique=True)
    ativo = models.BooleanField('Ativo', default=True)
    
    class Meta:
        verbose_name = 'Tipo de Endereço'
        verbose_name_plural = 'Tipos de Endereço'
        ordering = ['nome']
    
    def __str__(self):
        return self.nome


class Endereco(models.Model):
    """
    Endereços do cliente
    """
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.CASCADE,
        related_name='enderecos',
        verbose_name='Cliente'
    )
    tipo = models.ForeignKey(
        TipoEndereco,
        on_delete=models.PROTECT,
        verbose_name='Tipo'
    )
    
    cep = models.CharField(
        'CEP',
        max_length=10,
        validators=[
            RegexValidator(
                regex=r'^\d{5}-?\d{3}$',
                message='CEP deve estar no formato: 00000-000'
            )
        ]
    )
    logradouro = models.CharField('Logradouro', max_length=200)
    numero = models.CharField('Número', max_length=20)
    complemento = models.CharField('Complemento', max_length=100, blank=True)
    bairro = models.CharField('Bairro', max_length=100)
    cidade = models.CharField('Cidade', max_length=100)
    estado = models.CharField(
        'Estado',
        max_length=2,
        validators=[
            RegexValidator(
                regex=r'^[A-Z]{2}$',
                message='Estado deve ter 2 letras maiúsculas (ex: SP)'
            )
        ]
    )
    pais = models.CharField('País', max_length=50, default='Brasil')
    principal = models.BooleanField('Endereço Principal', default=False)
    
    class Meta:
        verbose_name = 'Endereço'
        verbose_name_plural = 'Endereços'
        ordering = ['-principal', 'tipo__nome']
    
    def __str__(self):
        return f"{self.tipo.nome} - {self.logradouro}, {self.numero} - {self.cidade}/{self.estado}"
    
    def save(self, *args, **kwargs):
        # Se este endereço for marcado como principal, 
        # remove o flag principal dos outros endereços do cliente
        if self.principal:
            Endereco.objects.filter(
                cliente=self.cliente,
                principal=True
            ).exclude(pk=self.pk).update(principal=False)
        
        super().save(*args, **kwargs)


class TipoContato(models.Model):
    """
    Tipos de contato disponíveis
    """
    nome = models.CharField('Nome', max_length=50, unique=True)
    ativo = models.BooleanField('Ativo', default=True)
    
    class Meta:
        verbose_name = 'Tipo de Contato'
        verbose_name_plural = 'Tipos de Contato'
        ordering = ['nome']
    
    def __str__(self):
        return self.nome


class Contato(models.Model):
    """
    Contatos do cliente
    """
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.CASCADE,
        related_name='contatos',
        verbose_name='Cliente'
    )
    tipo = models.ForeignKey(
        TipoContato,
        on_delete=models.PROTECT,
        verbose_name='Tipo'
    )
    
    valor = models.CharField('Contato', max_length=200)
    observacoes = models.CharField('Observações', max_length=200, blank=True)
    principal = models.BooleanField('Contato Principal', default=False)
    
    class Meta:
        verbose_name = 'Contato'
        verbose_name_plural = 'Contatos'
        ordering = ['-principal', 'tipo__nome']
    
    def __str__(self):
        return f"{self.tipo.nome}: {self.valor}"
    
    def save(self, *args, **kwargs):
        # Se este contato for marcado como principal, 
        # remove o flag principal dos outros contatos do cliente
        if self.principal:
            Contato.objects.filter(
                cliente=self.cliente,
                principal=True
            ).exclude(pk=self.pk).update(principal=False)
        
        super().save(*args, **kwargs)