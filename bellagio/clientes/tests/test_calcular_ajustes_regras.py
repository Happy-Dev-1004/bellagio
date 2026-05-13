"""Testes de caracterização para clientes.views.calcular_ajustes_regras_em_reais.

Esta função foi extraída do closure em ajax_precos_lotes_produtor. O algoritmo
difere dos outros de produto/api em 2 pontos-chave:
  1. Aplica matching TOLERANTE de bebidas: aceita código, nome, strings legadas
     do JSONField `bebida`, e separadores '/' ou '-' em nomes compostos.
  2. Para regras BEBIDA com `bebidas_aplicaveis.exists()`, aplica 1x se já passou
     no filtro de bebidas_aplicaveis — não faz match adicional contra bebida_valor.

Estes testes congelam esse comportamento específico. Migração ao serviço central
fica para Fase 2 quando o JSONField DEPRECATED `bebida` for removido.
"""
from decimal import Decimal

from django.test import TestCase

from clientes.views import calcular_ajustes_regras_em_reais
from produto.tests.factories import (
    make_classificacao,
    make_diferencial,
    make_empresa,
    make_entrada_e_item,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_tipo_cafe,
)


class AjustesRegrasFaixaTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_sem_qualidade_retorna_zero(self):
        from produto.models import ClassificacaoCafe
        c = ClassificacaoCafe(empresa=self.empresa, item=self.item, qualidade=None)
        c.save()
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("0"))

    def test_regra_faixa_fundo_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        c = make_classificacao(self.empresa, self.item, self.qualidade, fundo=Decimal("3"))
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("-10"))

    def test_regra_faixa_fora_nao_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        c = make_classificacao(self.empresa, self.item, self.qualidade, fundo=Decimal("5"))
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("0"))


class AjustesRegrasBebidaTolerantTestCase(TestCase):
    """O principal diferencial desta função: matching tolerante de bebida."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_bebida_via_m2m_bebidas_tipos(self):
        tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            bebidas_tipos=[tipo_rio],
        )
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("20"))

    # ATENÇÃO: Fase 2B removeu a tolerância a bebida_valor legado e matching por
    # JSONField `bebida`. Os testes abaixo eram caracterização daquele
    # comportamento — foram removidos conscientemente porque:
    #   - bebida_valor não existe mais no model
    #   - bebida JSONField será removido na Fase 2C
    #   - Agora o único caminho válido é o M2M bebidas_tipos + bebidas_aplicaveis

    # Teste 'test_bebida_json_legacy_field_e_ignorado' removido na Fase 2C:
    # o JSONField `bebida` foi dropado do model.


class AjustesRegrasBebidasAplicaveisTestCase(TestCase):
    """Quando regra tem bebidas_aplicaveis preenchido, o filtro é respeitado."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        self.tipo_duro = make_tipo_cafe(self.empresa, codigo="Duro", nome="Bebida Dura")
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_regra_fundo_com_bebidas_aplicaveis_filtra_fora(self):
        regra = make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            fundo=Decimal("3"),
            bebidas_tipos=[self.tipo_duro],
        )
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("0"))

    def test_regra_bebida_com_m2m_aplica_direto(self):
        """Regra tipo=BEBIDA com bebidas_aplicaveis preenchido: se passou no filtro,
        aplica sem olhar bebida_valor."""
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="", ajuste_preco=20)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            bebidas_tipos=[self.tipo_rio],
        )
        self.assertEqual(calcular_ajustes_regras_em_reais(c), Decimal("20"))
