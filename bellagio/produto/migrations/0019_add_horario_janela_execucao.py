# Generated migration for adding daily execution window
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0018_add_seconds_periodicidade'),
    ]

    operations = [
        migrations.AddField(
            model_name='crawleragendamento',
            name='horario_inicio',
            field=models.TimeField(blank=True, help_text='Horário para iniciar execuções diárias (ex: 09:00)', null=True, verbose_name='Horário Início'),
        ),
        migrations.AddField(
            model_name='crawleragendamento',
            name='horario_fim',
            field=models.TimeField(blank=True, help_text='Horário para parar execuções diárias (ex: 18:30)', null=True, verbose_name='Horário Fim'),
        ),
    ]