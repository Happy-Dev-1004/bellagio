# Generated migration to refactor bebida field to use TipoCafe relationship

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0022_add_regra_progressiva'),
    ]

    operations = [
        # Adicionar novo campo ManyToMany para tipos de café
        migrations.AddField(
            model_name='classificacaocafe',
            name='bebidas_tipos',
            field=models.ManyToManyField(
                blank=True,
                help_text='Selecione os tipos de café/bebida para esta classificação',
                to='produto.tipocafe',
                verbose_name='Tipos de Café/Bebida'
            ),
        ),
        
        # Fazer o mesmo para SimulacaoPreco
        migrations.AddField(
            model_name='simulacaopreco',
            name='bebidas_tipos',
            field=models.ManyToManyField(
                blank=True,
                help_text='Selecione os tipos de café/bebida para esta simulação',
                to='produto.tipocafe',
                verbose_name='Tipos de Café/Bebida'
            ),
        ),
        
        # Migração de dados: converter JSON para ManyToMany
        migrations.RunSQL(
            """
            -- Esta migração de dados será feita após a criação dos campos
            -- Os dados antigos do campo bebida (JSON) serão mantidos por compatibilidade
            SELECT 1;
            """,
            reverse_sql="SELECT 1;"
        ),
        
        # Não removemos o campo bebida ainda para manter compatibilidade
        # migrations.RemoveField(
        #     model_name='classificacaocafe',
        #     name='bebida',
        # ),
    ]