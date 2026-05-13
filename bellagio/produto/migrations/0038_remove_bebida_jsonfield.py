# Fase 2C: remove the DEPRECATED `bebida` JSONField from ClassificacaoCafe and
# SimulacaoPreco. Dados de bebida passam a viver exclusivamente no M2M
# `bebidas_tipos`. Dev DB tinha 0 registros com o JSONField preenchido.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0037_remove_regraprecoqualidade_bebida_valor'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='bebida',
        ),
        migrations.RemoveField(
            model_name='simulacaopreco',
            name='bebida',
        ),
    ]
