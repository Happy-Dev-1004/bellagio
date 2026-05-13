"""Testes de caracterização dos "valores padrão" de uma QualidadeCafe e de como
seus dados são expostos para a simulação.

Desde Fase 4, os campos padrão (peneira_17_padrao, catacao_padrao, etc. e o M2M
bebidas_padrao) vivem diretamente em QualidadeCafe — antes estavam num model
separado TemplateQualidadeCafe (OneToOne), já removido.

Estes testes NÃO exercitam a view HTTP completa — testam o shape dos dados que
a view usa para construir o `templates_map` consumido pelo JS do front.
"""
from decimal import Decimal

from django.test import TestCase

from produto.models import QualidadeCafe
from produto.tests.factories import (
    make_empresa,
    make_qualidade,
    make_template,
    make_tipo_cafe,
)


class TemplatePadraoEmQualidadeCafeTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)

    def test_make_template_persiste_percentuais_na_qualidade(self):
        make_template(self.empresa, self.qualidade)
        self.qualidade.refresh_from_db()
        self.assertEqual(self.qualidade.peneira_17_padrao, Decimal("73.00"))
        self.assertEqual(self.qualidade.catacao_padrao, Decimal("2.00"))
        self.assertEqual(self.qualidade.fundo_padrao, Decimal("3.00"))
        self.assertEqual(self.qualidade.broca_padrao, Decimal("0.50"))
        self.assertEqual(self.qualidade.impureza_padrao, Decimal("0.00"))

    def test_catacao_total_padrao_propriedade(self):
        """QualidadeCafe.catacao_total_padrao = catacao_padrao + fundo_padrao."""
        make_template(
            self.empresa, self.qualidade,
            catacao=Decimal("2.5"), fundo=Decimal("4.5"),
        )
        self.qualidade.refresh_from_db()
        self.assertEqual(self.qualidade.catacao_total_padrao, Decimal("7.0"))

    def test_qualidade_sem_template_tem_campos_nulos(self):
        """Se make_template não for chamado, os campos _padrao ficam NULL."""
        self.qualidade.refresh_from_db()
        self.assertIsNone(self.qualidade.peneira_17_padrao)
        self.assertIsNone(self.qualidade.catacao_padrao)
        self.assertEqual(self.qualidade.catacao_total_padrao, Decimal("0"))


class BebidasPadraoTestCase(TestCase):
    def setUp(self):
        self.empresa = make_empresa()
        self.qualidade = make_qualidade(self.empresa)
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")
        self.tipo_riado = make_tipo_cafe(self.empresa, codigo="Riado", nome="Bebida Riado")

    def test_bebidas_padrao_set_e_read(self):
        make_template(
            self.empresa, self.qualidade,
            bebidas_padrao=[self.tipo_rio, self.tipo_riado],
        )
        self.qualidade.refresh_from_db()
        self.assertEqual(
            set(self.qualidade.bebidas_padrao.all()),
            {self.tipo_rio, self.tipo_riado},
        )

    def test_bebidas_padrao_sem_itens_retorna_lista_vazia(self):
        make_template(self.empresa, self.qualidade)  # sem bebidas
        self.assertEqual(list(self.qualidade.bebidas_padrao.all()), [])


class TemplatesMapParaUITestCase(TestCase):
    """Congela o shape de dados que a view da simulação constrói a partir de
    QualidadeCafe. Se a view mudar o formato, este teste precisa acompanhar."""

    def setUp(self):
        self.empresa = make_empresa()
        self.q_b1b = make_qualidade(self.empresa, codigo="B1B")
        self.q_b2b = make_qualidade(self.empresa, codigo="B2B")
        self.tipo_rio = make_tipo_cafe(self.empresa, codigo="Rio", nome="Bebida Rio")

    def test_templates_map_shape_replicado(self):
        """Reproduz o dict `templates_map` que a view monta a partir de
        QualidadeCafe.objects.filter(ativo=True)."""
        make_template(
            self.empresa, self.q_b1b,
            peneira_17=Decimal("73"),
            catacao=Decimal("2"),
            fundo=Decimal("3"),
            broca=Decimal("0.5"),
            impureza=Decimal("0"),
            bebidas_padrao=[self.tipo_rio],
        )

        qualidades = QualidadeCafe.objects.filter(empresa=self.empresa, ativo=True)
        templates_map = {}
        for q in qualidades:
            if q.peneira_17_padrao is None:
                continue  # qualidade sem template configurado
            templates_map[str(q.id)] = {
                'peneira_17': float(q.peneira_17_padrao),
                'catacao': float(q.catacao_padrao or 0),
                'fundo': float(q.fundo_padrao or 0),
                'broca': float(q.broca_padrao or 0),
                'impureza': float(q.impureza_padrao or 0),
                'bebidas_padrao': [str(bt.id) for bt in q.bebidas_padrao.all()],
            }

        # q_b1b tem template; q_b2b não
        self.assertEqual(set(templates_map.keys()), {str(self.q_b1b.id)})
        entry = templates_map[str(self.q_b1b.id)]
        self.assertEqual(set(entry.keys()), {
            'peneira_17', 'catacao', 'fundo', 'broca', 'impureza', 'bebidas_padrao',
        })
        self.assertEqual(entry['peneira_17'], 73.0)
        self.assertEqual(entry['catacao'], 2.0)
        self.assertEqual(entry['fundo'], 3.0)
        self.assertEqual(entry['broca'], 0.5)
        self.assertEqual(entry['impureza'], 0.0)
        self.assertEqual(entry['bebidas_padrao'], [str(self.tipo_rio.id)])

    def test_qualidade_ativa_inclusa_no_map(self):
        make_template(self.empresa, self.q_b1b)
        qs = QualidadeCafe.objects.filter(empresa=self.empresa, ativo=True)
        self.assertIn(self.q_b1b, qs)

    def test_qualidade_inativa_excluida_do_map(self):
        self.q_b1b.ativo = False
        self.q_b1b.save()
        qs = QualidadeCafe.objects.filter(empresa=self.empresa, ativo=True)
        self.assertNotIn(self.q_b1b, qs)
