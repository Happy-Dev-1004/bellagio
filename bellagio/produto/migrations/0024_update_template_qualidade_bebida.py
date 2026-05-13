# Generated migration to update TemplateQualidadeCafe bebida field

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0023_refactor_bebida_to_tipo_cafe'),
    ]

    operations = [
        # Adicionar novo campo ManyToMany para tipos de café no TemplateQualidadeCafe
        migrations.AddField(
            model_name='templatequalidadecafe',
            name='bebidas_padrao',
            field=models.ManyToManyField(
                blank=True,
                help_text='Tipos de café/bebida padrão para esta qualidade',
                to='produto.tipocafe',
                verbose_name='Tipos de Café/Bebida Padrão'
            ),
        ),
        
        # Não remover o campo bebida_padrao ainda para manter compatibilidade
        # migrations.RemoveField(
        #     model_name='templatequalidadecafe',
        #     name='bebida_padrao',
        # ),
    ]