"""Testes de caracterização para RegraPrecoQualidade.aplica_regra e
calcular_ajuste_progressivo.

Congela o comportamento ATUAL (incluindo bugs pré-existentes). Qualquer mudança
futura que altere estes outputs precisa ser avaliada conscientemente.
"""
from decimal import Decimal

from django.test import TestCase

from produto.models import RegraPrecoQualidade
from produto.tests.factories import (
    make_empresa,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
)


class AplicaRegraFaixaTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.qualidade = make_qualidade(cls.empresa)

    def test_valor_dentro_da_faixa_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertTrue(regra.aplica_regra(Decimal("3")))

    def test_valor_no_limite_minimo_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertTrue(regra.aplica_regra(Decimal("2")))

    def test_valor_no_limite_maximo_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertTrue(regra.aplica_regra(Decimal("4")))

    def test_valor_abaixo_da_faixa_nao_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertFalse(regra.aplica_regra(Decimal("1.99")))

    def test_valor_acima_da_faixa_nao_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertFalse(regra.aplica_regra(Decimal("4.01")))

    def test_valor_none_nao_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
        )
        self.assertFalse(regra.aplica_regra(None))

    def test_regra_inativa_nao_aplica(self):
        regra = make_regra_faixa(
            self.empresa, self.qualidade,
            tipo_regra='FUNDO', valor_minimo=2, valor_maximo=4, ajuste_preco=-10,
            ativo=False,
        )
        self.assertFalse(regra.aplica_regra(Decimal("3")))


class AplicaRegraBebidaTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.qualidade = make_qualidade(cls.empresa)

    def test_bebida_legado_presente_na_lista_aplica(self):
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertTrue(regra.aplica_regra(None, ["Rio"]))

    def test_bebida_legado_presente_em_multiplas_aplica(self):
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertTrue(regra.aplica_regra(None, ["Riado", "Rio"]))

    def test_bebida_legado_ausente_nao_aplica(self):
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertFalse(regra.aplica_regra(None, ["Riado"]))

    def test_bebida_sem_lista_nao_aplica(self):
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertFalse(regra.aplica_regra(None, None))

    def test_bebida_lista_vazia_nao_aplica(self):
        """Comportamento atual: lista vazia é truthy-False → não aplica."""
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertFalse(regra.aplica_regra(None, []))

    def test_bebida_string_em_vez_de_lista_nao_aplica(self):
        """Comportamento atual: aplica_regra exige lista; string bruta é rejeitada."""
        regra = make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        self.assertFalse(regra.aplica_regra(None, "Rio"))

    def test_bebida_regra_inativa_nao_aplica(self):
        regra = make_regra_bebida(
            self.empresa, self.qualidade,
            bebida_valor="Rio", ajuste_preco=20, ativo=False,
        )
        self.assertFalse(regra.aplica_regra(None, ["Rio"]))


class AplicaRegraProgressivaTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.qualidade = make_qualidade(cls.empresa)

    def test_progressiva_com_valor_aplica(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertTrue(regra.aplica_regra(Decimal("65")))
        self.assertTrue(regra.aplica_regra(Decimal("90")))  # aplica_regra retorna True qualquer valor != None

    def test_progressiva_com_none_nao_aplica(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertFalse(regra.aplica_regra(None))


class CalcularAjusteProgressivoTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.qualidade = make_qualidade(cls.empresa)

    def test_menos_1_intervalo_completo(self):
        # "A cada 5% a menos de 70% tirar R$ 10" / valor=65 → 1 intervalo → -10
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("65")), Decimal("10"))
        # ATENÇÃO: o código multiplica ajuste_preco (-10) * multiplicador (-1) = +10.
        # Isto é uma SURPRESA: regra "tirar R$10 a cada 5% menos" com ajuste_preco negativo
        # acaba SOMANDO. Congelando comportamento atual — possível bug pré-existente.

    def test_menos_2_intervalos_completos(self):
        # valor=60, ref=70, intervalo=5, direcao=MENOS, ajuste_preco=-10
        # diferenca = 60-70 = -10, abs=10, intervalos=2, multiplicador = -2
        # resultado = -10 * -2 = +20 (mesmo "bug" acima)
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("60")), Decimal("20"))

    def test_menos_valor_acima_da_referencia_retorna_zero(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("75")), Decimal("0"))

    def test_menos_valor_igual_referencia_retorna_zero(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("70")), Decimal("0"))

    def test_menos_diferenca_menor_que_intervalo_retorna_zero(self):
        # ref=70, intervalo=5, valor=67 → diferenca=-3, abs=3 < 5 → 0 intervalos
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("67")), Decimal("0"))

    def test_mais_1_intervalo_completo(self):
        # "A cada 5% a MAIS de 70% somar R$ 10" / valor=75 → 1 intervalo → +10
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MAIS', ajuste_preco=10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("75")), Decimal("10"))

    def test_mais_3_intervalos_completos(self):
        # valor=85, ref=70, intervalo=5, direcao=MAIS → 3 intervalos → +30
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MAIS', ajuste_preco=10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("85")), Decimal("30"))

    def test_mais_valor_abaixo_da_referencia_retorna_zero(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MAIS', ajuste_preco=10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("65")), Decimal("0"))

    def test_valor_none_retorna_zero(self):
        regra = make_regra_progressiva(
            self.empresa, self.qualidade,
            tipo_regra='PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=-10,
        )
        self.assertEqual(regra.calcular_ajuste_progressivo(None), Decimal("0"))

    def test_nao_progressiva_retorna_zero(self):
        regra = RegraPrecoQualidade(
            empresa=self.empresa,
            qualidade=self.qualidade,
            modo='FAIXA',
            campo_classificacao='FUNDO',
            valor_minimo=Decimal("2"),
            valor_maximo=Decimal("4"),
            ajuste_preco=Decimal("-10"),
            descricao="Regra faixa fingindo chamar ajuste progressivo",
        )
        # Não salva — método não exige persistência
        self.assertEqual(regra.calcular_ajuste_progressivo(Decimal("3")), Decimal("0"))
