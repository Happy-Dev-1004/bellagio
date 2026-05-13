"""Testes de caracterização para ClassificacaoCafe.calcular_diferencial.

Congela o comportamento ATUAL — inclusive bugs pré-existentes conhecidos. Cada
caso documenta o que o código faz hoje para que refatores posteriores possam ser
validados por paridade numérica.

Bug conhecido pré-existente coberto por este arquivo:
  ClassificacaoCafe.save() chama calcular_diferencial ANTES do primeiro save, então
  self.pk is None → bebidas_tipos retorna [] → regras BEBIDA não disparam na criação.
  As fábricas de teste chamam recalcular() APÓS o set do M2M para conseguir testar
  regras BEBIDA; ver make_classificacao em factories.py.
"""
from decimal import Decimal

from django.test import TestCase

from produto.tests.factories import (
    make_classificacao,
    make_diferencial,
    make_empresa,
    make_entrada_e_item,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
    make_tipo_cafe,
)


class CalcularDiferencialSemRegrasTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.qualidade = make_qualidade(cls.empresa)
        cls.tipo_cafe = make_tipo_cafe(cls.empresa, codigo="DURO", nome="Bebida Dura")
        cls.entrada, cls.item = make_entrada_e_item(cls.empresa, tipo_cafe=cls.tipo_cafe)

    def test_sem_diferencial_e_sem_regras_retorna_zero(self):
        classif = make_classificacao(self.empresa, self.item, self.qualidade)
        self.assertEqual(classif.diferencial_base, Decimal("0"))
        self.assertEqual(classif.ajustes_regras, Decimal("0"))
        self.assertEqual(classif.diferencial_total, Decimal("0"))

    def test_com_diferencial_e_sem_regras_retorna_so_o_base(self):
        make_diferencial(self.empresa, self.qualidade, diferencial="150")
        classif = make_classificacao(self.empresa, self.item, self.qualidade)
        self.assertEqual(classif.diferencial_base, Decimal("150"))
        self.assertEqual(classif.ajustes_regras, Decimal("0"))
        self.assertEqual(classif.diferencial_total, Decimal("150"))

    def test_sem_qualidade_retorna_zero(self):
        # Cria sem qualidade — save com qualidade=None deve zerar tudo
        from produto.models import ClassificacaoCafe
        classif = ClassificacaoCafe(
            empresa=self.empresa,
            item=self.item,
            qualidade=None,
            peneira_17=Decimal("70"),
        )
        classif.save()
        self.assertEqual(classif.diferencial_base, Decimal("0"))
        self.assertEqual(classif.ajustes_regras, Decimal("0"))
        self.assertEqual(classif.diferencial_total, Decimal("0"))


