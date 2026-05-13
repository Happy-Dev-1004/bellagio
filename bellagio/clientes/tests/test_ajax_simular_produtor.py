"""Testes de integração dos endpoints AJAX da simulação do produtor.

Cobre:
  - Decorator `@produtor_required` (sem grupo → redirect/403)
  - Multi-tenant + ownership (lote de outro produtor → 404)
  - Validação de payload
  - Cálculo end-to-end (paridade com SimulacaoPreco verificada em test_paridade_admin_produtor)
  - Persistência via /salvar/
"""
import json
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse

from clientes.models import Cliente
from produto.models import (
    CotacaoBolsa,
    CotacaoDolar,
    EntradaCafe,
    ItemEntradaCafe,
    SimulacaoPreco,
)
from produto.tests.factories import (
    make_armazem,
    make_diferencial,
    make_empresa,
    make_qualidade,
    make_regra_faixa,
    make_tipo_cafe,
)
from usuarios.models import PerfilUsuario


GRUPO_PRODUTOR = 'Clientes / Produtor de Café'


def _cria_produtor_logado(empresa, username='produtor1'):
    """Cria User + PerfilUsuario + Cliente vinculado, no grupo produtor.

    O signal `usuarios.signals.create_user_profile` cria o PerfilUsuario
    automaticamente apontando para a primeira empresa ativa — apenas
    redirecionamos para a `empresa` desejada.
    """
    user = User.objects.create_user(username=username, password='senha123')
    grupo, _ = Group.objects.get_or_create(name=GRUPO_PRODUTOR)
    user.groups.add(grupo)
    perfil = PerfilUsuario.objects.get(user=user)
    perfil.empresa = empresa
    perfil.save(update_fields=['empresa'])
    cliente = Cliente.objects.create(
        empresa=empresa,
        tipo_pessoa='F',
        nome_completo=f'Produtor {username}',
        usuario=user,
    )
    return user, cliente


def _cria_lote(empresa, cliente, codigo='LOTE-X'):
    armazem = make_armazem(empresa, nome=f'Armazem {codigo}')
    entrada = EntradaCafe.objects.create(
        empresa=empresa,
        produtor=cliente,
        armazem=armazem,
        data_entrada=date.today(),
    )
    item = ItemEntradaCafe.objects.create(
        empresa=empresa,
        entrada=entrada,
        codigo_lote=codigo,
        quantidade_sacas=Decimal('100'),
        peso_total_kg=Decimal('6000'),
    )
    return item


def _cria_cotacoes(empresa, bolsa=Decimal('350'), dolar=Decimal('5.5')):
    from django.utils import timezone
    agora = timezone.now()
    CotacaoBolsa.objects.create(empresa=empresa, data_hora=agora, valor=bolsa)
    CotacaoDolar.objects.create(empresa=empresa, data_hora=agora, valor=dolar)


class AjaxSimularPrecoProdutorTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial='150')
        self.user, self.cliente = _cria_produtor_logado(self.empresa)
        self.lote = _cria_lote(self.empresa, self.cliente, codigo='LOTE-A')
        _cria_cotacoes(self.empresa)
        self.client = Client()
        self.client.login(username='produtor1', password='senha123')
        self.url = reverse('clientes:ajax_simular_preco_produtor')

    def _payload(self, **overrides):
        produtor = {
            'peneira_17': '70',
            'catacao': '2',
            'fundo': '3',
            'broca': '0.5',
            'impureza': '0',
            'bebidas': [],
        }
        produtor.update(overrides.pop('produtor', {}))
        return {
            'lote_id': str(self.lote.id),
            'qualidade_id': str(self.qualidade.id),
            'produtor': produtor,
            **overrides,
        }

    def test_403_sem_grupo_produtor(self):
        outro_user = User.objects.create_user(username='qualquer', password='123')
        perfil = PerfilUsuario.objects.get(user=outro_user)
        perfil.empresa = self.empresa
        perfil.save(update_fields=['empresa'])
        c = Client()
        c.login(username='qualquer', password='123')
        resp = c.post(self.url, json.dumps(self._payload()), content_type='application/json')
        # @produtor_required redireciona quando o usuário não está no grupo
        self.assertIn(resp.status_code, (302, 403))

    def test_404_lote_de_outro_produtor(self):
        outra_empresa = make_empresa()
        outro_user, outro_cliente = _cria_produtor_logado(outra_empresa, username='produtor2')
        outro_lote = _cria_lote(outra_empresa, outro_cliente, codigo='LOTE-OUTRO')

        payload = self._payload(lote_id=str(outro_lote.id))
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        # Empresa diferente → não encontra
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(resp.json()['success'])

    def test_payload_invalido_retorna_400(self):
        resp = self.client.post(self.url, '{"foo":}', content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_lote_id_obrigatorio(self):
        resp = self.client.post(self.url, json.dumps({}), content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_qualidade_inexistente_retorna_400(self):
        import uuid
        payload = self._payload(qualidade_id=str(uuid.uuid4()))
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_calculo_completo_modo_dinamico(self):
        """Sem regras: produtor com mesmos inputs do padrão → preços iguais."""
        # Padrão da qualidade: peneira 73, catacao 2, fundo 3, broca 0.5, impureza 0
        payload = self._payload(produtor={
            'peneira_17': '73',
            'catacao': '2',
            'fundo': '3',
            'broca': '0.5',
            'impureza': '0',
            'bebidas': [],
        })
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        # diferencial=150, bolsa=350, dolar=5.5, taxa=1.3228 → (350-150)*1.3228*5.5 = 1455.08
        self.assertAlmostEqual(data['padrao']['preco_saca'], 1455.08, places=2)
        self.assertAlmostEqual(data['produtor']['preco_saca'], 1455.08, places=2)
        self.assertEqual(data['padrao']['modo_calculo'], 'dinamico')
        self.assertAlmostEqual(data['cotacoes']['bolsa'], 350.0)
        self.assertAlmostEqual(data['cotacoes']['dolar'], 5.5)
        self.assertAlmostEqual(data['cotacoes']['taxa'], 1.3228)

    def test_calculo_aplica_regra_no_lado_produtor(self):
        """Regra FAIXA(FUNDO 2-4, -10) aplicada apenas no produtor (padrão tem fundo=3, também aplica)."""
        # Padrão: fundo_padrao não definido (None), regra de fundo só aplica no produtor.
        make_regra_faixa(self.empresa, self.qualidade, 'FUNDO', 2, 4, ajuste_preco=-10)
        payload = self._payload(produtor={
            'peneira_17': '73',
            'catacao': '2',
            'fundo': '3',  # dentro da faixa → ajuste -10
            'broca': '0.5',
            'impureza': '0',
            'bebidas': [],
        })
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        data = resp.json()
        # Padrão: fundo_padrao=None → regra NÃO aplica → diferencial=150 → 1455.08
        self.assertAlmostEqual(data['padrao']['preco_saca'], 1455.08, places=2)
        # Produtor: fundo=3 → regra aplica → diferencial=140 → r1=210 → r2=277.788 → p=1527.834
        self.assertAlmostEqual(data['produtor']['preco_saca'], 1527.834, places=2)
        # diferenca produtor - padrão > 0
        self.assertGreater(data['diferenca']['valor'], 0)

    def test_cotacao_ausente_retorna_400(self):
        CotacaoBolsa.objects.all().delete()
        resp = self.client.post(self.url, json.dumps(self._payload()), content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_metodo_get_nao_permitido(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 405)


class AjaxSalvarSimulacaoProdutorTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        make_diferencial(self.empresa, self.qualidade, diferencial='150')
        # Configura padrões para a qualidade (lado padrão da SimulacaoPreco)
        self.qualidade.peneira_17_padrao = Decimal('73')
        self.qualidade.catacao_padrao = Decimal('2')
        self.qualidade.fundo_padrao = Decimal('3')
        self.qualidade.broca_padrao = Decimal('0.5')
        self.qualidade.impureza_padrao = Decimal('0')
        self.qualidade.save()
        self.user, self.cliente = _cria_produtor_logado(self.empresa)
        self.lote = _cria_lote(self.empresa, self.cliente, codigo='LOTE-S')
        _cria_cotacoes(self.empresa)
        self.client = Client()
        self.client.login(username='produtor1', password='senha123')
        self.url = reverse('clientes:ajax_salvar_simulacao_produtor')

    def test_salvar_persiste_simulacao_preco(self):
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
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body['success'])

        sim = SimulacaoPreco.objects.get(id=body['simulacao_id'])
        self.assertEqual(sim.empresa, self.empresa)
        self.assertEqual(sim.qualidade_cafe_id, self.qualidade.id)
        # Lado padrão recebeu valores *_padrao da qualidade
        self.assertEqual(sim.peneira_17, Decimal('73.00'))
        self.assertEqual(sim.fundo, Decimal('3.00'))
        # Lado produtor recebeu inputs
        self.assertEqual(sim.peneira_17_produtor, Decimal('70.00'))
        # Proposta deve refletir a fórmula admin
        self.assertAlmostEqual(float(sim.proposta), 1455.08, places=2)
        self.assertAlmostEqual(float(sim.proposta_produtor), 1455.08, places=2)

    def test_salvar_propaga_bebidas_m2m(self):
        rio = make_tipo_cafe(self.empresa, codigo='Rio', nome='Bebida Rio')
        self.qualidade.bebidas_padrao.add(rio)

        payload = {
            'lote_id': str(self.lote.id),
            'qualidade_id': str(self.qualidade.id),
            'produtor': {
                'peneira_17': '70',
                'catacao': '2',
                'fundo': '3',
                'broca': '0.5',
                'impureza': '0',
                'bebidas': ['Rio'],
            },
        }
        resp = self.client.post(self.url, json.dumps(payload), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        sim = SimulacaoPreco.objects.get(id=resp.json()['simulacao_id'])
        self.assertIn('Rio', list(sim.bebidas_tipos.values_list('codigo', flat=True)))
        self.assertIn('Rio', list(sim.bebidas_tipos_produtor.values_list('codigo', flat=True)))
