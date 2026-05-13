"""Testes unit do service `produto.services.simulacao.simular_preco`.

Garante paridade com `SimulacaoPreco._aplicar_modo_calculo`. Este service é a
fonte única de verdade do cálculo Python e protege contra drift entre admin e
a tela do produtor.
"""
from decimal import Decimal
from datetime import time
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from produto.services.simulacao import simular_preco
from produto.tests.factories import (
    make_diferencial,
    make_empresa,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
    make_tipo_cafe,
)


class SimularPrecoModoDinamicoTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)

    def test_modo_dinamico_sem_diferencial_e_sem_regras(self):
        """bolsa=350, dolar=5.5, taxa=1.3228, sem diferencial → proposta = bolsa*taxa*dolar."""
        resultado = simular_preco(
            self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # 350 * 1.3228 * 5.5 = 2546.39
        self.assertEqual(resultado['modo_calculo'], 'dinamico')
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("0"))
        self.assertEqual(resultado['resultado1'], Decimal("350"))
        self.assertEqual(resultado['resultado2'], Decimal("462.98"))
        self.assertEqual(resultado['proposta'], Decimal("2546.39"))
        self.assertFalse(resultado['fora_pregao'])

    def test_modo_dinamico_com_diferencial_base(self):
        """diferencial=150 → r1 = 350 - 150 = 200 → r2 = 264.56 → proposta = 1455.08."""
        make_diferencial(self.empresa, self.qualidade, diferencial="150")
        resultado = simular_preco(
            self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("150"))
        self.assertEqual(resultado['resultado1'], Decimal("200"))
        self.assertEqual(resultado['resultado2'], Decimal("264.56"))
        self.assertEqual(resultado['proposta'], Decimal("1455.08"))

    def test_taxa_manual_default_e_1_3228(self):
        """Sem passar taxa_manual deve usar TAXA_MANUAL_PADRAO = 1.3228."""
        make_diferencial(self.empresa, self.qualidade, diferencial="150")
        resultado_default = simular_preco(
            self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
        )
        resultado_explicito = simular_preco(
            self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(resultado_default['proposta'], resultado_explicito['proposta'])


class SimularPrecoComRegrasTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_regra_faixa_aplica_ajuste(self):
        """FAIXA(FUNDO 2-4, ajuste -10) com fundo=3 → ajustes=-10 → diferencial=90."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        resultado = simular_preco(
            self.qualidade,
            fundo=Decimal("3"),
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(resultado['ajustes_regras'], Decimal("-10"))
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("90"))
        self.assertEqual(resultado['resultado1'], Decimal("260"))
        self.assertEqual(resultado['resultado2'], Decimal("343.928"))
        self.assertEqual(resultado['proposta'], Decimal("1891.604"))

    def test_regra_progressiva_aplica_multiplicador(self):
        """PROGRESSIVA(PENEIRA, ref=70, intervalo=5, MENOS, ajuste=10), peneira=60
        → 2 intervalos completos → ajuste = -20."""
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5,
            direcao='MENOS', ajuste_preco=10,
        )
        resultado = simular_preco(
            self.qualidade,
            peneira_17=Decimal("60"),
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(resultado['ajustes_regras'], Decimal("-20"))
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("80"))

    def test_regra_bebida_aplica_uma_unica_vez(self):
        """Regra BEBIDA com [Rio] e duas bebidas batendo (Rio+Riado mas só Rio na regra)
        soma o ajuste apenas uma vez."""
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        # Cria também o tipo Riado para podermos passar duas bebidas
        make_tipo_cafe(self.empresa, codigo="Riado", nome="Bebida Riada")
        resultado = simular_preco(
            self.qualidade,
            bebidas_codigos=["Rio", "Riado"],
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # +20 uma única vez (não duas) → diferencial = 100 + 20 = 120
        self.assertEqual(resultado['ajustes_regras'], Decimal("20"))
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("120"))


class SimularPrecoModoFixoTestCase(TestCase):
    """Modo fixo: bolsa/dólar/taxa são ignorados; proposta = valor_base_saca + ajustes,
    com aplicação de horário de pregão sobre o valor base."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(
            self.empresa, self.qualidade,
            diferencial="0",
            usar_base_saca_fixa=True,
            valor_base_saca=Decimal("1400"),
            valor_percentual=Decimal("0"),
        )

    def test_modo_fixo_ignora_bolsa_e_dolar(self):
        resultado = simular_preco(
            self.qualidade,
            bolsa_valor=Decimal("9999"),  # ignorado
            dolar_valor=Decimal("9999"),  # ignorado
            taxa_manual=Decimal("9999"),  # ignorado
        )
        self.assertEqual(resultado['modo_calculo'], 'fixo')
        self.assertEqual(resultado['proposta'], Decimal("1400"))
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("0"))
        self.assertEqual(resultado['resultado1'], Decimal("0"))
        self.assertEqual(resultado['resultado2'], Decimal("0"))

    def test_modo_fixo_aplica_pregao_em_fim_de_semana(self):
        """valor_percentual=10% aplicado em dia/hora de fim de semana → bruto = 1400 * 1.10."""
        self.qualidade.valor_percentual = Decimal("10")
        self.qualidade.hora_abertura_pregao = time(9, 0)
        self.qualidade.hora_fechamento_pregao = time(17, 0)
        self.qualidade.save()

        # Mocka timezone.localtime para retornar um sábado às 12:00
        from datetime import datetime
        from zoneinfo import ZoneInfo
        sabado = datetime(2026, 5, 9, 12, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with patch('produto.services.pricing.timezone.localtime', return_value=sabado):
            resultado = simular_preco(self.qualidade)

        # 1400 + 1400 * 0.10 = 1540
        self.assertEqual(resultado['proposta'], Decimal("1540.00"))
        self.assertTrue(resultado['fora_pregao'])

    def test_modo_fixo_soma_ajustes_de_regras(self):
        """Modo fixo aplica regras sobre o valor fixo: proposta = bruto + ajustes."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-30)
        resultado = simular_preco(
            self.qualidade,
            fundo=Decimal("3"),
        )
        self.assertEqual(resultado['ajustes_regras'], Decimal("-30"))
        self.assertEqual(resultado['proposta'], Decimal("1370"))


class SimularPrecoQualidadeNoneTestCase(TestCase):
    def test_qualidade_none_retorna_dict_zerado(self):
        resultado = simular_preco(
            None,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
        )
        self.assertEqual(resultado['proposta'], Decimal("0"))
        self.assertEqual(resultado['diferencial_aplicado'], Decimal("0"))
        self.assertEqual(resultado['ajustes_regras'], Decimal("0"))
        self.assertEqual(resultado['modo_calculo'], 'indefinido')


class SimularPrecoParidadeComSimulacaoPrecoTestCase(TestCase):
    """Garante que `simular_preco(...)` produz EXATAMENTE o mesmo resultado que
    `SimulacaoPreco.calcular_proposta()` para os mesmos inputs.

    Esta é a salvaguarda contra drift admin↔produtor.
    """

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5,
            direcao='MENOS', ajuste_preco=10,
        )

    def test_paridade_modo_dinamico(self):
        from produto.tests.factories import make_simulacao
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
            peneira_17=Decimal("65"),
            fundo=Decimal("3"),
            peneira_17_produtor=Decimal("65"),
            fundo_produtor=Decimal("3"),
        )
        resultado = simular_preco(
            self.qualidade,
            peneira_17=Decimal("65"),
            catacao=Decimal("2"),
            fundo=Decimal("3"),
            broca=Decimal("0.5"),
            impureza=Decimal("0"),
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(resultado['proposta'], sim.proposta)
        self.assertEqual(resultado['proposta'], sim.proposta_produtor)
        self.assertEqual(resultado['diferencial_aplicado'], sim.diferencial_aplicado)
        self.assertEqual(resultado['resultado1'], sim.resultado1)
        self.assertEqual(resultado['resultado2'], sim.resultado2)
