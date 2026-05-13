# Generated migration to fix constraint issues

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('empresas', '0001_initial'),
        ('produto', '0008_add_qualidade_cafe'),
    ]

    operations = [
        # Remove named constraint safely (only if it exists)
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
        # Ensure a single unique constraint exists for (empresa_id, nome)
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
    ]