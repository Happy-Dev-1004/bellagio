"""Testes unitários do produto.services.regras.aplicar_regras_qualidade.

Estes testes são INDEPENDENTES dos testes de ClassificacaoCafe/SimulacaoPreco —
exercitam o serviço diretamente para garantir que ele se comporta conforme
contrato antes que qualquer call-site seja migrado para usá-lo.

A suite de caracterização (test_calcular_diferencial, test_calcular_proposta,
test_calcular_preco_lote, test_serializer_preco) é que garante a PARIDADE
depois que os call-sites forem migrados.
"""
from decimal import Decimal

from django.test import TestCase

from produto.services.regras import aplicar_regras_qualidade
from produto.tests.factories import (
    make_diferencial,
    make_empresa,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
    make_tipo_cafe,
)


class AplicarRegrasSemQualidadeTestCase(TestCase):
    def test_qualidade_none_retorna_zeros(self):
        base, ajustes = aplicar_regras_qualidade(None, peneira_17=Decimal("70"))
        self.assertEqual(base, Decimal("0"))
        self.assertEqual(ajustes, Decimal("0"))


class AplicarRegrasDiferencialBaseTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)

    def test_sem_diferencial_cadastrado_retorna_zero(self):
        base, ajustes = aplicar_regras_qualidade(self.qualidade)
        self.assertEqual(base, Decimal("0"))
        self.assertEqual(ajustes, Decimal("0"))

    def test_com_diferencial_ativo_retorna_valor(self):
        make_diferencial(self.empresa, self.qualidade, diferencial="150")
        base, ajustes = aplicar_regras_qualidade(self.qualidade)
        self.assertEqual(base, Decimal("150.0000"))

    # Testes do flag `ativo` em Diferencial e do kwarg `filtrar_diferencial_ativo`
    # foram removidos na Fase 4: o Diferencial virou campo direto em QualidadeCafe,
    # e a distinção entre "ativo/inativo" só existe agora no nível da QualidadeCafe.


class AplicarRegrasFaixaTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_peneira_dentro_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'PENEIRA', 60, 70, ajuste_preco=-5)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, peneira_17=Decimal("65"))
        self.assertEqual(ajustes, Decimal("-5"))

    def test_peneira_fora_nao_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'PENEIRA', 60, 70, ajuste_preco=-5)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, peneira_17=Decimal("75"))
        self.assertEqual(ajustes, Decimal("0"))

    def test_peneira_none_nao_aplica(self):
        """Se peneira_17 não foi passado, regra PENEIRA não dispara."""
        make_regra_faixa(self.empresa, self.qualidade, 'PENEIRA', 60, 70, ajuste_preco=-5)
        _, ajustes = aplicar_regras_qualidade(self.qualidade)  # sem peneira_17
        self.assertEqual(ajustes, Decimal("0"))

    def test_catacao_total_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'CATACAO_TOTAL', 4, 6, ajuste_preco=-15)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, catacao_total=Decimal("5"))
        self.assertEqual(ajustes, Decimal("-15"))

    def test_multiplas_regras_somam(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        make_regra_faixa(self.empresa, self.qualidade, 'BROCA', 0, 1, ajuste_preco=-5)
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, fundo=Decimal("3"), broca=Decimal("0.5"),
        )
        self.assertEqual(ajustes, Decimal("-15"))

    def test_regra_inativa_nao_soma(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10, ativo=False)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, fundo=Decimal("3"))
        self.assertEqual(ajustes, Decimal("0"))


class AplicarRegrasProgressivaTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)

    def test_progressiva_menos_1_intervalo(self):
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=10,
        )
        _, ajustes = aplicar_regras_qualidade(self.qualidade, peneira_17=Decimal("65"))
        self.assertEqual(ajustes, Decimal("-10"))

    def test_progressiva_mais_3_intervalos(self):
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MAIS', ajuste_preco=10,
        )
        _, ajustes = aplicar_regras_qualidade(self.qualidade, peneira_17=Decimal("85"))
        self.assertEqual(ajustes, Decimal("30"))


class AplicarRegrasBebidaTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_bebida_codigo_bate_aplica(self):
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, bebidas_codigos=["Rio"])
        self.assertEqual(ajustes, Decimal("20"))

    def test_bebida_codigo_nao_bate_nao_aplica(self):
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        _, ajustes = aplicar_regras_qualidade(self.qualidade, bebidas_codigos=["Duro"])
        self.assertEqual(ajustes, Decimal("0"))

    def test_bebida_sem_bebidas_codigos_nao_aplica(self):
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        _, ajustes = aplicar_regras_qualidade(self.qualidade)
        self.assertEqual(ajustes, Decimal("0"))

    def test_bebida_multiplos_codigos_aplica_uma_vez(self):
        """Preserva o break após a primeira bebida bater."""
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, bebidas_codigos=["Rio", "Rio", "Rio"]
        )
        self.assertEqual(ajustes, Decimal("20"))


class AplicarRegrasBebidasAplicaveisFiltroTestCase(TestCase):
    """O parâmetro respeitar_bebidas_aplicaveis controla se regras que têm o
    M2M preenchido são filtradas pela classificação. Produto usa True, api usa False."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Rio")
        self.tipo_duro = make_tipo_cafe(self.empresa, codigo="Duro", nome="Duro")

    def test_true_filtra_regra_fora_do_escopo(self):
        regra = make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        # Classificação tem Duro — regra só aplica a Rio
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, fundo=Decimal("3"), bebidas_codigos=["Duro"],
            respeitar_bebidas_aplicaveis=True,
        )
        self.assertEqual(ajustes, Decimal("0"))

    def test_true_aplica_quando_bebida_em_comum(self):
        regra = make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, fundo=Decimal("3"), bebidas_codigos=["Rio"],
            respeitar_bebidas_aplicaveis=True,
        )
        self.assertEqual(ajustes, Decimal("-10"))

    def test_false_ignora_filtro_e_sempre_aplica(self):
        """Comportamento da api/views.calcular_preco_lote."""
        regra = make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, fundo=Decimal("3"), bebidas_codigos=["Duro"],
            respeitar_bebidas_aplicaveis=False,
        )
        # Ignorou o filtro → regra aplica mesmo com bebida fora
        self.assertEqual(ajustes, Decimal("-10"))

    def test_false_aplica_sem_bebidas_codigos(self):
        """api/views não passa bebidas_codigos quando a classificação não tem
        JSONField — regra ainda deve aplicar."""
        regra = make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        regra.bebidas_aplicaveis.set([self.tipo_rio])
        _, ajustes = aplicar_regras_qualidade(
            self.qualidade, fundo=Decimal("3"),
            respeitar_bebidas_aplicaveis=False,
        )
        self.assertEqual(ajustes, Decimal("-10"))
