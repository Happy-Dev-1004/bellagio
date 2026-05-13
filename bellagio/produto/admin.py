from django.contrib import admin
from .models import (
    CotacaoDolar, CotacaoBolsa, TipoCafe, QualidadeCafe, EntradaCafe, ItemEntradaCafe,
    ClassificacaoCafe, SimulacaoPreco, Armazem, ArmazemLegado, RegraPrecoQualidade,
    BoletimBellagio
)


@admin.register(BoletimBellagio)
class BoletimBellagioAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'data_publicacao', 'ativo', 'empresa', 'criado_por', 'criado_em')
    list_filter = ('ativo', 'empresa', 'data_publicacao')
    search_fields = ('titulo', 'conteudo')
    date_hierarchy = 'data_publicacao'
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')

    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(CotacaoDolar)
class CotacaoDolarAdmin(admin.ModelAdmin):
    list_display = ('data_hora', 'valor', 'empresa', 'criado_por', 'criado_em')
    list_filter = ('empresa', 'data_hora')
    search_fields = ('valor', 'observacoes')
    date_hierarchy = 'data_hora'
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(CotacaoBolsa)
class CotacaoBolsaAdmin(admin.ModelAdmin):
    list_display = ('data_hora', 'valor', 'empresa', 'criado_por', 'criado_em')
    list_filter = ('empresa', 'data_hora')
    search_fields = ('valor', 'observacoes')
    date_hierarchy = 'data_hora'
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(TipoCafe)
class TipoCafeAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nome', 'empresa', 'criado_em')
    list_filter = ('empresa', 'codigo')
    search_fields = ('codigo', 'nome', 'descricao')
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(QualidadeCafe)
class QualidadeCafeAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'ativo', 'empresa', 'criado_em')
    list_filter = ('empresa', 'codigo', 'ativo')
    search_fields = ('codigo', 'descricao')
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


# DiferencialQualidadeAdmin removido na Fase 4 (model absorvido em QualidadeCafe).


class ItemEntradaCafeInline(admin.TabularInline):
    model = ItemEntradaCafe
    extra = 1
    fields = ('codigo_lote', 'tipo_cafe', 'quantidade_sacas', 'peso_total_kg', 'tipo_preparo', 'tu', 'padrao')


@admin.register(EntradaCafe)
class EntradaCafeAdmin(admin.ModelAdmin):
    list_display = ('numero_documento', 'produtor', 'data_entrada', 'empresa', 'criado_por', 'criado_em')
    list_filter = ('empresa', 'data_entrada', 'produtor')
    search_fields = ('numero_documento', 'produtor__nome', 'observacoes')
    date_hierarchy = 'data_entrada'
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    inlines = [ItemEntradaCafeInline]
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(ItemEntradaCafe)
class ItemEntradaCafeAdmin(admin.ModelAdmin):
    list_display = ('codigo_lote', 'entrada', 'tipo_cafe', 'quantidade_sacas', 'peso_total_kg', 'empresa', 'criado_em')
    list_filter = ('empresa', 'tipo_cafe', 'tipo_preparo', 'entrada__data_entrada')
    search_fields = ('codigo_lote', 'entrada__numero_documento', 'entrada__produtor__nome')
    date_hierarchy = 'criado_em'
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por', 'peso_medio_saca')
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(ClassificacaoCafe)
class ClassificacaoCafeAdmin(admin.ModelAdmin):
    list_display = ('item', 'qualidade', 'peneira_17', 'catacao', 'fundo', 'broca', 'catacao_total', 'empresa', 'criado_em')
    list_filter = ('empresa', 'qualidade', 'criado_em')
    search_fields = ('item__codigo_lote', 'item__entrada__produtor__nome', 'observacoes')
    date_hierarchy = 'criado_em'
    filter_horizontal = ('bebidas_tipos',)
    readonly_fields = ('catacao_total', 'criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    fieldsets = (
        ('Informações Básicas', {
            'fields': ('item', 'qualidade', 'observacoes')
        }),
        ('Análise de Qualidade', {
            'fields': ('peneira_17', 'catacao', 'fundo', 'broca', 'impureza', 'catacao_total')
        }),
        ('Classificação (bebidas)', {
            'fields': ('bebidas_tipos',)
        }),
        ('Auditoria', {
            'fields': ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por'),
            'classes': ('collapse',)
        })
    )
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(SimulacaoPreco)
class SimulacaoPrecoAdmin(admin.ModelAdmin):
    list_display = ('criado_em', 'qualidade_cafe', 'classificacao_cafe', 'bolsa_valor', 'diferencial_aplicado', 'proposta', 'empresa', 'criado_por')
    list_filter = ('empresa', 'criado_em', 'qualidade_cafe')
    search_fields = ('observacoes', 'qualidade_cafe__codigo', 'classificacao_cafe__item__codigo_lote')
    date_hierarchy = 'criado_em'
    readonly_fields = ('diferencial_aplicado', 'catacao_total', 'resultado1', 'resultado2', 'proposta', 'criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    fieldsets = (
        ('Seleção do Café', {
            'fields': ('classificacao_cafe', 'qualidade_cafe'),
            'description': 'Selecione um café classificado OU uma qualidade'
        }),
        ('Referências de Mercado', {
            'fields': ('cotacao_bolsa', 'cotacao_dolar', 'bolsa_valor', 'dolar_valor', 'taxa_manual')
        }),
        ('Classificação para Simulação', {
            'fields': ('peneira_17', 'catacao', 'fundo', 'broca', 'impureza', 'bebidas_tipos', 'catacao_total'),
            'description': 'Dados preenchidos automaticamente baseados na seleção acima ou inseridos manualmente'
        }),
        ('Resultados Calculados', {
            'fields': ('diferencial_aplicado', 'resultado1', 'resultado2', 'proposta'),
            'classes': ('collapse',)
        }),
        ('Observações', {
            'fields': ('observacoes',)
        }),
        ('Auditoria', {
            'fields': ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por'),
            'classes': ('collapse',)
        })
    )
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


