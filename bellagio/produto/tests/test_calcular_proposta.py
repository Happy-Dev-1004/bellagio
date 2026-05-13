"""Testes de caracterização para SimulacaoPreco.calcular_proposta e
calcular_proposta_produtor.

Este é o arquivo de teste MAIS IMPORTANTE desta iteração: a regra de negócio do
usuário é "simulação NÃO pode quebrar". Qualquer mudança futura que altere os
valores calculados aqui deve ser intencional e explícita.

Fórmula (lado Padrão Bellagio):
    diferencial_aplicado = diferencial_base + Σ(ajustes_das_regras)
    resultado1          = bolsa_valor - diferencial_aplicado
    resultado2          = resultado1 * taxa_manual
    proposta            = resultado2 * dolar_valor

Fórmula (lado Produtor): mesma, usando os campos *_produtor.
"""
from decimal import Decimal

from django.test import TestCase

from produto.models import SimulacaoPreco
from produto.tests.factories import (
    make_classificacao,
    make_diferencial,
    make_empresa,
    make_entrada_e_item,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
    make_simulacao,
    make_tipo_cafe,
)


def _q(v):
    """Quantize para 6 casas decimais — mesma precisão do DecimalField proposta."""
    return Decimal(v).quantize(Decimal("0.000001"))


class CalcularPropostaPadraoSemRegrasTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)

    def test_sem_diferencial_proposta_igual_bolsa_taxa_dolar(self):
        """diferencial_base=0, ajustes=0 → proposta = bolsa * taxa * dolar."""
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # proposta = 350 * 1.3228 * 5.5 = 2546.39
        self.assertEqual(sim.diferencial_aplicado, Decimal("0"))
        self.assertEqual(sim.resultado1, Decimal("350"))
        self.assertEqual(sim.resultado2, Decimal("462.98"))
        self.assertEqual(sim.proposta, Decimal("2546.39"))

    def test_com_diferencial_base_sem_regras(self):
        """diferencial_base=150, ajustes=0 → proposta = (350-150)*1.3228*5.5."""
        make_diferencial(self.empresa, self.qualidade, diferencial="150")
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # proposta = (350 - 150) * 1.3228 * 5.5 = 200 * 7.2754 = 1455.08
        self.assertEqual(sim.diferencial_aplicado, Decimal("150"))
        self.assertEqual(sim.resultado1, Decimal("200"))
        self.assertEqual(sim.resultado2, Decimal("264.56"))
        self.assertEqual(sim.proposta, Decimal("1455.08"))

    def test_sem_qualidade_cafe_nao_faz_nada(self):
        """Se qualidade_cafe não está set (e nem classificacao_cafe), o clean()
        do model lança ValidationError — mas se forçarmos a ausência no calcular,
        ele apenas retorna sem mexer em nada."""
        sim = SimulacaoPreco(
            empresa=self.empresa,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # Não salvo — só chamando calcular_proposta diretamente:
        sim.calcular_proposta()
        # diferencial_aplicado não foi tocado (segue default do DecimalField = 0)
        self.assertEqual(sim.diferencial_aplicado, Decimal("0"))


class CalcularPropostaPadraoComRegrasTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_regra_faixa_fundo_aplica(self):
        """Regra FUNDO 2-4 ajuste=-10 aplica → diferencial_aplicado = 100 + (-10) = 90.
        proposta = (350 - 90) * 1.3228 * 5.5."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
            fundo=Decimal("3"),
        )
        self.assertEqual(sim.diferencial_aplicado, Decimal("90"))
        self.assertEqual(sim.resultado1, Decimal("260"))
        # 260 * 1.3228 = 343.928 / * 5.5 = 1891.604
        self.assertEqual(sim.resultado2, Decimal("343.928"))
        self.assertEqual(sim.proposta, Decimal("1891.604"))

    def test_regra_faixa_fora_nao_aplica(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("1"),  # fora da faixa
        )
        # ajustes=0 → diferencial_aplicado=100
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))

    def test_multiplas_regras_somam(self):
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        make_regra_faixa(self.empresa, self.qualidade, 'BROCA', 0, 1, ajuste_preco=-5)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("3"),
            broca=Decimal("0.5"),
        )
        self.assertEqual(sim.diferencial_aplicado, Decimal("85"))  # 100 + (-10) + (-5)

    def test_regra_progressiva_peneira_menos(self):
        """ref=70, intervalo=5, ajuste=10, direcao=MENOS; peneira=65 → 1 intervalo → -10."""
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5, direcao='MENOS', ajuste_preco=10,
        )
        sim = make_simulacao(
            self.empresa, self.qualidade,
            peneira_17=Decimal("65"),
        )
        self.assertEqual(sim.diferencial_aplicado, Decimal("90"))  # 100 + (-10)

    def test_regra_bebida_aplica_via_m2m(self):
        """Regra BEBIDA com bebida_valor='Rio' e simulação com bebidas_tipos=[Rio] → aplica."""
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bebidas_tipos=[tipo_rio],
        )
        self.assertEqual(sim.diferencial_aplicado, Decimal("120"))  # 100 + 20

    def test_regra_inativa_nao_aplica(self):
        make_regra_faixa(
            self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10, ativo=False,
        )
        sim = make_simulacao(self.empresa, self.qualidade, fundo=Decimal("3"))
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))

    def test_regra_com_bebidas_aplicaveis_filtra_fora(self):
        """Regra tem bebidas_aplicaveis=[Rio], simulação tem bebidas_tipos=[Duro] → não aplica."""
        regra = make_regra_faixa(
            self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10,
        )
        tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        tipo_duro = make_tipo_cafe(self.empresa, codigo="Duro", nome="Bebida Dura")
        regra.bebidas_aplicaveis.set([tipo_rio])
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("3"),
            bebidas_tipos=[tipo_duro],
        )
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))  # regra filtrada fora


class CalcularPropostaProdutorTestCase(TestCase):
    """O lado Produtor usa atributos *_produtor e bebidas_tipos_produtor."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_produtor_sem_regras_usa_so_diferencial_base(self):
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        # proposta_produtor = (350 - 100) * 1.3228 * 5.5 = 250 * 7.2754 = 1818.85
        self.assertEqual(sim.proposta_produtor, Decimal("1818.85"))

    def test_produtor_regra_fundo_usa_fundo_produtor(self):
        """Quando a regra é FUNDO, o lado produtor deve usar fundo_produtor, não fundo."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("1"),            # fora da faixa no lado Padrão
            fundo_produtor=Decimal("3"),   # dentro da faixa no lado Produtor
        )
        # Lado padrão: regra NÃO aplica → diferencial_aplicado=100
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))
        # Lado produtor: regra APLICA → diferencial_total=90 → r1=260 → r2=343.928 → p=1891.604
        self.assertEqual(sim.proposta_produtor, Decimal("1891.604"))
        # Padrão: r1=250 → r2=330.7 → p=1818.85
        self.assertEqual(sim.proposta, Decimal("1818.85"))

    def test_produtor_com_bebidas_diferentes_do_padrao(self):
        """bebidas_tipos (padrão) vazia, bebidas_tipos_produtor tem Rio e regra BEBIDA=Rio."""
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor="Rio", ajuste_preco=20)
        tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bebidas_tipos_produtor=[tipo_rio],  # só o produtor tem Rio
        )
        # Padrão: sem Rio → regra BEBIDA não aplica → diferencial_aplicado=100
        # Produtor: com Rio → regra aplica → diferencial_total=120
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))
        # proposta_produtor = (350 - 120) * 1.3228 * 5.5 = 230 * 7.2754 = 1673.342
        self.assertEqual(sim.proposta_produtor, Decimal("1673.342"))


class CalcularPropostaComClassificacaoTestCase(TestCase):
    """Testa o fluxo em que a simulação é criada via classificacao_cafe (não
    qualidade_cafe direta). O save() do model copia a qualidade da classificação
    para qualidade_cafe se estiver vazia."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.entrada, self.item = make_entrada_e_item(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")

    def test_simulacao_herda_qualidade_da_classificacao(self):
        classif = make_classificacao(
            self.empresa, self.item, self.qualidade,
            fundo=Decimal("3"),
        )
        sim = SimulacaoPreco(
            empresa=self.empresa,
            classificacao_cafe=classif,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        sim.save()
        # Save copia qualidade_cafe = classif.qualidade
        self.assertEqual(sim.qualidade_cafe_id, self.qualidade.id)
        # Sem regras → diferencial_aplicado = 100
        self.assertEqual(sim.diferencial_aplicado, Decimal("100"))


class CalcularPropostaModoFixoTestCase(TestCase):
    """Modo fixo (`usar_base_saca_fixa=True`): a proposta usa valor_base_saca da
    QualidadeCafe somado aos ajustes das regras. Bolsa/dólar/taxa são IGNORADOS.

    Tests usam valor_percentual=0 para evitar variação por horário do pregão
    (aplicar_logica_horario_pregao consulta timezone.localtime()).
    """

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        # Configura modo fixo: valor_base_saca=1400, sem percentual de pregão.
        make_diferencial(
            self.empresa, self.qualidade,
            diferencial="0",
            usar_base_saca_fixa=True,
            valor_base_saca=Decimal("1400"),
            valor_percentual=Decimal("0"),
        )

    def test_modo_fixo_ignora_bolsa_e_usa_valor_base_saca(self):
        """Caso real reportado: B3B com valor_base_saca=1400 deve dar proposta=1400,
        não ~8900 (que seria bolsa*taxa*dolar)."""
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("1640"),
            dolar_valor=Decimal("5.4"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(sim.proposta, Decimal("1400"))
        self.assertEqual(sim.proposta_produtor, Decimal("1400"))
        # Campos do cálculo dinâmico zerados (não fazem sentido em modo fixo).
        self.assertEqual(sim.diferencial_aplicado, Decimal("0"))
        self.assertEqual(sim.resultado1, Decimal("0"))
        self.assertEqual(sim.resultado2, Decimal("0"))

    def test_modo_fixo_soma_ajustes_de_regras(self):
        """Regras FAIXA/PROGRESSIVA/BEBIDA continuam aplicando sobre o valor fixo
        (consistente com o JS: proposta = valorBaseSaca + ajustesTotais)."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-30)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("3"),
            fundo_produtor=Decimal("3"),
        )
        self.assertEqual(sim.proposta, Decimal("1370"))           # 1400 + (-30)
        self.assertEqual(sim.proposta_produtor, Decimal("1370"))

    def test_modo_fixo_lados_independentes(self):
        """Padrão e produtor podem aplicar regras diferentes (ex.: fundos distintos)."""
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-30)
        sim = make_simulacao(
            self.empresa, self.qualidade,
            fundo=Decimal("1"),            # fora da faixa
            fundo_produtor=Decimal("3"),   # dentro da faixa
        )
        self.assertEqual(sim.proposta, Decimal("1400"))
        self.assertEqual(sim.proposta_produtor, Decimal("1370"))

    def test_modo_fixo_desligado_volta_para_dinamico(self):
        """Se `usar_base_saca_fixa=False`, mesmo com valor_base_saca preenchido,
        cai no cálculo dinâmico (bolsa - diferencial) * taxa * dolar."""
        self.qualidade.usar_base_saca_fixa = False
        self.qualidade.save(update_fields=['usar_base_saca_fixa'])
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(sim.proposta, Decimal("2546.39"))   # 350 * 1.3228 * 5.5
        self.assertEqual(sim.resultado1, Decimal("350"))

    def test_modo_fixo_sem_valor_base_saca_cai_para_dinamico(self):
        """Defesa: checkbox marcado mas valor_base_saca=None → fórmula dinâmica.
        (O form valida isso, mas o model não pode quebrar se chegar inconsistente.)"""
        self.qualidade.valor_base_saca = None
        self.qualidade.save(update_fields=['valor_base_saca'])
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal("350"),
            dolar_valor=Decimal("5.5"),
            taxa_manual=Decimal("1.3228"),
        )
        self.assertEqual(sim.proposta, Decimal("2546.39"))


class CalcularPropostaCatacaoTotalTestCase(TestCase):
    """Garante que catacao_total é recomputado no save() da simulação e usado pelas regras."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial="100")
        make_regra_faixa(self.empresa, self.qualidade, 'CATACAO_TOTAL', 4, 6, ajuste_preco=-15)

    def test_catacao_total_calculado_e_aplica_regra(self):
        sim = make_simulacao(
            self.empresa, self.qualidade,
            catacao=Decimal("2"),
            fundo=Decimal("3"),  # catacao_total = 5
        )
        self.assertEqual(sim.catacao_total, Decimal("5.00"))
        self.assertEqual(sim.diferencial_aplicado, Decimal("85"))  # 100 + (-15)

    def test_catacao_total_produtor_calculado_independente(self):
        sim = make_simulacao(
            self.empresa, self.qualidade,
            catacao=Decimal("1"), fundo=Decimal("1"),  # padrão: catacao_total=2 → fora
            catacao_produtor=Decimal("2"), fundo_produtor=Decimal("3"),  # produtor: 5 → dentro
        )
        self.assertEqual(sim.catacao_total, Decimal("2.00"))
        self.assertEqual(sim.catacao_total_produtor, Decimal("5.00"))
        # Padrão: sem regra aplicando → diferencial_aplicado=100 → proposta (350-100)*1.3228*5.5=1818.85
        self.assertEqual(sim.proposta, Decimal("1818.85"))
        # Produtor: regra aplica → diferencial=85 → (350-85)*1.3228 = 350.542 → *5.5 = 1927.981
        self.assertEqual(sim.proposta_produtor, Decimal("1927.981"))
