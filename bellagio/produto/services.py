
from decimal import Decimal
from datetime import datetime, time
from django.utils import timezone

def aplicar_logica_horario_pregao(diferencial_base: Decimal, valor_percentual: Decimal,
                                 hora_abertura: time, hora_fechamento: time) -> Decimal:
    """
    Aplica lógica de horário do pregão ao diferencial:
    - Durante horário comercial: usa diferencial base
    - Após fechamento ou fins de semana: aplica percentual adicional
    - Segunda na abertura: volta ao diferencial base
    """
    agora = timezone.localtime()
    hora_atual = agora.time()
    dia_semana = agora.weekday()  # 0=segunda, 6=domingo
    
    # Fins de semana (sábado=5, domingo=6) - mantém percentual
    if dia_semana >= 5:
        percentual_adicional = diferencial_base * (valor_percentual / Decimal("100"))
        return diferencial_base + percentual_adicional
    
    # Dias úteis - verifica horário
    if hora_atual < hora_abertura or hora_atual > hora_fechamento:
        # Fora do horário comercial - aplica percentual
        percentual_adicional = diferencial_base * (valor_percentual / Decimal("100"))
        return diferencial_base + percentual_adicional
    else:
        # Dentro do horário comercial - usa diferencial base
        return diferencial_base

def calcular_proposta(bolsa_cents_lb: Decimal,
                      dolar_brl: Decimal,
                      fator: Decimal,
                      diferencial_cents_lb: Decimal,
                      premio: Decimal = Decimal("0"),
                      desconto: Decimal = Decimal("0"),
                      funrural_pct: Decimal = Decimal("0"),
                      frete_terceiro: Decimal = Decimal("0"),
                      pedagio: Decimal = Decimal("0"),
                      kms_roda: Decimal = Decimal("0"),
                      corretagem: Decimal = Decimal("0"),
                      valor_percentual: Decimal = Decimal("0"),
                      hora_abertura: time = time(9, 0),
                      hora_fechamento: time = time(17, 0),
                      usar_base_saca_fixa: bool = False,
                      valor_base_saca_fixo: Decimal = None):
    """
    Retorna dict com resultado1, resultado2, valor_saca_bruto, valor_compra_saca, valor_sistema_saca.
    
    MODO DUAL DE CÁLCULO:
    1. Modo Dinâmico (padrão): Calcula valorBaseSaca a partir de bolsa, dólar e diferencial
       r1 = bolsa - diferencial_ajustado
       r2 = r1 * fator
       bruto = r2 * dolar
       
    2. Modo Fixo (usar_base_saca_fixa=True): Usa valor_base_saca_fixo diretamente
       bruto = valor_base_saca_fixo (pula cálculo de bolsa/dólar)
    
    Em ambos os casos, continua:
      liquido = bruto + premio - desconto - corretagem - frete - pedagio
      sistema = liquido * (1 - funrural_pct/100)
    """
    
    if usar_base_saca_fixa and valor_base_saca_fixo is not None:
        # MODO FIXO: usa valor fixo como base, mas aplica regras de pregão (igual simulação)
        r1 = None  # Não aplicável no modo fixo
        r2 = None  # Não aplicável no modo fixo
        
        # Aplicar lógica de pregão sobre o valor fixo (percentual adicional fora do horário)
        bruto = aplicar_logica_horario_pregao(
            valor_base_saca_fixo, valor_percentual, hora_abertura, hora_fechamento
        )
        diferencial_ajustado = Decimal("0")  # Não usa diferencial no modo fixo
    else:
        # MODO DINÂMICO: cálculo tradicional com bolsa, dólar e diferencial
        diferencial_ajustado = aplicar_logica_horario_pregao(
            diferencial_cents_lb, valor_percentual, hora_abertura, hora_fechamento
        )
        
        r1 = bolsa_cents_lb - diferencial_ajustado
        r2 = r1 * fator
        bruto = r2 * dolar_brl
    
    liquido = bruto + premio - desconto - corretagem - frete_terceiro - pedagio
    sistema = liquido * (Decimal("1") - (funrural_pct/Decimal("100")))
    
    return dict(
        resultado1=r1, 
        resultado2=r2, 
        valor_saca_bruto=bruto,
        valor_compra_saca=liquido, 
        valor_sistema_saca=sistema,
        diferencial_aplicado=diferencial_ajustado,
        modo_calculo='fixo' if (usar_base_saca_fixa and valor_base_saca_fixo is not None) else 'dinamico'
    )
