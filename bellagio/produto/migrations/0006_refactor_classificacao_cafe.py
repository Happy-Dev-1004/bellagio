# Generated migration for ClassificacaoCafe refactoring

from django.db import migrations, models
import django.core.validators

class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0005_add_noticias_type'),
    ]

    operations = [
        # Remove campos antigos
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='sacas',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='peso',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='p17_18',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='p16_ac',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='mk9',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='p13_16',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='renda_b',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='renda_l',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='impurezas',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='gpi',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='cata',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='fundo13',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='fundo10',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='perc_aprovacao',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='perc_duro',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='perc_riado',
        ),
        migrations.RemoveField(
            model_name='classificacaocafe',
            name='perc_rio',
        ),
        
        # Adiciona novos campos
        migrations.AddField(
            model_name='classificacaocafe',
            name='peneira_17',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Peneira 17'),
        ),
        migrations.AddField(
            model_name='classificacaocafe',
            name='catacao',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Catação'),
        ),
        migrations.AddField(
            model_name='classificacaocafe',
            name='impureza',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Impureza'),
        ),
        migrations.AddField(
            model_name='classificacaocafe',
            name='catacao_total',
            field=models.DecimalField(decimal_places=2, default=0, editable=False, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Catação Total'),
        ),
        
        # Altera campo bebida para incluir novas opções
        migrations.AlterField(
            model_name='classificacaocafe',
            name='bebida',
            field=models.CharField(blank=True, choices=[('6_DURAS_2_RIADAS_2_RIO', '6 DURAS / 2 RIADAS / 2 RIO'), ('7_DURAS_2_RIADAS_1_RIO', '7 DURAS / 2 RIADAS / 1 RIO'), ('APENAS_MOLE', 'APENAS MOLE'), ('DURA', 'DURA'), ('DURO_1_RIADA', 'DURO / 1 RIADA'), ('DURO_2_RIADAS', 'DURO / 2 RIADAS'), ('DURO_3_RIADAS', 'DURO / 3 RIADAS'), ('DURO_RIADO', 'DURO / RIADO'), ('DURO_RIADO_RIO', 'DURO / RIADO / RIO'), ('DURO_FERMENTADO', 'DURO FERMENTADO'), ('DURO_SUJO', 'DURO SUJO'), ('MOLE', 'MOLE'), ('RIADO', 'RIADO'), ('RIADO_RIO', 'RIADO / RIO'), ('RIO', 'RIO'), ('RIO_LIGHT', 'RIO LIGHT'), ('RIO_STRONG', 'RIO STRONG')], max_length=50, verbose_name='Bebida'),
        ),
        
        # Altera campo observacoes para adicionar verbose_name
        migrations.AlterField(
            model_name='classificacaocafe',
            name='observacoes',
            field=models.TextField(blank=True, default='', verbose_name='Observações'),
        ),
    ]