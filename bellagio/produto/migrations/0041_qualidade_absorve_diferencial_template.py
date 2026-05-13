# Fase 4.1: QualidadeCafe absorve os campos de DiferencialQualidade e
# TemplateQualidadeCafe. RunPython faz o backfill copiando os dados existentes.
# Os models DiferencialQualidade e TemplateQualidadeCafe permanecem TEMPORARIAMENTE
# para permitir rollback; serão dropados em migration seguinte (4.7).

from django.db import migrations, models


def backfill_diferencial_e_template(apps, schema_editor):
    QualidadeCafe = apps.get_model('produto', 'QualidadeCafe')
    DiferencialQualidade = apps.get_model('produto', 'DiferencialQualidade')
    TemplateQualidadeCafe = apps.get_model('produto', 'TemplateQualidadeCafe')

    for qualidade in QualidadeCafe.objects.all():
        dif = DiferencialQualidade.objects.filter(qualidade=qualidade).first()
        if dif is not None:
            qualidade.diferencial = dif.diferencial
            qualidade.valor_percentual = dif.valor_percentual
            qualidade.hora_abertura_pregao = dif.hora_abertura_pregao
            qualidade.hora_fechamento_pregao = dif.hora_fechamento_pregao
            qualidade.usar_base_saca_fixa = dif.usar_base_saca_fixa
            qualidade.valor_base_saca = dif.valor_base_saca

        tpl = TemplateQualidadeCafe.objects.filter(qualidade=qualidade).first()
        if tpl is not None:
            qualidade.peneira_17_padrao = tpl.peneira_17
            qualidade.catacao_padrao = tpl.catacao
            qualidade.fundo_padrao = tpl.fundo
            qualidade.broca_padrao = tpl.broca
            qualidade.impureza_padrao = tpl.impureza

        qualidade.save()

        if tpl is not None:
            # Copia o M2M bebidas_padrao
            qualidade.bebidas_padrao.set(tpl.bebidas_padrao.all())


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0040_drop_tipo_regra_eh_progressiva'),
    ]

    operations = [
        migrations.AddField(
            model_name='qualidadecafe',
            name='diferencial',
            field=models.DecimalField(
                blank=True, decimal_places=4, help_text='Prêmio/desconto base desta qualidade (positivo ou negativo).',
                max_digits=10, null=True, verbose_name='Diferencial (cents/lb)',
            ),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='valor_percentual',
            field=models.DecimalField(
                blank=True, decimal_places=2, help_text='Percentual adicional aplicado fora do pregão ou em fim de semana.',
                max_digits=5, null=True, verbose_name='Valor Percentual (%)',
            ),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='hora_abertura_pregao',
            field=models.TimeField(blank=True, null=True, verbose_name='Abertura do pregão'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='hora_fechamento_pregao',
            field=models.TimeField(blank=True, null=True, verbose_name='Fechamento do pregão'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='usar_base_saca_fixa',
            field=models.BooleanField(default=False, verbose_name='Usar base saca fixa'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='valor_base_saca',
            field=models.DecimalField(
                blank=True, decimal_places=2, max_digits=12, null=True,
                verbose_name='Valor base por saca (R$)',
            ),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='peneira_17_padrao',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Peneira 17 padrão (%)'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='catacao_padrao',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Catação padrão (%)'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='fundo_padrao',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Fundo padrão (%)'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='broca_padrao',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Broca padrão (%)'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='impureza_padrao',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=5, null=True, verbose_name='Impureza padrão (%)'),
        ),
        migrations.AddField(
            model_name='qualidadecafe',
            name='bebidas_padrao',
            field=models.ManyToManyField(
                blank=True, help_text='Tipos de café/bebida padrão para esta qualidade.',
                related_name='qualidades_padrao', to='produto.tipocafe', verbose_name='Bebidas padrão',
            ),
        ),
        migrations.RunPython(backfill_diferencial_e_template, reverse_noop),
    ]
