import re
import logging
from decimal import Decimal, InvalidOperation

logger = logging.getLogger('produto.scrapers')


class ValueProcessor:
    """Normaliza e valida valores extraídos pelo scraper."""

    def process(self, raw_value: str, crawler_config) -> tuple[Decimal | None, str | None]:
        """
        Converte raw_value para Decimal aplicando validações do CrawlerConfig.
        Retorna (valor_decimal, erro) — um deles será None.
        """
        try:
            clean = re.sub(r'[^\d.,+-]', '', raw_value)

            if ',' in clean and '.' in clean:
                # Formato brasileiro: 1.234,56 → 1234.56
                clean = clean.replace('.', '').replace(',', '.')
            elif ',' in clean:
                # Só vírgula: 1234,56 → 1234.56
                clean = clean.replace(',', '.')

            if crawler_config.regex_validacao:
                if not re.match(crawler_config.regex_validacao, raw_value):
                    return None, f'Valor não passou na validação regex: {raw_value}'

            value = Decimal(clean)

            if crawler_config.valor_minimo and value < crawler_config.valor_minimo:
                return None, f'Valor abaixo do mínimo: {value} < {crawler_config.valor_minimo}'

            if crawler_config.valor_maximo and value > crawler_config.valor_maximo:
                return None, f'Valor acima do máximo: {value} > {crawler_config.valor_maximo}'

            return value, None

        except (InvalidOperation, ValueError) as exc:
            return None, f'Erro ao converter valor "{raw_value}": {exc}'
