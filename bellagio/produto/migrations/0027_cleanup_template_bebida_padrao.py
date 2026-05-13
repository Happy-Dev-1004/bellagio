# Cleanup migration for TemplateQualidadeCafe.bebida_padrao legacy column
from django.db import migrations

SQL = r"""
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'produto_templatequalidadecafe'
          AND column_name = 'bebida_padrao'
    ) THEN
        -- No backfill attempt because legacy column type may be JSON; just drop constraints/column safely
        NULL;  -- placeholder to keep block structure consistent
        -- End backfill step (intentionally skipped)

        -- Drop NOT NULL first (in case drop column is restricted)
        BEGIN
            EXECUTE 'ALTER TABLE produto_templatequalidadecafe ALTER COLUMN bebida_padrao DROP NOT NULL';
        EXCEPTION WHEN undefined_column THEN
            -- Column may already be gone
            NULL;
        END;

        -- Finally drop the legacy column
        BEGIN
            EXECUTE 'ALTER TABLE produto_templatequalidadecafe DROP COLUMN IF EXISTS bebida_padrao';
        EXCEPTION WHEN undefined_column THEN
            NULL;
        END;
    END IF;
END
$$;
"""

class Migration(migrations.Migration):
    dependencies = [
        ('produto', '0026_recreate_simulacao_preco_field'),
    ]

    operations = [
        migrations.RunSQL(SQL, reverse_sql=migrations.RunSQL.noop),
    ]
