import json
import logging
import requests
from datetime import timedelta
from django.utils import timezone
from .base import ScraperStrategy, ScrapeResult

logger = logging.getLogger('produto.scrapers')

_DEFAULT_UA = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/120.0.0.0 Safari/537.36'
)

_BCB_PERIOD_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
    "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
    "?@dataInicial='{inicio}'&@dataFinalCotacao='{fim}'"
    "&$orderby=dataHoraCotacao desc&$top=1&$format=json"
)


def _build_url(crawler_config) -> str:
    url = crawler_config.url_origem
    if '{{data_hoje}}' in url:
        url = url.replace('{{data_hoje}}', timezone.now().strftime('%m-%d-%Y'))
    if crawler_config.api_parametros:
        for key, value in crawler_config.api_parametros.items():
            if value == '{{data_hoje}}':
                date_str = timezone.now().strftime('%m-%d-%Y')
                url = url.replace(f'%27{{{{{key}}}}}%27', f'%27{date_str}%27')
                url = url.replace(f'{{{{{key}}}}}', date_str)
    return url


def _extract_json_path(data, json_path: str):
    """Navega pelo JSON usando um caminho como 'value[0].cotacaoVenda'."""
    if not json_path:
        return None
    current = data
    parts = []
    buf = ''
    for ch in json_path:
        if ch == '.':
            if buf:
                parts.append(buf)
                buf = ''
        else:
            buf += ch
    if buf:
        parts.append(buf)

    for part in parts:
        if '[' in part and ']' in part:
            field, rest = part.split('[', 1)
            idx = int(rest.split(']')[0])
            if field:
                current = current.get(field) if isinstance(current, dict) else None
            if current is None or not isinstance(current, list) or len(current) <= idx:
                return None
            current = current[idx]
        else:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                return None
        if current is None:
            return None
    return current


class JsonApiScraper(ScraperStrategy):
    """Extrai valores de APIs JSON (ex: Banco Central do Brasil)."""

    def can_handle(self, crawler_config) -> bool:
        return crawler_config.metodo == 'JSON_API'

    def scrape(self, crawler_config) -> ScrapeResult:
        session = requests.Session()
        headers = {
            'User-Agent': crawler_config.user_agent or _DEFAULT_UA,
            'Accept': 'application/json',
        }
        if crawler_config.headers_customizados:
            headers.update(crawler_config.headers_customizados)
        session.headers.update(headers)

        url = _build_url(crawler_config)
        logger.debug('JsonApiScraper → GET %s', url)

        try:
            resp = session.get(url, timeout=crawler_config.timeout_segundos)
        except requests.RequestException as exc:
            return ScrapeResult(success=False, error=f'Erro de requisição: {exc}')
        finally:
            session.close()

        if resp.status_code != 200:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                error=f'HTTP {resp.status_code}: {resp.reason}',
            )

        try:
            data = resp.json()
        except (json.JSONDecodeError, ValueError) as exc:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                error=f'JSON inválido: {exc}',
            )

        raw = _extract_json_path(data, crawler_config.json_path)

        # Fallback BCB: quando endpoint do dia retorna vazio (feriado/fim de semana)
        if raw is None and 'olinda.bcb.gov.br' in url and 'CotacaoDolarDia' in url:
            raw = self._bcb_periodo_fallback(session, crawler_config)

        if raw is None:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                error=f'Valor não encontrado no caminho JSON: {crawler_config.json_path}',
            )

        logger.debug('JsonApiScraper extraiu: %r', raw)
        return ScrapeResult(
            success=True,
            raw_value=str(raw),
            http_status=resp.status_code,
            response_size=len(resp.content),
        )

    def _bcb_periodo_fallback(self, session, crawler_config):
        """Consulta os últimos 7 dias quando o endpoint do dia está vazio."""
        hoje = timezone.now()
        fallback_url = _BCB_PERIOD_URL.format(
            inicio=(hoje - timedelta(days=7)).strftime('%m-%d-%Y'),
            fim=hoje.strftime('%m-%d-%Y'),
        )
        logger.info('BCB fallback: consultando período → %s', fallback_url)
        try:
            resp = session.get(fallback_url, timeout=crawler_config.timeout_segundos)
            if resp.status_code == 200:
                data = resp.json()
                path = crawler_config.json_path or 'value[0].cotacaoVenda'
                return _extract_json_path(data, path) or _extract_json_path(data, 'value[0].cotacaoVenda')
        except Exception as exc:
            logger.warning('BCB fallback falhou: %s', exc)
        return None
