"""Teste de PARIDADE entre o simulador admin e o do produtor.

Salvaguarda crítica: garante que para os mesmos inputs, ambos os fluxos
produzem o MESMO valor (Decimal exato). Sem este teste, qualquer alteração
isolada em um dos dois lados pode introduzir drift silencioso.

Casos cobertos:
  - simular_preco(...) == SimulacaoPreco.calcular_proposta() para inputs idênticos
  - endpoint AJAX do produtor == SimulacaoPreco salva via /salvar/ (mesma instância)
  - simetria: lados padrão e produtor com mesmos inputs → mesmo número
"""
import json
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.models import Cliente
from produto.models import (
    CotacaoBolsa,
    CotacaoDolar,
    EntradaCafe,
    ItemEntradaCafe,
    SimulacaoPreco,
)
from produto.services import simular_preco
from produto.tests.factories import (
    make_armazem,
    make_diferencial,
    make_empresa,
    make_qualidade,
    make_regra_bebida,
    make_regra_faixa,
    make_regra_progressiva,
    make_simulacao,
    make_tipo_cafe,
)
from usuarios.models import PerfilUsuario


class ParidadeServiceVsSimulacaoPrecoTestCase(TestCase):
    """`simular_preco(...)` deve produzir EXATAMENTE o mesmo número que
    `SimulacaoPreco.calcular_proposta()` para inputs idênticos."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial='100')
        # Combinação de regras que cobrem os 3 modos
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        make_regra_progressiva(
            self.empresa, self.qualidade, 'PENEIRA',
            valor_referencia=70, intervalo_progressivo=5,
            direcao='MENOS', ajuste_preco=10,
        )
        make_regra_bebida(self.empresa, self.qualidade, bebida_valor='Rio', ajuste_preco=20)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo='Rio', nome='Bebida Rio')

    def test_paridade_modo_dinamico_com_3_regras(self):
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal('350'),
            dolar_valor=Decimal('5.5'),
            taxa_manual=Decimal('1.3228'),
            peneira_17=Decimal('65'),
            catacao=Decimal('2'),
            fundo=Decimal('3'),
            broca=Decimal('0.5'),
            impureza=Decimal('0'),
            peneira_17_produtor=Decimal('65'),
            catacao_produtor=Decimal('2'),
            fundo_produtor=Decimal('3'),
            broca_produtor=Decimal('0.5'),
            impureza_produtor=Decimal('0'),
            bebidas_tipos=[self.tipo_rio],
            bebidas_tipos_produtor=[self.tipo_rio],
        )
        resultado = simular_preco(
            self.qualidade,
            peneira_17=Decimal('65'),
            catacao=Decimal('2'),
            fundo=Decimal('3'),
            broca=Decimal('0.5'),
            impureza=Decimal('0'),
            bebidas_codigos=['Rio'],
            bolsa_valor=Decimal('350'),
            dolar_valor=Decimal('5.5'),
            taxa_manual=Decimal('1.3228'),
        )
        # Decimal igualdade — proteção contra qualquer drift de fórmula
        self.assertEqual(resultado['proposta'], sim.proposta)
        self.assertEqual(resultado['proposta'], sim.proposta_produtor)
        self.assertEqual(resultado['diferencial_aplicado'], sim.diferencial_aplicado)
        self.assertEqual(resultado['resultado1'], sim.resultado1)
        self.assertEqual(resultado['resultado2'], sim.resultado2)

    def test_paridade_simetria_lados(self):
        """Mesmos inputs nos dois lados → proposta == proposta_produtor."""
        sim = make_simulacao(
            self.empresa, self.qualidade,
            bolsa_valor=Decimal('350'),
            dolar_valor=Decimal('5.5'),
            taxa_manual=Decimal('1.3228'),
            peneira_17=Decimal('70'), peneira_17_produtor=Decimal('70'),
            catacao=Decimal('2'), catacao_produtor=Decimal('2'),
            fundo=Decimal('3'), fundo_produtor=Decimal('3'),
            broca=Decimal('0.5'), broca_produtor=Decimal('0.5'),
            impureza=Decimal('0'), impureza_produtor=Decimal('0'),
        )
        self.assertEqual(sim.proposta, sim.proposta_produtor)


class ParidadeEndpointVsSimulacaoPrecoTestCase(TestCase):
    """O endpoint AJAX do produtor deve produzir o MESMO número que uma
    SimulacaoPreco persistida via /salvar/ — ambos passam pelo mesmo service."""

    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial='100')
        # Padrões da qualidade (lado padrão)
        self.qualidade.peneira_17_padrao = Decimal('70')
        self.qualidade.catacao_padrao = Decimal('2')
        self.qualidade.fundo_padrao = Decimal('3')
        self.qualidade.broca_padrao = Decimal('0.5')
        self.qualidade.impureza_padrao = Decimal('0')
        self.qualidade.save()
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)

        user = User.objects.create_user(username='prod-paridade', password='pwd')
        grupo, _ = Group.objects.get_or_create(name='Clientes / Produtor de Café')
        user.groups.add(grupo)
        perfil = PerfilUsuario.objects.get(user=user)
        perfil.empresa = self.empresa
        perfil.save(update_fields=['empresa'])
        self.cliente = Cliente.objects.create(
            empresa=self.empresa, tipo_pessoa='F',
            nome_completo='Produtor Paridade', usuario=user,
        )
        armazem = make_armazem(self.empresa, nome='Arm Paridade')
        entrada = EntradaCafe.objects.create(
            empresa=self.empresa, produtor=self.cliente,
            armazem=armazem, data_entrada=date.today(),
        )
        self.lote = ItemEntradaCafe.objects.create(
            empresa=self.empresa, entrada=entrada, codigo_lote='PAR-1',
            quantidade_sacas=Decimal('100'), peso_total_kg=Decimal('6000'),
        )
        agora = timezone.now()
        CotacaoBolsa.objects.create(empresa=self.empresa, data_hora=agora, valor=Decimal('350'))
        CotacaoDolar.objects.create(empresa=self.empresa, data_hora=agora, valor=Decimal('5.5'))

        self.client = Client()
        self.client.login(username='prod-paridade', password='pwd')

    def test_endpoint_simular_e_salvar_produzem_mesmo_numero(self):
        payload = {
            'lote_id': str(self.lote.id),
            'qualidade_id': str(self.qualidade.id),
            'produtor': {
                'peneira_17': '70',
                'catacao': '2',
                'fundo': '3',
                'broca': '0.5',
                'impureza': '0',
                'bebidas': [],
            },
        }
        url_simular = reverse('clientes:ajax_simular_preco_produtor')
        url_salvar = reverse('clientes:ajax_salvar_simulacao_produtor')

        resp_simular = self.client.post(
            url_simular, json.dumps(payload), content_type='application/json',
        )
        resp_salvar = self.client.post(
            url_salvar, json.dumps(payload), content_type='application/json',
        )
        self.assertEqual(resp_simular.status_code, 200)
        self.assertEqual(resp_salvar.status_code, 200)

        preco_endpoint_padrao = resp_simular.json()['padrao']['preco_saca']
        preco_endpoint_produtor = resp_simular.json()['produtor']['preco_saca']
        sim = SimulacaoPreco.objects.get(id=resp_salvar.json()['simulacao_id'])

        # O endpoint /simular/ devolve float; comparamos com float(Decimal) com
        # 6 casas (mesma precisão do DecimalField proposta).
        self.assertAlmostEqual(preco_endpoint_padrao, float(sim.proposta), places=6)
        self.assertAlmostEqual(preco_endpoint_produtor, float(sim.proposta_produtor), places=6)
        # E ambos devem ser idênticos pois inputs do produtor == *_padrao
        self.assertAlmostEqual(preco_endpoint_padrao, preco_endpoint_produtor, places=6)
