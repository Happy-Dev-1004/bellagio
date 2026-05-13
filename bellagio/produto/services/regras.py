"""Aplicação de regras de preço (RegraPrecoQualidade) sobre valores de classificação.

Ponto único de verdade para "dado uma qualidade e os valores medidos, qual é o
diferencial base e qual é a soma dos ajustes das regras aplicáveis".

Antes deste módulo, essa lógica estava duplicada em pelo menos 4 lugares:
  - produto/models.py:ClassificacaoCafe.calcular_diferencial
  - produto/models.py:SimulacaoPreco.calcular_proposta
  - produto/models.py:SimulacaoPreco.calcular_proposta_produtor
  - api/views.py:calcular_preco_lote
  - api/serializers.py:ClassificacaoComPrecoSerializer (get_diferencial_base / get_ajustes_regras)
  - clientes/views.py:ajax_precos_lotes_produtor (closure _calcular_ajustes_regras_em_reais)

Cada cópia tinha pequenas variações (algumas respeitam `regra.bebidas_aplicaveis`,
outras não; algumas usam `classificacao.bebida` JSONField, outras o M2M `bebidas_tipos`).
Este módulo preserva essas variações via parâmetros — NÃO unifica nem normaliza
comportamento. Cada call-site continua produzindo exatamente o mesmo output de
antes da extração. Fixes de divergência ficam para decisões conscientes em fases
posteriores.
"""
from decimal import Decimal
from typing import Iterable, Optional


def aplicar_regras_qualidade(
    qualidade,
    *,
    peneira_17: Optional[Decimal] = None,
    catacao: Optional[Decimal] = None,
    fundo: Optional[Decimal] = None,
    broca: Optional[Decimal] = None,
    impureza: Optional[Decimal] = None,
    catacao_total: Optional[Decimal] = None,
    bebidas_codigos: Optional[Iterable[str]] = None,
    respeitar_bebidas_aplicaveis: bool = True,
) -> tuple[Decimal, Decimal]:
    """Retorna (diferencial_base, ajustes_regras) para uma qualidade e um conjunto
    de valores medidos.

    Args:
        qualidade: instância de QualidadeCafe. Pode ser None — nesse caso retorna (0, 0).
        peneira_17, catacao, fundo, broca, impureza, catacao_total: valores medidos da
            classificação em %. Se None, regras do respectivo tipo não aplicam.
        bebidas_codigos: lista de códigos de bebida (ex: ["Rio", "Riado"]) para
            regras tipo BEBIDA. Comparados case-sensitive contra os códigos em
            `regra.bebidas_aplicaveis` (M2M).
        respeitar_bebidas_aplicaveis: se True (default, comportamento do produto/models),
            regras que têm `bebidas_aplicaveis` preenchido só aplicam quando há pelo menos
            uma bebida em comum com `bebidas_codigos`. Se False (comportamento de
            api/views), o filtro é ignorado.

    Returns:
        (diferencial_base, ajustes_regras) como Decimals.
        O consumidor é responsável por compor o preço final (produto subtrai o
        diferencial, api soma — cada um tem sua fórmula).
    """
    diferencial_base = Decimal("0")
    ajustes_regras = Decimal("0")

    if qualidade is None:
        return diferencial_base, ajustes_regras

    # Diferencial base: desde Fase 4 é campo direto em QualidadeCafe.
    if qualidade.diferencial is not None:
        diferencial_base = qualidade.diferencial

    bebidas_codigos_list = list(bebidas_codigos) if bebidas_codigos else []
    regras = qualidade.regras_preco.filter(ativo=True)

    for regra in regras:
        # Filtro por bebidas_aplicaveis: só se aplica a regras que NÃO são BEBIDA.
        # Para regras BEBIDA, o M2M bebidas_aplicaveis é o que define a própria
        # aplicabilidade, não um filtro.
        if (respeitar_bebidas_aplicaveis
                and regra.modo != 'BEBIDA'
                and regra.bebidas_aplicaveis.exists()):
            bebidas_regra = set(
                regra.bebidas_aplicaveis.values_list('codigo', flat=True)
            )
            if not any(cod in bebidas_regra for cod in bebidas_codigos_list):
                continue

        if regra.modo == 'BEBIDA':
            # Itera bebidas da classificação; aplica UMA vez mesmo com múltiplas batendo.
            for codigo in bebidas_codigos_list:
                if regra.aplica_regra(None, [codigo]):
                    ajustes_regras += regra.ajuste_preco
                    break
            continue

        valor = _valor_do_campo(regra.campo_classificacao,
                                 peneira_17=peneira_17,
                                 catacao=catacao,
                                 fundo=fundo,
                                 broca=broca,
                                 impureza=impureza,
                                 catacao_total=catacao_total)

        if not regra.aplica_regra(valor):
            continue

        if regra.modo == 'PROGRESSIVA':
            ajustes_regras += regra.calcular_ajuste_progressivo(valor)
        else:  # FAIXA
            ajustes_regras += regra.ajuste_preco

    return diferencial_base, ajustes_regras


def _valor_do_campo(campo_classificacao, **valores) -> Optional[Decimal]:
    """Retorna qual dos valores da classificação a regra deve testar."""
    mapping = {
        'PENEIRA': valores.get('peneira_17'),
        'CATACAO': valores.get('catacao'),
        'FUNDO': valores.get('fundo'),
        'BROCA': valores.get('broca'),
        'IMPUREZA': valores.get('impureza'),
        'CATACAO_TOTAL': valores.get('catacao_total'),
    }
    return mapping.get(campo_classificacao)
