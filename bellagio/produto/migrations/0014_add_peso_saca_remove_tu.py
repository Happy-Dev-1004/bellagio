# Generated migration to add peso_saca field and remove tu field

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0013_add_horario_pregao_diferencial'),
    ]

    operations = [
        migrations.AddField(
            model_name='itementradacafe',
            name='peso_saca',
            field=models.DecimalField(blank=True, decimal_places=3, help_text='Peso individual da saca em kg', max_digits=8, null=True, validators=[django.core.validators.MinValueValidator(0)]),
        ),
        migrations.RemoveField(
            model_name='itementradacafe',
            name='tu',
        ),
    ]