# Migração para corrigir campos do ItemEntradaCafe

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0015_fix_item_entrada_peso_saca'),
    ]

    operations = [
        migrations.AlterField(
            model_name='itementradacafe',
            name='peso_saca',
            field=models.DecimalField(blank=True, decimal_places=3, help_text='Peso individual da saca em kg', max_digits=8, null=True, validators=[django.core.validators.MinValueValidator(0)]),
        ),
    ]