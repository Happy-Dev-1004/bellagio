# Generated migration for multiple bebida choices

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0006_refactor_classificacao_cafe'),
    ]

    operations = [
        migrations.RunSQL(
            """
            -- Normaliza valores existentes de 'bebida' para JSON válido (arrays) antes de alterar o tipo
            UPDATE produto_classificacaocafe
            SET bebida = CASE
                WHEN bebida IS NULL OR trim(bebida) = '' THEN '[]'
                WHEN bebida LIKE '[%' OR bebida LIKE '{%' THEN bebida
                WHEN bebida ~ ',' THEN to_json(regexp_split_to_array(bebida, '\\s*,\\s*'))::text
                ELSE to_json(ARRAY[bebida])::text
            END;
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.AlterField(
            model_name='classificacaocafe',
            name='bebida',
            field=models.JSONField(blank=True, default=list, help_text='Múltiplas seleções permitidas', verbose_name='Bebida'),
        ),
    ]