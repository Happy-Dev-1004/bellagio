"""Service canônico de simulação de preço para um conjunto de inputs.

Esta é a fonte única de verdade do cálculo de preço (lado Python) e foi extraída
para garantir paridade entre:
  - O simulador admin (`SimulacaoPreco._aplicar_modo_calculo` em produto/models.py)
  - A nova tela do produtor (clientes/views.py:ajax_simular_preco_produtor)

A fórmula reproduzida aqui é EXATAMENTE a do `SimulacaoPreco._aplicar_modo_calculo`:

  Modo dinâmico (default):
      diferencial_total = diferencial_base + ajustes_regras
      resultado1        = bolsa_valor - diferencial_total
      resultado2        = resultado1 * taxa_manual
      proposta          = resultado2 * dolar_valor

  Modo fixo (qualidade.usar_base_saca_fixa = True e valor_base_saca não-nulo):
      bruto    = aplicar_logica_horario_pregao(valor_base_saca, valor_percentual,
                                               hora_abertura_pregao, hora_fechamento_pregao)
      proposta = bruto + ajustes_regras

NOTAS DE COMPATIBILIDADE
- Usa `aplicar_regras_qualidade(respeitar_bebidas_aplicaveis=True)` — comportamento
  idêntico ao admin. (`clientes/views.ajax_precos_lotes_produtor` usa `False` —
  divergência consciente, fora do escopo desta feature.)
- `taxa_manual` default = Decimal("1.3228") — mesma constante do dashboard atual
  e do simulador admin.
- No modo dinâmico do admin, o horário de pregão NÃO é aplicado sobre o
  diferencial (ele é aplicado apenas no modo fixo). Replicamos esse comportamento.
"""
from decimal import Decimal
from datetime import time
from typing import Iterable, Optional

from .regras import aplicar_regras_qualidade
from .pricing import aplicar_logica_horario_pregao


TAXA_MANUAL_PADRAO = Decimal("1.3228")


def simular_preco(
    qualidade,
    *,
    peneira_17: Optional[Decimal] = None,
    catacao: Optional[Decimal] = None,
    fundo: Optional[Decimal] = None,
    broca: Optional[Decimal] = None,
    impureza: Optional[Decimal] = None,
    bebidas_codigos: Optional[Iterable[str]] = None,
    bolsa_valor: Decimal = Decimal("0"),
    dolar_valor: Decimal = Decimal("0"),
    taxa_manual: Decimal = TAXA_MANUAL_PADRAO,
) -> dict:
    """Simula o preço de uma saca para um conjunto de inputs e uma qualidade.

    Args:
        qualidade: instância de QualidadeCafe. Se None, retorna dict zerado.
        peneira_17, catacao, fundo, broca, impureza: atributos medidos (em %),
            todos opcionais — regras que dependem de campos não fornecidos
            simplesmente não aplicam.
        bebidas_codigos: lista de códigos de bebida (ex.: ["Rio", "Riado"])
            para regras tipo BEBIDA e para filtrar regras com bebidas_aplicaveis.
        bolsa_valor: cotação da bolsa em cents/lb (modo dinâmico).
        dolar_valor: cotação do dólar em R$/USD (modo dinâmico).
        taxa_manual: taxa de conversão da fórmula dinâmica (default 1.3228).

    Returns:
        dict com chaves:
          proposta              — R$/saca (Decimal)
          diferencial_aplicado  — cents/lb (Decimal); 0 no modo fixo
          ajustes_regras        — R$/saca (Decimal); soma de ajustes das regras
          resultado1            — cents/lb (Decimal); 0 no modo fixo
          resultado2            — Decimal; 0 no modo fixo
          modo_calculo          — 'dinamico' | 'fixo' | 'indefinido'
          fora_pregao           — bool; True quando o cálculo aplicou o
                                   percentual de fora-do-pregão (apenas modo fixo)
    """
    if qualidade is None:
        return {
            'proposta': Decimal("0"),
            'diferencial_aplicado': Decimal("0"),
            'ajustes_regras': Decimal("0"),
            'resultado1': Decimal("0"),
            'resultado2': Decimal("0"),
            'modo_calculo': 'indefinido',
            'fora_pregao': False,
        }

    catacao_total = (catacao or Decimal("0")) + (fundo or Decimal("0"))

    base, ajustes = aplicar_regras_qualidade(
        qualidade,
        peneira_17=peneira_17,
        catacao=catacao,
        fundo=fundo,
        broca=broca,
        impureza=impureza,
        catacao_total=catacao_total,
        bebidas_codigos=bebidas_codigos,
        respeitar_bebidas_aplicaveis=True,
    )

    if qualidade.usar_base_saca_fixa and qualidade.valor_base_saca is not None:
        bruto = aplicar_logica_horario_pregao(
            qualidade.valor_base_saca,
            qualidade.valor_percentual or Decimal("0"),
            qualidade.hora_abertura_pregao or time(9, 0),
            qualidade.hora_fechamento_pregao or time(17, 0),
        )
        proposta = bruto + ajustes
        return {
            'proposta': proposta,
            'diferencial_aplicado': Decimal("0"),
            'ajustes_regras': ajustes,
            'resultado1': Decimal("0"),
            'resultado2': Decimal("0"),
            'modo_calculo': 'fixo',
            'fora_pregao': bruto != qualidade.valor_base_saca,
        }

    diferencial_total = base + ajustes
    r1 = bolsa_valor - diferencial_total
    r2 = r1 * taxa_manual
    proposta = r2 * dolar_valor
    return {
        'proposta': proposta,
        'diferencial_aplicado': diferencial_total,
        'ajustes_regras': ajustes,
        'resultado1': r1,
        'resultado2': r2,
        'modo_calculo': 'dinamico',
        'fora_pregao': False,
    }
