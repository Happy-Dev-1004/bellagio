"""Fábricas mínimas para testes de cálculo de qualidade/simulação.

Estilo: funções simples (sem factory_boy) para bater com a infra Django existente.
Todas criam registros no banco de testes e retornam o objeto salvo.
"""
from decimal import Decimal

from empresas.models import Empresa
from produto.models import (
    ClassificacaoCafe,
    EntradaCafe,
    ItemEntradaCafe,
    QualidadeCafe,
    RegraPrecoQualidade,
    SimulacaoPreco,
    TipoCafe,
    Armazem,
)


_CNPJ_COUNTER = [0]


def _next_cnpj():
    """Gera um CNPJ único válido sintaticamente para testes (14 dígitos)."""
    _CNPJ_COUNTER[0] += 1
    base = f"{_CNPJ_COUNTER[0]:014d}"
    return base


def make_empresa(**kwargs):
    defaults = dict(
        razao_social="Empresa de Teste LTDA",
        nome_fantasia="Teste",
        cnpj=_next_cnpj(),
    )
    defaults.update(kwargs)
    empresa = Empresa(**defaults)
    empresa.save()
    return empresa


def make_tipo_cafe(empresa, codigo="RIO", nome="Bebida Rio", **kwargs):
    tipo, _ = TipoCafe.objects.get_or_create(
        empresa=empresa,
        codigo=codigo,
        defaults=dict(nome=nome, **kwargs),
    )
    return tipo


def make_qualidade(empresa, codigo="B1B", **kwargs):
    return QualidadeCafe.objects.create(
        empresa=empresa,
        codigo=codigo,
        **kwargs,
    )


def make_diferencial(empresa, qualidade, diferencial="150.0000", **kwargs):
    """Desde Fase 4, campos de Diferencial vivem em QualidadeCafe diretamente.
    A factory escreve nos campos da qualidade; o kwarg `ativo` foi removido
    (não faz mais sentido — QualidadeCafe já tem seu próprio `ativo`).
    """
    kwargs.pop('ativo', None)  # drop silencioso — incompat histórica aceita
    qualidade.diferencial = Decimal(diferencial)
    for campo in ('valor_percentual', 'hora_abertura_pregao', 'hora_fechamento_pregao',
                   'usar_base_saca_fixa', 'valor_base_saca'):
        if campo in kwargs:
            setattr(qualidade, campo, kwargs.pop(campo))
    qualidade.save()
    return qualidade


def make_template(empresa, qualidade, **kwargs):
    """Desde Fase 4, os valores padrão ficam em QualidadeCafe diretamente
    (peneira_17_padrao, catacao_padrao, etc.)."""
    defaults = dict(
        peneira_17=Decimal("73"),
        catacao=Decimal("2"),
        fundo=Decimal("3"),
        broca=Decimal("0.5"),
        impureza=Decimal("0"),
    )
    defaults.update(kwargs)
    bebidas_padrao = defaults.pop('bebidas_padrao', None)
    defaults.pop('ativo', None)  # legado

    qualidade.peneira_17_padrao = defaults.get('peneira_17')
    qualidade.catacao_padrao = defaults.get('catacao')
    qualidade.fundo_padrao = defaults.get('fundo')
    qualidade.broca_padrao = defaults.get('broca')
    qualidade.impureza_padrao = defaults.get('impureza')
    qualidade.save()
    if bebidas_padrao:
        qualidade.bebidas_padrao.set(bebidas_padrao)
    return qualidade


def make_regra_faixa(empresa, qualidade, tipo_regra, valor_minimo, valor_maximo,
                      ajuste_preco, descricao="Regra de teste", **kwargs):
    """Cria uma regra de faixa numérica.

    O kwarg `tipo_regra` é preservado pela compat das fases 0-2. A factory
    traduz para os campos novos: modo='FAIXA', campo_classificacao=tipo_regra.
    """
    return RegraPrecoQualidade.objects.create(
        empresa=empresa,
        qualidade=qualidade,
        modo='FAIXA',
        campo_classificacao=tipo_regra,
        valor_minimo=Decimal(str(valor_minimo)),
        valor_maximo=Decimal(str(valor_maximo)),
        ajuste_preco=Decimal(str(ajuste_preco)),
        descricao=descricao,
        **kwargs,
    )


def make_regra_progressiva(empresa, qualidade, tipo_regra, valor_referencia,
                            intervalo_progressivo, direcao, ajuste_preco,
                            descricao="Regra progressiva", **kwargs):
    """Cria uma regra progressiva.

    O kwarg `tipo_regra` vira `campo_classificacao` (qual campo da classificação
    avaliar). `modo` passa a ser 'PROGRESSIVA'.
    """
    return RegraPrecoQualidade.objects.create(
        empresa=empresa,
        qualidade=qualidade,
        modo='PROGRESSIVA',
        campo_classificacao=tipo_regra,
        valor_referencia=Decimal(str(valor_referencia)),
        intervalo_progressivo=Decimal(str(intervalo_progressivo)),
        direcao_progressiva=direcao,
        ajuste_preco=Decimal(str(ajuste_preco)),
        descricao=descricao,
        **kwargs,
    )


