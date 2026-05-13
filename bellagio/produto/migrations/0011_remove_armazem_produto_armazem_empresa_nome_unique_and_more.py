# Safe no-op migration to align constraint/index state
from django.db import migrations

class Migration(migrations.Migration):
    
    dependencies = [
        ('produto', '0010_diferencialqualidade_and_more'),
    ]

    operations = [
        # Intencionalmente vazio para evitar falhas em ambientes onde
        # os nomes de constraints/índices diferem. As alterações reais
        # já foram consolidadas em migrações anteriores.
    ]