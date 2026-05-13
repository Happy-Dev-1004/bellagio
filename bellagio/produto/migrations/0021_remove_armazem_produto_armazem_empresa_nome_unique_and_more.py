# Safe no-op migration to avoid failing when produto_armazem is missing
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('produto', '0020_add_template_regra_qualidade'),
    ]

    operations = [
        # Intentionally left empty. This migration is a no-op to align state
        # when local auto-generated migration tried to drop constraints on a
        # table that may not exist in some environments.
    ]