class CalcularDiferencialRegraFaixaTestCase(TestCase):
    """Cobre todos os tipo_regra de faixa: PENEIRA, CATACAO, FUNDO, BROCA,
    IMPUREZA, CATACAO_TOTAL — dentro e fora da faixa."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def _classif(self, **overrides):
        return make_classificacao(self.empresa, self.item, self.qualidade, **overrides)

    def test_peneira_dentro_da_faixa_soma_ajuste(self):
        make_regra_faixa(self.empresa, self.qualidade, 'PENEIRA', 60, 70, ajuste_preco=-5)
        c = self._classif(peneira_17=Decimal("65"))
        self.assertEqual(c.ajustes_regras, Decimal("-5"))
        self.assertEqual(c.diferencial_total, Decimal("95"))

    def test_peneira_fora_da_faixa_nao_soma(self):
        make_regra_faixa(self.empresa, self.qualidade, 'PENEIRA', 60, 70, ajuste_preco=-5)
        c = self._classif(peneira_17=Decimal("75"))
        self.assertEqual(c.ajustes_regras, Decimal("0"))
        self.assertEqual(c.diferencial_total, Decimal("100"))

    def test_catacao_dentro_da_faixa(self):
        make_regra_faixa(self.empresa, self.qualidade, 'CATACAO', 1, 3, ajuste_preco=-8)
        c = self._classif(catacao=Decimal("2"))
        self.assertEqual(c.ajustes_regras, Decimal("-8"))

    def test_fundo_dentro_da_faixa(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        c = self._classif(fundo=Decimal("3"))
        self.assertEqual(c.ajustes_regras, Decimal("-10"))

    def test_broca_dentro_da_faixa(self):
        make_regra_faixa(self.empresa, self.qualidade, 'BROCA', 0, 1, ajuste_preco=-3)
        c = self._classif(broca=Decimal("0.5"))
        self.assertEqual(c.ajustes_regras, Decimal("-3"))

    def test_impureza_dentro_da_faixa(self):
        make_regra_faixa(self.empresa, self.qualidade, 'IMPUREZA', 0, 2, ajuste_preco=-4)
        c = self._classif(impureza=Decimal("1"))
        self.assertEqual(c.ajustes_regras, Decimal("-4"))

    def test_catacao_total_calculado_automaticamente(self):
        """catacao_total = catacao + fundo, calculado em save()."""
        make_regra_faixa(self.empresa, self.qualidade, 'CATACAO_TOTAL', 4, 6, ajuste_preco=-15)
        c = self._classif(catacao=Decimal("2"), fundo=Decimal("3"))  # soma = 5
        self.assertEqual(c.catacao_total, Decimal("5.00"))
        self.assertEqual(c.ajustes_regras, Decimal("-15"))

    def test_multiplas_regras_somam(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        make_regra_faixa(self.empresa, self.qualidade, 'BROCA', 0, 1, ajuste_preco=-5)
        c = self._classif(fundo=Decimal("3"), broca=Decimal("0.5"))
        self.assertEqual(c.ajustes_regras, Decimal("-15"))
        self.assertEqual(c.diferencial_total, Decimal("85"))

    def test_regra_inativa_nao_soma(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10, ativo=False)
        c = self._classif(fundo=Decimal("3"))
        self.assertEqual(c.ajustes_regras, Decimal("0"))


class CalcularDiferencialRegraProgressivaTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_progressiva_menos_aplica_1_intervalo(self):
        """Convenção: ajuste_preco positivo (magnitude), direcao carrega o sinal.
        ref=70, intervalo=5, valor=65 → 1 intervalo, direcao=MENOS → 10 * -1 = -10."""
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=10,
        )
        c = make_classificacao(self.empresa, self.item, self.qualidade, peneira_17=Decimal("65"))
        self.assertEqual(c.ajustes_regras, Decimal("-10"))
        self.assertEqual(c.diferencial_total, Decimal("90"))

    def test_progressiva_menos_aplica_2_intervalos(self):
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=10,
        )
        c = make_classificacao(self.empresa, self.item, self.qualidade, peneira_17=Decimal("60"))
        self.assertEqual(c.ajustes_regras, Decimal("-20"))

    def test_progressiva_menos_valor_acima_nao_aplica(self):
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=10,
        )
        c = make_classificacao(self.empresa, self.item, self.qualidade, peneira_17=Decimal("75"))
        self.assertEqual(c.ajustes_regras, Decimal("0"))

    def test_progressiva_mais_aplica_intervalos(self):
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MAIS', ajuste_preco=10,
        )
        c = make_classificacao(self.empresa, self.item, self.qualidade, peneira_17=Decimal("85"))
        self.assertEqual(c.ajustes_regras, Decimal("30"))  # 3 intervalos * 10
        self.assertEqual(c.diferencial_total, Decimal("130"))


class CalcularDiferencialRegraBebidaTestCase(TestCase):
    """Cobre regras do tipo BEBIDA. Atenção ao bug pré-existente descrito no topo:
    na criação, calcular_diferencial roda antes do set do M2M → bebidas vazias →
    regra BEBIDA não aplica. A factory recalcula após o set, documentando o
    comportamento pós-save que é o que o usuário vê."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        self.tipo_riado = make_tipo_cafe(self.empresa, codigo="Riado", nome="Bebida Riado")
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_bebida_rio_via_campo_legado(self):
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            bebidas_tipos=[self.tipo_rio],
        )
        self.assertEqual(c.ajustes_regras, Decimal("20"))
        self.assertEqual(c.diferencial_total, Decimal("120"))

    def test_bebida_nao_corresponde_nao_aplica(self):
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            bebidas_tipos=[self.tipo_riado],
        )
        self.assertEqual(c.ajustes_regras, Decimal("0"))

    def test_multiplas_bebidas_aplica_uma_vez(self):
        """Mesmo com 2 bebidas na classificação correspondendo à regra, aplica só 1x."""
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        tipo_rio_2 = make_tipo_cafe(self.empresa, codigo="RioBonus", nome="Rio Bonus")
        # bebida_valor da regra é exatamente "Rio" → só a primeira bate, mas o break
        # garante que mesmo se duas batessem, aplicaria só 1x.
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            bebidas_tipos=[self.tipo_rio, tipo_rio_2],
        )
        self.assertEqual(c.ajustes_regras, Decimal("20"))


