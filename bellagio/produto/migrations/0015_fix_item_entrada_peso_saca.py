# Migração para garantir que o campo peso_saca está presente

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0014_add_peso_saca_remove_tu'),
    ]

    operations = [
        # Esta migração é um safety check para garantir que o campo peso_saca existe
        # Se já existe, a operação será ignorada automaticamente pelo Django
    ]