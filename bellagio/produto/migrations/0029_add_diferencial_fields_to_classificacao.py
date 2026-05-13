# Generated migration for adding diferencial fields to ClassificacaoCafe

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0028_add_bebidas_aplicaveis_to_regra_preco'),
    ]

    operations = [
        migrations.AddField(
            model_name='classificacaocafe',
            name='diferencial_base',
            field=models.DecimalField(
                decimal_places=4, 
                default=0, 
                editable=False,
                help_text='Diferencial base da qualidade', 
                max_digits=12, 
                verbose_name='Diferencial Base'
            ),
        ),
        migrations.AddField(
            model_name='classificacaocafe',
            name='ajustes_regras',
            field=models.DecimalField(
                decimal_places=4, 
                default=0, 
                editable=False,
                help_text='Soma dos ajustes aplicados pelas regras de preço', 
                max_digits=12, 
                verbose_name='Ajustes das Regras'
            ),
        ),
        migrations.AddField(
            model_name='classificacaocafe',
            name='diferencial_total',
            field=models.DecimalField(
                decimal_places=4, 
                default=0, 
                editable=False,
                help_text='Diferencial base + ajustes das regras', 
                max_digits=12, 
                verbose_name='Diferencial Total'
            ),
        ),
    ]