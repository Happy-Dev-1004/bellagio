"""Fonte da verdade para padrões de qualidade Bellagio (B1B-B10B).

Consumido por `produto/management/commands/seed_qualidades.py`. Editar este
arquivo e re-rodar o comando é o fluxo oficial para acrescentar novos
padrões ou ajustar regras existentes.

Convenções:
- `valor_referencia` em regras PROGRESSIVA é OMITIDO. O seed propaga
  automaticamente do `*_padrao` da qualidade conforme `campo_classificacao`
  (PENEIRA → peneira_17_padrao, CATACAO → catacao_padrao, etc.). Para forçar
  um valor diferente, basta incluir `"valor_referencia": Decimal("...")`.
- `bebidas_aplicaveis` é uma lista de códigos de TipoCafe (resolvidos no
  momento do seed dentro da mesma empresa).
"""
from decimal import Decimal


# TipoCafe que precisam existir antes do seed criar regras BEBIDA.
# `setup_tipos_cafe` já garante DURO/RIADO/RIO/B1B/B2B/MOLE/APENAS_MOLE/ESTRITAMENTE_MOLE.
TIPOS_CAFE_EXTRAS = [
    {"codigo": "RIADO_1", "nome": "Bebida 1 Riada", "descricao": "Riada gradação 1"},
    {"codigo": "RIADO_2", "nome": "Bebida 2 Riada", "descricao": "Riada gradação 2"},
    {"codigo": "RIADO_3", "nome": "Bebida 3 Riada", "descricao": "Riada gradação 3"},
    {"codigo": "RIADO_4", "nome": "Bebida 4 Riada", "descricao": "Riada gradação 4"},
    {"codigo": "RIO_1", "nome": "Bebida 1 Rio", "descricao": "Rio gradação 1"},
    {"codigo": "RIO_2", "nome": "Bebida 2 Rio", "descricao": "Rio gradação 2"},
    {
        "codigo": "DURO_RIADO_RIO",
        "nome": "Mistura Duro / Riado / Rio",
        "descricao": "Bebida mista contendo Duro, Riado e Rio",
    },
    {
        "codigo": "RIADO_RIO",
        "nome": "Mistura Riado / Rio",
        "descricao": "Bebida mista contendo Riado e Rio",
    },
]


# Regras FAIXA reutilizadas em B3B, B4B, B5B (compõe um bloco "padrão escalonado")
_FAIXAS_FUNDO_PADRAO = [
    {"modo": "FAIXA", "campo_classificacao": "FUNDO", "valor_minimo": Decimal("7"),  "valor_maximo": Decimal("9"),  "ajuste_preco": Decimal("-30.00"),  "descricao": "Fundo de 7% a 9% Descontar R$ 30,00"},
    {"modo": "FAIXA", "campo_classificacao": "FUNDO", "valor_minimo": Decimal("10"), "valor_maximo": Decimal("12"), "ajuste_preco": Decimal("-60.00"),  "descricao": "Fundo de 10% a 12% Descontar R$ 60,00"},
    {"modo": "FAIXA", "campo_classificacao": "FUNDO", "valor_minimo": Decimal("13"), "valor_maximo": Decimal("15"), "ajuste_preco": Decimal("-100.00"), "descricao": "Fundo de 13% a 15% Descontar R$ 100,00"},
]

_FAIXAS_BROCA_BASE = [
    {"modo": "FAIXA", "campo_classificacao": "BROCA", "valor_minimo": Decimal("6"),  "valor_maximo": Decimal("8"),  "ajuste_preco": Decimal("-20.00"), "descricao": "Broca de 6% a 8% Descontar R$ 20,00"},
    {"modo": "FAIXA", "campo_classificacao": "BROCA", "valor_minimo": Decimal("9"),  "valor_maximo": Decimal("12"), "ajuste_preco": Decimal("-50.00"), "descricao": "Broca de 9% a 12% Descontar R$ 50,00"},
    {"modo": "FAIXA", "campo_classificacao": "BROCA", "valor_minimo": Decimal("13"), "valor_maximo": Decimal("16"), "ajuste_preco": Decimal("-70.00"), "descricao": "Broca de 13% a 16% Descontar R$ 70,00"},
]

_FAIXA_BROCA_EXTRA_17_25 = {
    "modo": "FAIXA", "campo_classificacao": "BROCA", "valor_minimo": Decimal("17"), "valor_maximo": Decimal("25"),
    "ajuste_preco": Decimal("-120.00"), "descricao": "Broca de 17% a 25% Descontar R$ 120,00",
}

# Progressiva PENEIRA fixa: -10 a cada 5% a menos
_PROGRESSIVA_PENEIRA_MENOS_5 = {
    "modo": "PROGRESSIVA", "campo_classificacao": "PENEIRA",
    "intervalo_progressivo": Decimal("5"), "direcao_progressiva": "MENOS",
    "ajuste_preco": Decimal("-10.00"),
    "descricao": "A cada 5% a menos de peneira tirar R$ 10,00",
}

def _progressiva_catacao_mais_3(ajuste: Decimal):
    return {
        "modo": "PROGRESSIVA", "campo_classificacao": "CATACAO",
        "intervalo_progressivo": Decimal("3"), "direcao_progressiva": "MAIS",
        "ajuste_preco": ajuste,
        "descricao": f"A cada 3% a mais catação tirar R$ {abs(ajuste)}",
    }


