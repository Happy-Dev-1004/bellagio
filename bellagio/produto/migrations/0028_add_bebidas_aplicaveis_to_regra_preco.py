# Generated migration for adding bebidas_aplicaveis to RegraPrecoQualidade

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0027_cleanup_template_bebida_padrao'),
    ]

    operations = [
        migrations.AddField(
            model_name='regraprecoqualidade',
            name='bebidas_aplicaveis',
            field=models.ManyToManyField(
                blank=True,
                help_text='Selecione as bebidas para as quais esta regra se aplica',
                to='produto.tipocafe',
                verbose_name='Bebidas Aplicáveis'
            ),
        ),
    ]