class CalcularDiferencialBebidasAplicaveisFiltroTestCase(TestCase):
    """Quando regra.bebidas_aplicaveis tem itens, a regra só entra no cálculo se
    a classificação tiver pelo menos uma bebida em comum com aquele M2M."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        self.tipo_duro = make_tipo_cafe(self.empresa, codigo="Duro", nome="Bebida Dura")
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_regra_com_bebidas_aplicaveis_mas_classificacao_sem_bebida_em_comum_nao_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10,
        )
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        # Classificação com bebida 'Duro' — a regra só se aplica a 'Rio'
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            fundo=Decimal("3"),
            bebidas_tipos=[self.tipo_duro],
        )
        self.assertEqual(c.ajustes_regras, Decimal("0"))

    def test_regra_com_bebidas_aplicaveis_com_bebida_em_comum_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10,
        )
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        c = make_classificacao(
            self.empresa, self.item, self.qualidade,
            fundo=Decimal("3"),
            bebidas_tipos=[self.tipo_rio],
        )
        self.assertEqual(c.ajustes_regras, Decimal("-10"))


class CalcularDiferencialBugBebidaNoPrimeiroSaveTestCase(TestCase):
    """Congela o bug pré-existente: no primeiro save de uma Classificacao, o M2M
    bebidas_tipos ainda não pode ser lido (self.pk is None em
    calcular_diferencial), então regras BEBIDA nunca aplicam no save inicial.

    Só depois de recalcular manualmente (ou esperar um save subsequente) que
    regras BEBIDA tomam efeito.

    NÃO corrigir neste momento — documentar e corrigir em fase posterior de
    forma consciente. Se este teste quebrar, alguém corrigiu o bug — decidir
    se atualizar o teste ou reverter a correção.
    """

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        make_diferencial(self.empresa, self.qualidade, diferencial="100")
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)

    def test_primeiro_save_com_bebida_m2m_perde_o_ajuste_bebida(self):
        """BUG: criamos uma Classificação e seteamos bebidas_tipos depois do save.
        O save inicial rodou calcular_diferencial com self.pk=None, então
        ajustes_regras saiu 0. Depois de set, os campos já estão persistidos com 0
        até alguém chamar save() de novo."""
        from produto.models import ClassificacaoCafe
        classif = ClassificacaoCafe(
            empresa=self.empresa,
            item=self.item,
            qualidade=self.qualidade,
            peneira_17=Decimal("70"),
        )
        classif.save()
        # Agora seta bebidas — mas o cálculo já rodou antes
        classif.bebidas_tipos.set([self.tipo_rio])
        classif.refresh_from_db()
        # Bug: ajustes_regras ficou 0 porque o save inicial não viu bebidas
        self.assertEqual(classif.ajustes_regras, Decimal("0"))
        # Só recalcular+save manual conserta
        classif.calcular_diferencial()
        self.assertEqual(classif.ajustes_regras, Decimal("20"))