QUALIDADES_PADRAO = [
    # ============================== B1B ==============================
    {
        "codigo": "B1B",
        "descricao": "Bebida 1ª Boa",
        "padrao": {
            "peneira_17_padrao": Decimal("30"),
            "catacao_padrao": Decimal("10"),
            "fundo_padrao": Decimal("0"),
            "broca_padrao": Decimal("3"),
            "impureza_padrao": Decimal("0.50"),
            "bebidas_padrao_codigos": ["DURO"],
        },
        "regras": [
            _PROGRESSIVA_PENEIRA_MENOS_5,
            _progressiva_catacao_mais_3(Decimal("-25.00")),
        ],
    },
    # ============================== B2B ==============================
    {
        "codigo": "B2B",
        "descricao": "Bebida 2ª Boa",
        "padrao": {
            "peneira_17_padrao": Decimal("30"),
            "catacao_padrao": Decimal("10"),
            "fundo_padrao": Decimal("5"),
            "broca_padrao": Decimal("3"),
            "impureza_padrao": Decimal("0.50"),
            "bebidas_padrao_codigos": ["DURO"],
        },
        "regras": [
            _PROGRESSIVA_PENEIRA_MENOS_5,
            _progressiva_catacao_mais_3(Decimal("-25.00")),
        ],
    },
    # ============================== B3B ==============================
    {
        "codigo": "B3B",
        "descricao": "Bebida 3ª Boa",
        "padrao": {
            "peneira_17_padrao": Decimal("25"),
            "catacao_padrao": Decimal("15"),
            "fundo_padrao": Decimal("5"),
            "broca_padrao": Decimal("3"),
            "impureza_padrao": Decimal("0.50"),
            "bebidas_padrao_codigos": ["DURO"],
        },
        "regras": [
            _PROGRESSIVA_PENEIRA_MENOS_5,
            *_FAIXAS_FUNDO_PADRAO,
            *_FAIXAS_BROCA_BASE,
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-20.00"),  "bebidas_aplicaveis": ["RIADO_1"], "descricao": "Bebida 1 Riada Descontar R$ 20,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-40.00"),  "bebidas_aplicaveis": ["RIADO_2"], "descricao": "Bebida 2 Riada Descontar R$ 40,00"},
            _progressiva_catacao_mais_3(Decimal("-25.00")),
        ],
    },
    # ============================== B4B ==============================
    {
        "codigo": "B4B",
        "descricao": "Bebida 4ª Boa",
        "padrao": {
            "peneira_17_padrao": Decimal("25"),
            "catacao_padrao": Decimal("20"),
            "fundo_padrao": Decimal("5"),
            "broca_padrao": Decimal("5"),
            "impureza_padrao": Decimal("0.50"),
            "bebidas_padrao_codigos": ["DURO"],
        },
        "regras": [
            _PROGRESSIVA_PENEIRA_MENOS_5,
            *_FAIXAS_FUNDO_PADRAO,
            *_FAIXAS_BROCA_BASE,
            _FAIXA_BROCA_EXTRA_17_25,
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-70.00"), "bebidas_aplicaveis": ["RIADO_3"], "descricao": "Bebida 3 Riada Descontar R$ 70,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-50.00"), "bebidas_aplicaveis": ["RIO_1"],   "descricao": "Bebida 1 Rio Descontar R$ 50,00"},
            _progressiva_catacao_mais_3(Decimal("-30.00")),
        ],
    },
    # ============================== B5B ==============================
    {
        "codigo": "B5B",
        "descricao": "Bebida 5ª Boa",
        "padrao": {
            "peneira_17_padrao": Decimal("25"),
            "catacao_padrao": Decimal("20"),
            "fundo_padrao": Decimal("5"),
            "broca_padrao": Decimal("3"),
            "impureza_padrao": Decimal("0.50"),
            "bebidas_padrao_codigos": ["DURO"],
        },
        "regras": [
            _PROGRESSIVA_PENEIRA_MENOS_5,
            *_FAIXAS_FUNDO_PADRAO,
            *_FAIXAS_BROCA_BASE,
            _FAIXA_BROCA_EXTRA_17_25,
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-100.00"), "bebidas_aplicaveis": ["RIADO_4"],         "descricao": "Bebida 4 Riada Descontar R$ 100,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-50.00"),  "bebidas_aplicaveis": ["RIO_1"],            "descricao": "Bebida 1 Rio Descontar R$ 50,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-100.00"), "bebidas_aplicaveis": ["RIO_2"],            "descricao": "Bebida 2 Rio Descontar R$ 100,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-200.00"), "bebidas_aplicaveis": ["DURO_RIADO_RIO"],   "descricao": "Duro / Riado / Rio Descontar R$ 200,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-300.00"), "bebidas_aplicaveis": ["RIADO_RIO"],        "descricao": "Riado / Rio Descontar R$ 300,00"},
            {"modo": "BEBIDA", "ajuste_preco": Decimal("-400.00"), "bebidas_aplicaveis": ["RIO"],              "descricao": "Rio Descontar R$ 400,00"},
            _progressiva_catacao_mais_3(Decimal("-25.00")),
        ],
    },
]


# Mapa: campo_classificacao da regra PROGRESSIVA → atributo *_padrao na QualidadeCafe.
# Usado pelo seed para resolver `valor_referencia` quando ausente na regra.
PROGRESSIVA_REF_FIELD = {
    "PENEIRA": "peneira_17_padrao",
    "CATACAO": "catacao_padrao",
    "FUNDO": "fundo_padrao",
    "BROCA": "broca_padrao",
    "IMPUREZA": "impureza_padrao",
    "CATACAO_TOTAL": "catacao_total_padrao",
}
