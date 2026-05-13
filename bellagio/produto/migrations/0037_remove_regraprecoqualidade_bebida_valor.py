# Fase 2B: remove the DEPRECATED bebida_valor field from RegraPrecoQualidade.
# Regras tipo BEBIDA passam a usar exclusivamente o M2M `bebidas_aplicaveis`.
# Dev DB tinha 0 registros com bebida_valor preenchido — migração é data-safe.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0036_simulacao_produtor_fields'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='regraprecoqualidade',
            name='bebida_valor',
        ),
    ]
