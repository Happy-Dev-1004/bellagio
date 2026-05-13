# Safe no-op migration to avoid dropping non-existent constraints
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0016_fix_item_entrada_fields'),
    ]

    operations = [
        # Intencionalmente vazio: antigas operações de remoção de constraint
        # foram consolidadas em migrações anteriores (0009/0010).
        # Mantemos esta migração apenas para avançar o histórico sem erros.
    ]
