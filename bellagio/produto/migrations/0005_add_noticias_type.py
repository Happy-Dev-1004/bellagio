# Generated migration to add NOTICIAS type to CrawlerConfig

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0004_add_noticia_cafe'),
    ]

    operations = [
        migrations.AlterField(
            model_name='crawlerconfig',
            name='tipo',
            field=models.CharField(choices=[('DOLAR', 'Cotação Dólar'), ('BOLSA', 'Cotação Bolsa'), ('NOTICIAS', 'Notícias de Café')], max_length=10, verbose_name='Tipo'),
        ),
    ]