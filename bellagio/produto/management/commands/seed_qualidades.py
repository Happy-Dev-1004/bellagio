"""Seed dos padrões de qualidade B1B-B10B (Bellagio) e suas regras de preço.

Lê produto/data/qualidades_padrao.py (fonte da verdade) e popula:
- TipoCafe (gradações de bebida e mistura compostas)
- QualidadeCafe (campos *_padrao e bebidas_padrao M2M)
- RegraPrecoQualidade (PROGRESSIVA/FAIXA/BEBIDA)

Idempotente: re-rodar sem alterações apenas atualiza registros existentes.
Use --reset-regras para garantir que regras removidas do arquivo de dados
sejam apagadas do banco também.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from empresas.models import Empresa
from produto.data.qualidades_padrao import (
    QUALIDADES_PADRAO,
    TIPOS_CAFE_EXTRAS,
    PROGRESSIVA_REF_FIELD,
)
from produto.models import QualidadeCafe, RegraPrecoQualidade, TipoCafe

User = get_user_model()


class Command(BaseCommand):
    help = "Popula padrões de qualidade (B1B-B10B) e regras de preço a partir de produto/data/qualidades_padrao.py"

    def add_arguments(self, parser):
        parser.add_argument(
            "--empresa",
            help="UUID, razão social ou nome fantasia da empresa-alvo. Default: localiza por icontains 'bellagio'.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Valida sem persistir (rollback no fim).",
        )
        parser.add_argument(
            "--reset-regras",
            action="store_true",
            help="Apaga regras existentes da qualidade antes de recriar (recomendado quando o arquivo de dados foi editado).",
        )

    def handle(self, *args, **opts):
        empresa = self._resolver_empresa(opts.get("empresa"))
        superuser = User.objects.filter(is_superuser=True).first()
        if not superuser:
            raise CommandError("Nenhum superusuário encontrado. Rode: python manage.py createsuperuser")

        dry_run = opts["dry_run"]
        reset_regras = opts["reset_regras"]

        self.stdout.write(self.style.NOTICE(
            f"Empresa-alvo: {empresa.razao_social} ({empresa.id})"
        ))
        if dry_run:
            self.stdout.write(self.style.WARNING("Modo DRY-RUN: nada será persistido."))
        if reset_regras:
            self.stdout.write(self.style.WARNING("Modo --reset-regras: regras existentes serão apagadas antes de recriar."))

        with transaction.atomic():
            self._garantir_tipos_cafe_extras(empresa, superuser)

            totais = {"qualidades_criadas": 0, "qualidades_atualizadas": 0,
                      "regras_criadas": 0, "regras_atualizadas": 0, "regras_apagadas": 0}

            for entrada in QUALIDADES_PADRAO:
                self._processar_qualidade(empresa, entrada, superuser, reset_regras, totais)

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            f"\nResumo: {totais['qualidades_criadas']} qualidades criadas, "
            f"{totais['qualidades_atualizadas']} atualizadas | "
            f"{totais['regras_criadas']} regras criadas, "
            f"{totais['regras_atualizadas']} atualizadas, "
            f"{totais['regras_apagadas']} apagadas."
        ))

    # ===== resolução =====
    def _resolver_empresa(self, hint):
        qs = Empresa.objects.all()
        if hint:
            try:
                return qs.get(id=hint)
            except (Empresa.DoesNotExist, ValueError, Exception):
                pass
            matches = qs.filter(Q(razao_social__iexact=hint) | Q(nome_fantasia__iexact=hint))
            if matches.count() == 1:
                return matches.first()
            matches = qs.filter(Q(razao_social__icontains=hint) | Q(nome_fantasia__icontains=hint))
        else:
            matches = qs.filter(Q(razao_social__icontains="bellagio") | Q(nome_fantasia__icontains="bellagio"))

        count = matches.count()
        if count == 0:
            raise CommandError(
                f"Nenhuma empresa encontrada para '{hint or 'bellagio'}'. "
                f"Use --empresa <UUID|razão social|nome fantasia>."
            )
        if count > 1:
            nomes = ", ".join(matches.values_list("razao_social", flat=True))
            raise CommandError(
                f"Múltiplas empresas encontradas para '{hint or 'bellagio'}': {nomes}. "
                f"Especifique com --empresa <UUID exato>."
            )
        return matches.first()

    # ===== TipoCafe extras =====
    def _garantir_tipos_cafe_extras(self, empresa, superuser):
        criados = 0
        for tipo_data in TIPOS_CAFE_EXTRAS:
            _, created = TipoCafe.objects.get_or_create(
                empresa=empresa,
                codigo=tipo_data["codigo"],
                defaults={
                    "nome": tipo_data["nome"],
                    "descricao": tipo_data.get("descricao", ""),
                    "criado_por": superuser,
                    "atualizado_por": superuser,
                },
            )
            if created:
                criados += 1
                self.stdout.write(f"  TipoCafe criado: {tipo_data['codigo']} - {tipo_data['nome']}")
        if criados == 0:
            self.stdout.write("  Todos os TipoCafe extras já existem.")

    # ===== qualidade =====
    def _processar_qualidade(self, empresa, entrada, superuser, reset_regras, totais):
        codigo = entrada["codigo"]
        padrao = dict(entrada["padrao"])  # cópia: não mutar a constante do módulo
        bebidas_padrao_codigos = padrao.pop("bebidas_padrao_codigos", [])

        defaults = {
            "descricao": entrada.get("descricao", ""),
            "ativo": True,
            "criado_por": superuser,
            "atualizado_por": superuser,
            **padrao,
        }
        qualidade, created = QualidadeCafe.objects.update_or_create(
            empresa=empresa, codigo=codigo, defaults=defaults,
        )
        if created:
            totais["qualidades_criadas"] += 1
            self.stdout.write(self.style.SUCCESS(f"\n[{codigo}] Qualidade CRIADA"))
        else:
            totais["qualidades_atualizadas"] += 1
            self.stdout.write(f"\n[{codigo}] Qualidade atualizada")

        # bebidas_padrao M2M
        bebidas_padrao = self._resolver_tipos_cafe(empresa, bebidas_padrao_codigos, codigo, "bebidas_padrao")
        qualidade.bebidas_padrao.set(bebidas_padrao)

        # reset opcional
        if reset_regras:
            apagadas = qualidade.regras_preco.count()
            qualidade.regras_preco.all().delete()
            totais["regras_apagadas"] += apagadas
            if apagadas:
                self.stdout.write(f"  {apagadas} regras existentes apagadas (--reset-regras).")

        for regra_data in entrada["regras"]:
            self._processar_regra(empresa, qualidade, regra_data, superuser, totais)

    # ===== regra =====
    def _processar_regra(self, empresa, qualidade, regra_data, superuser, totais):
        regra_data = dict(regra_data)  # cópia para não mutar a constante do módulo
        modo = regra_data["modo"]
        bebidas_codigos = regra_data.pop("bebidas_aplicaveis", [])

        if modo == "PROGRESSIVA" and "valor_referencia" not in regra_data:
            campo = regra_data.get("campo_classificacao")
            attr = PROGRESSIVA_REF_FIELD.get(campo)
            if not attr:
                raise CommandError(
                    f"[{qualidade.codigo}] Regra PROGRESSIVA sem mapeamento para campo '{campo}'."
                )
            ref = getattr(qualidade, attr, None)
            if ref is None:
                raise CommandError(
                    f"[{qualidade.codigo}] Não dá pra propagar valor_referencia: "
                    f"campo '{attr}' está vazio na qualidade. Defina no padrão ou "
                    f"force valor_referencia explícito na regra."
                )
            regra_data["valor_referencia"] = Decimal(ref)

        # Chave natural por modo (para idempotência)
        if modo == "PROGRESSIVA":
            lookup = {
                "qualidade": qualidade,
                "modo": "PROGRESSIVA",
                "campo_classificacao": regra_data["campo_classificacao"],
                "intervalo_progressivo": regra_data["intervalo_progressivo"],
                "direcao_progressiva": regra_data["direcao_progressiva"],
                "valor_referencia": regra_data["valor_referencia"],
            }
        elif modo == "FAIXA":
            lookup = {
                "qualidade": qualidade,
                "modo": "FAIXA",
                "campo_classificacao": regra_data["campo_classificacao"],
                "valor_minimo": regra_data["valor_minimo"],
                "valor_maximo": regra_data["valor_maximo"],
            }
        elif modo == "BEBIDA":
            # M2M dificulta chave natural — usa descricao (única dentro da qualidade)
            lookup = {
                "qualidade": qualidade,
                "modo": "BEBIDA",
                "descricao": regra_data["descricao"],
            }
        else:
            raise CommandError(f"[{qualidade.codigo}] Modo de regra desconhecido: {modo}")

        defaults = {k: v for k, v in regra_data.items() if k not in lookup}
        defaults.setdefault("ativo", True)
        defaults.setdefault("descricao", regra_data.get("descricao", ""))
        defaults["empresa"] = empresa
        defaults["criado_por"] = superuser
        defaults["atualizado_por"] = superuser

        regra, created = RegraPrecoQualidade.objects.update_or_create(
            **lookup, defaults=defaults,
        )

        # M2M (BEBIDA mode)
        if bebidas_codigos:
            tipos = self._resolver_tipos_cafe(empresa, bebidas_codigos, qualidade.codigo, "bebidas_aplicaveis")
            regra.bebidas_aplicaveis.set(tipos)
        elif modo == "BEBIDA":
            regra.bebidas_aplicaveis.clear()

        if created:
            totais["regras_criadas"] += 1
            self.stdout.write(f"  + {modo}: {regra.descricao} → R$ {regra.ajuste_preco}")
        else:
            totais["regras_atualizadas"] += 1
            self.stdout.write(f"  ~ {modo}: {regra.descricao} → R$ {regra.ajuste_preco}")

    # ===== util =====
    def _resolver_tipos_cafe(self, empresa, codigos, qualidade_codigo, contexto):
        if not codigos:
            return []
        tipos = list(TipoCafe.objects.filter(empresa=empresa, codigo__in=codigos))
        encontrados = {t.codigo for t in tipos}
        faltando = [c for c in codigos if c not in encontrados]
        if faltando:
            raise CommandError(
                f"[{qualidade_codigo}] TipoCafe não encontrado(s) para {contexto}: {faltando}. "
                f"Rode `python manage.py setup_tipos_cafe` antes (e este comando garante os extras)."
            )
        return tipos
