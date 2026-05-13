# Generated migration for circuit breaker functionality

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0032_remove_armazem_produto_armazem_empresa_nome_unique_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='crawleragendamento',
            name='circuit_breaker_estado',
            field=models.CharField(
                choices=[
                    ('CLOSED', 'Fechado (Normal)'),
                    ('OPEN', 'Aberto (Pausado)'),
                    ('HALF_OPEN', 'Semi-Aberto (Teste)')
                ],
                default='CLOSED',
                help_text='Estado do circuit breaker para controle de falhas',
                max_length=15,
                verbose_name='Estado Circuit Breaker'
            ),
        ),
        migrations.AddField(
            model_name='crawleragendamento',
            name='circuit_breaker_falhas_consecutivas',
            field=models.IntegerField(
                default=0,
                help_text='Contador de falhas consecutivas',
                verbose_name='Falhas Consecutivas'
            ),
        ),
        migrations.AddField(
            model_name='crawleragendamento',
            name='circuit_breaker_aberto_em',
            field=models.DateTimeField(
                blank=True,
                help_text='Data/hora em que o circuit breaker foi aberto',
                null=True,
                verbose_name='Circuit Breaker Aberto Em'
            ),
        ),
        migrations.AddField(
            model_name='crawleragendamento',
            name='circuit_breaker_ultimo_erro',
            field=models.DateTimeField(
                blank=True,
                help_text='Data/hora do último erro registrado',
                null=True,
                verbose_name='Último Erro'
            ),
        ),
    ]
