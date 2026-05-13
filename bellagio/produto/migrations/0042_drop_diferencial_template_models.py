# Fase 4.8: dropa os models DiferencialQualidade e TemplateQualidadeCafe.
# Os dados já foram copiados para QualidadeCafe na migration 0041 (backfill).

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('produto', '0041_qualidade_absorve_diferencial_template'),
    ]

    operations = [
        migrations.DeleteModel(
            name='DiferencialQualidade',
        ),
        migrations.DeleteModel(
            name='TemplateQualidadeCafe',
        ),
    ]
