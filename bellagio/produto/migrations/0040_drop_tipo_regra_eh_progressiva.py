# Fase 3.7: remove os campos legados `tipo_regra` e `eh_progressiva` de
# RegraPrecoQualidade. O backfill para `modo`/`campo_classificacao` foi feito
# na migration 0039.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0039_add_modo_campo_classificacao'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='regraprecoqualidade',
            options={
                'ordering': ['qualidade__codigo', 'modo', 'campo_classificacao', 'valor_minimo'],
                'verbose_name': 'Regra de Preço',
                'verbose_name_plural': 'Regras de Preço',
            },
        ),
        migrations.RemoveField(
            model_name='regraprecoqualidade',
            name='tipo_regra',
        ),
        migrations.RemoveField(
            model_name='regraprecoqualidade',
            name='eh_progressiva',
        ),
    ]
