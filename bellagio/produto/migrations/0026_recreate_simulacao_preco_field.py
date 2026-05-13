# Migration to completely recreate the problematic field

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0025_merge_20250917_1950'),
    ]

    operations = [
        # Step 1: Remove the problematic field completely
        migrations.RemoveField(
            model_name='simulacaopreco',
            name='qualidade_cafe',
        ),
        
        # Step 2: Recreate it with the correct reference
        migrations.AddField(
            model_name='simulacaopreco',
            name='qualidade_cafe',
            field=models.ForeignKey(
                blank=True,
                help_text='Ou selecione uma qualidade para usar template padrão',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='simulacoes',
                to='produto.QualidadeCafe',  # Explicit reference with correct case
                verbose_name='Qualidade do Café'
            ),
        ),
        
        # Step 3: Refresh database connections
        migrations.RunSQL(
            "COMMIT; SELECT 1;",  # Force commit and refresh
            reverse_sql="SELECT 1;"
        ),
    ]