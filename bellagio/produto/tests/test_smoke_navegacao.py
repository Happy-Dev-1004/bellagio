"""Smoke test de navegação: garante que as páginas principais carregam (HTTP 200
ou 302) sem NoReverseMatch / TemplateDoesNotExist / ImportError.

Esses testes pegam a classe de bug que o usuário reportou na Fase 4 (link morto
para `diferencial_qualidade_list` em qualidade_cafe_list.html). Não validam
conteúdo — só que o request-response chega ao fim sem explosão.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from produto.tests.factories import make_empresa


User = get_user_model()


class SmokeNavegacaoTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = make_empresa()
        cls.user = User.objects.create_user(
            username='smoke',
            email='smoke@test.local',
            password='senha-secreta-123',
        )
        from usuarios.models import PerfilUsuario
        PerfilUsuario.objects.update_or_create(
            user=cls.user, defaults={'empresa': cls.empresa},
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _assert_ok(self, url_name):
        url = reverse(url_name)
        resp = self.client.get(url)
        self.assertIn(
            resp.status_code, (200, 302),
            f"{url_name} ({url}) retornou {resp.status_code}",
        )

    def test_qualidade_cafe_list(self):
        self._assert_ok('produto:qualidade_cafe_list')

    def test_qualidade_cafe_create(self):
        self._assert_ok('produto:qualidade_cafe_create')

    def test_tipo_cafe_list(self):
        self._assert_ok('produto:tipo_cafe_list')

    def test_tipo_cafe_create(self):
        self._assert_ok('produto:tipo_cafe_create')

    def test_regra_preco_list(self):
        self._assert_ok('produto:regra_preco_list')

    def test_regra_preco_create(self):
        self._assert_ok('produto:regra_preco_create')

    def test_admin_dashboard(self):
        self._assert_ok('produto:admin_dashboard')