def make_regra_bebida(empresa, qualidade, bebida_valor="Rio", ajuste_preco="20",
                       descricao="Regra bebida", **kwargs):
    """Cria uma regra de bebida (modo='BEBIDA').

    O kwarg `bebida_valor` é mantido por compat: a factory cria/reutiliza um
    TipoCafe com esse código e adiciona ao M2M `bebidas_aplicaveis`.
    """
    regra = RegraPrecoQualidade.objects.create(
        empresa=empresa,
        qualidade=qualidade,
        modo='BEBIDA',
        ajuste_preco=Decimal(str(ajuste_preco)),
        descricao=descricao,
        **kwargs,
    )
    if bebida_valor:
        tipo, _ = TipoCafe.objects.get_or_create(
            empresa=empresa,
            codigo=bebida_valor,
            defaults={'nome': f'Bebida {bebida_valor}'},
        )
        regra.bebidas_aplicaveis.add(tipo)
    return regra


def make_armazem(empresa, nome="Armazém Teste", **kwargs):
    return Armazem.objects.create(empresa=empresa, nome=nome, **kwargs)


def make_cliente_produtor(empresa, nome="Produtor Teste"):
    """Cria um Cliente (produtor) — pessoa física."""
    from clientes.models import Cliente
    return Cliente.objects.create(
        empresa=empresa,
        tipo_pessoa='F',
        nome_completo=nome,
    )


def make_entrada_e_item(empresa, tipo_cafe=None, codigo_lote=None):
    """Cria uma EntradaCafe + ItemEntradaCafe prontos para ter uma Classificacao."""
    from datetime import date

    armazem = make_armazem(empresa)
    produtor = make_cliente_produtor(empresa)
    entrada = EntradaCafe.objects.create(
        empresa=empresa,
        produtor=produtor,
        armazem=armazem,
        data_entrada=date.today(),
    )
    if codigo_lote is None:
        _CNPJ_COUNTER[0] += 1
        codigo_lote = f"LOTE-{_CNPJ_COUNTER[0]}"
    item = ItemEntradaCafe.objects.create(
        empresa=empresa,
        entrada=entrada,
        codigo_lote=codigo_lote,
        tipo_cafe=tipo_cafe,
        quantidade_sacas=Decimal("100"),
        peso_total_kg=Decimal("6000"),
    )
    return entrada, item


def make_classificacao(empresa, item, qualidade, bebidas_tipos=None, **kwargs):
    """Cria uma ClassificacaoCafe. Se bebidas_tipos for passado, adiciona ao M2M
    DEPOIS do primeiro save e chama recalcular."""
    defaults = dict(
        peneira_17=Decimal("70"),
        catacao=Decimal("2"),
        fundo=Decimal("3"),
        broca=Decimal("0.5"),
        impureza=Decimal("0"),
    )
    defaults.update(kwargs)
    classif = ClassificacaoCafe(
        empresa=empresa,
        item=item,
        qualidade=qualidade,
        **defaults,
    )
    classif.save()
    if bebidas_tipos:
        classif.bebidas_tipos.set(bebidas_tipos)
        # Recalcular forçando com M2M agora acessível
        classif.calcular_diferencial()
        classif.save(update_fields=['diferencial_base', 'ajustes_regras', 'diferencial_total'])
    return classif


def make_simulacao(empresa, qualidade, bebidas_tipos=None, bebidas_tipos_produtor=None, **kwargs):
    """Cria uma SimulacaoPreco usando qualidade_cafe (sem classificação)."""
    defaults = dict(
        bolsa_valor=Decimal("350"),
        dolar_valor=Decimal("5.5"),
        taxa_manual=Decimal("1.3228"),
        peneira_17=Decimal("73"),
        catacao=Decimal("2"),
        fundo=Decimal("3"),
        broca=Decimal("0.5"),
        impureza=Decimal("0"),
        peneira_17_produtor=Decimal("73"),
        catacao_produtor=Decimal("2"),
        fundo_produtor=Decimal("3"),
        broca_produtor=Decimal("0.5"),
        impureza_produtor=Decimal("0"),
    )
    defaults.update(kwargs)
    sim = SimulacaoPreco(empresa=empresa, qualidade_cafe=qualidade, **defaults)
    sim.save()
    if bebidas_tipos:
        sim.bebidas_tipos.set(bebidas_tipos)
    if bebidas_tipos_produtor:
        sim.bebidas_tipos_produtor.set(bebidas_tipos_produtor)
    if bebidas_tipos or bebidas_tipos_produtor:
        sim.calcular_proposta()
        sim.calcular_proposta_produtor()
        sim.save(update_fields=[
            'diferencial_aplicado', 'resultado1', 'resultado2', 'proposta', 'proposta_produtor'
        ])
    return sim
