# Generated migration to add qualidade_cafe to SimulacaoPreco

from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0011_remove_armazem_produto_armazem_empresa_nome_unique_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='simulacaopreco',
            name='qualidade_cafe',
            field=models.ForeignKey(
                blank=True, 
                null=True, 
                on_delete=django.db.models.deletion.SET_NULL, 
                related_name='simulacoes', 
                to='produto.QualidadeCafe',
                verbose_name='Qualidade do Café'
            ),
        ),
        # Manter valor_manual como opcional para compatibilidade com simulações existentes
        migrations.AlterField(
            model_name='simulacaopreco',
            name='valor_manual',
            field=models.DecimalField(
                blank=True,
                decimal_places=4,
                help_text='Valor diferencial manual (opcional se qualidade for selecionada)',
                max_digits=12,
                null=True,
                verbose_name='Valor Manual (Diferencial)'
            ),
        ),
    ]