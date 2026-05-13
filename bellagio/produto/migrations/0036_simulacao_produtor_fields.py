import django.core.validators
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0035_remove_armazem_produto_armazem_empresa_nome_unique_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='simulacaopreco',
            name='bebidas_tipos_produtor',
            field=models.ManyToManyField(blank=True, help_text='Tipos de café/bebida do lado Produtor', related_name='simulacoes_produtor', to='produto.tipocafe', verbose_name='Tipos de Café/Bebida - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='broca_produtor',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Broca (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='catacao_produtor',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Catação (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='catacao_total_produtor',
            field=models.DecimalField(decimal_places=2, default=0, editable=False, max_digits=6, verbose_name='Catação Total (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='fundo_produtor',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Fundo (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='impureza_produtor',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Impureza (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='peneira_17_produtor',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Peneira 17 (%) - Produtor'),
        ),
        migrations.AddField(
            model_name='simulacaopreco',
            name='proposta_produtor',
            field=models.DecimalField(decimal_places=6, default=Decimal('0'), editable=False, max_digits=14, verbose_name='Proposta Produtor (R$/saca)'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='bebidas_tipos',
            field=models.ManyToManyField(blank=True, help_text='Tipos de café/bebida do lado Padrão Bellagio', to='produto.tipocafe', verbose_name='Tipos de Café/Bebida - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='broca',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Broca (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='catacao',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Catação (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='catacao_total',
            field=models.DecimalField(decimal_places=2, default=0, editable=False, max_digits=6, verbose_name='Catação Total (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='fundo',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Fundo (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='impureza',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Impureza (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='peneira_17',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=6, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(100)], verbose_name='Peneira 17 (%) - Padrão'),
        ),
        migrations.AlterField(
            model_name='simulacaopreco',
            name='proposta',
            field=models.DecimalField(decimal_places=6, default=Decimal('0'), editable=False, max_digits=14, verbose_name='Proposta Final Padrão (R$/saca)'),
        ),
    ]
