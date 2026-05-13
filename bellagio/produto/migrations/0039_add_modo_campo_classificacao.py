# Fase 3.1: adiciona os novos campos `modo` e `campo_classificacao` em
# RegraPrecoQualidade + backfill a partir de `tipo_regra` e `eh_progressiva`.
# Torna `tipo_regra` opcional (será dropado na migration 0040).

from django.db import migrations, models


def backfill_modo(apps, schema_editor):
    """Deriva modo/campo_classificacao a partir dos campos legados."""
    RegraPrecoQualidade = apps.get_model('produto', 'RegraPrecoQualidade')
    CAMPOS_CLASSIFICACAO = {'PENEIRA', 'CATACAO', 'FUNDO', 'BROCA', 'IMPUREZA', 'CATACAO_TOTAL'}

    for regra in RegraPrecoQualidade.objects.all():
        tipo = regra.tipo_regra or ''
        if regra.eh_progressiva:
            regra.modo = 'PROGRESSIVA'
            # Para progressivas, tipo_regra era o campo de classificação
            # (exceto 'PROGRESSIVA' e 'BEBIDA', que não fazem sentido aqui)
            if tipo in CAMPOS_CLASSIFICACAO:
                regra.campo_classificacao = tipo
            else:
                regra.campo_classificacao = ''
        elif tipo == 'BEBIDA':
            regra.modo = 'BEBIDA'
            regra.campo_classificacao = ''
        else:
            regra.modo = 'FAIXA'
            regra.campo_classificacao = tipo if tipo in CAMPOS_CLASSIFICACAO else ''
        regra.save(update_fields=['modo', 'campo_classificacao'])


def reverse_backfill(apps, schema_editor):
    """No-op: drop das colunas novas é suficiente para reverter."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0038_remove_bebida_jsonfield'),
    ]

    operations = [
        migrations.AddField(
            model_name='regraprecoqualidade',
            name='modo',
            field=models.CharField(
                blank=True,
                choices=[
                    ('FAIXA', 'Faixa numérica'),
                    ('PROGRESSIVA', 'Progressiva'),
                    ('BEBIDA', 'Bebida'),
                ],
                help_text='FAIXA, PROGRESSIVA ou BEBIDA.',
                max_length=15,
                null=True,
                verbose_name='Modo',
            ),
        ),
        migrations.AddField(
            model_name='regraprecoqualidade',
            name='campo_classificacao',
            field=models.CharField(
                blank=True,
                choices=[
                    ('PENEIRA', 'Peneira 17'),
                    ('CATACAO', 'Catação'),
                    ('FUNDO', 'Fundo'),
                    ('BROCA', 'Broca'),
                    ('IMPUREZA', 'Impureza'),
                    ('CATACAO_TOTAL', 'Catação Total'),
                ],
                default='',
                help_text='Para modo FAIXA ou PROGRESSIVA: qual campo da classificação avaliar.',
                max_length=15,
                verbose_name='Campo de classificação',
            ),
        ),
        migrations.AlterField(
            model_name='regraprecoqualidade',
            name='tipo_regra',
            field=models.CharField(
                blank=True,
                choices=[
                    ('PENEIRA', 'Peneira 17'),
                    ('CATACAO', 'Catação'),
                    ('FUNDO', 'Fundo'),
                    ('BROCA', 'Broca'),
                    ('IMPUREZA', 'Impureza'),
                    ('BEBIDA', 'Bebida'),
                    ('CATACAO_TOTAL', 'Catação Total'),
                    ('PROGRESSIVA', 'Regra Progressiva'),
                ],
                max_length=15,
                null=True,
                verbose_name='Tipo de Regra',
            ),
        ),
        migrations.RunPython(backfill_modo, reverse_backfill),
    ]