# Compatibilidade
@admin.register(Armazem)
class ArmazemAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cidade', 'estado', 'capacidade_sacas', 'ativo', 'criado_em')
    list_filter = ('ativo', 'estado', 'criado_em')
    search_fields = ('nome', 'cnpj', 'cidade')
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')
    
    fieldsets = (
        ('Dados Básicos', {
            'fields': ('nome', 'cnpj', 'capacidade_sacas', 'ativo')
        }),
        ('Endereço', {
            'fields': ('cep', 'logradouro', 'numero', 'complemento', 'bairro', 'cidade', 'estado', 'pais')
        }),
        ('Localização', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('Observações', {
            'fields': ('observacoes',)
        }),
        ('Auditoria', {
            'fields': ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por'),
            'classes': ('collapse',)
        }),
    )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(ArmazemLegado)
class ArmazemLegadoAdmin(admin.ModelAdmin):
    list_display = ('nome', 'cnpj', 'cidade', 'uf', 'ativo')
    list_filter = ('ativo', 'uf')
    search_fields = ('nome', 'cnpj', 'cidade')


# TemplateQualidadeCafeAdmin removido na Fase 4 (model absorvido em QualidadeCafe).


@admin.register(RegraPrecoQualidade)
class RegraPrecoQualidadeAdmin(admin.ModelAdmin):
    list_display = ('qualidade', 'modo', 'campo_classificacao', 'descricao', 'ajuste_preco', 'ativo', 'empresa', 'criado_em')
    list_filter = ('ativo', 'modo', 'campo_classificacao', 'qualidade__codigo', 'empresa', 'criado_em')
    search_fields = ('qualidade__codigo', 'descricao', 'observacoes')
    filter_horizontal = ('bebidas_aplicaveis',)
    readonly_fields = ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por')

    fieldsets = (
        ('Informações Básicas', {
            'fields': ('qualidade', 'modo', 'campo_classificacao', 'descricao', 'ativo', 'observacoes')
        }),
        ('Faixa de Valores (Para regras numéricas)', {
            'fields': ('valor_minimo', 'valor_maximo'),
            'description': 'Para regras de Peneira, Catação, Fundo, Broca, Impureza, etc.',
            'classes': ('collapse',)
        }),
        ('Bebida (Para regras de bebida)', {
            'fields': ('bebidas_aplicaveis',),
            'description': 'Para regras baseadas em tipos de bebida',
            'classes': ('collapse',)
        }),
        ('Ajuste de Preço', {
            'fields': ('ajuste_preco',),
            'description': 'Valor positivo = bonificação, valor negativo = desconto'
        }),
        ('Empresa', {
            'fields': ('empresa',)
        }),
        ('Auditoria', {
            'fields': ('criado_em', 'atualizado_em', 'criado_por', 'atualizado_por'),
            'classes': ('collapse',)
        })
    )
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.criado_por = request.user
        obj.atualizado_por = request.user
        super().save_model(request, obj, form, change)