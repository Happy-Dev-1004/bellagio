# Generated migration for diferencial qualidade

from django.db import migrations, models
from django.conf import settings
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('empresas', '0001_initial'),
        ('produto', '0009_fix_armazem_constraints'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Segurança: remova constraint antiga somente se existir
        migrations.RunSQL(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.table_constraints 
                    WHERE constraint_name = 'produto_armazem_empresa_nome_unique' 
                      AND table_name = 'produto_armazem'
                      AND table_schema = 'public'
                      AND constraint_schema = 'public'
                ) THEN
                    ALTER TABLE public.produto_armazem DROP CONSTRAINT produto_armazem_empresa_nome_unique;
                END IF;
            END $$;
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
        # Garanta uma única UNIQUE (empresa_id, nome)
        migrations.RunSQL(
            """
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.tables 
                    WHERE table_schema = 'public' AND table_name = 'produto_armazem'
                ) THEN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.key_column_usage kcu
                          ON tc.constraint_name = kcu.constraint_name
                         AND tc.table_schema = kcu.table_schema
                        WHERE tc.table_schema = 'public'
                          AND tc.table_name = 'produto_armazem'
                          AND tc.constraint_type = 'UNIQUE'
                        GROUP BY tc.constraint_name
                        HAVING array_agg(kcu.column_name ORDER BY kcu.ordinal_position)::text[] = ARRAY['empresa_id','nome']::text[]
                    ) THEN
                        ALTER TABLE public.produto_armazem 
                        ADD CONSTRAINT produto_armazem_empresa_id_nome_unique UNIQUE (empresa_id, nome);
                    END IF;
                END IF;
            END $$;
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.CreateModel(
            name='DiferencialQualidade',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('criado_em', models.DateTimeField(auto_now_add=True)),
                ('atualizado_em', models.DateTimeField(auto_now=True)),
                ('diferencial', models.DecimalField(decimal_places=4, help_text='Valor diferencial para esta qualidade (pode ser positivo ou negativo)', max_digits=10, verbose_name='Valor Diferencial')),
                ('observacoes', models.TextField(blank=True, default='', verbose_name='Observações')),
                ('ativo', models.BooleanField(default=True, verbose_name='Ativo')),
                ('atualizado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_atualizados', to=settings.AUTH_USER_MODEL)),
                ('criado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_criados', to=settings.AUTH_USER_MODEL)),
                ('empresa', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='%(class)s', to='empresas.empresa')),
                ('qualidade', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='diferenciais', to='produto.QualidadeCafe', verbose_name='Qualidade')),
            ],
            options={
                'verbose_name': 'Diferencial de Qualidade',
                'verbose_name_plural': 'Diferenciais de Qualidade',
                'ordering': ['qualidade__codigo'],
                'unique_together': {('empresa', 'qualidade')},
            },
        ),
    ]