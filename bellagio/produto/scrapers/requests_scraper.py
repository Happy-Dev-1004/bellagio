import logging
import requests
from bs4 import BeautifulSoup
from .base import ScraperStrategy, ScrapeResult

logger = logging.getLogger('produto.scrapers')

_DEFAULT_UA = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/120.0.0.0 Safari/537.36'
)


class RequestsScraper(ScraperStrategy):
    """Extrai valores via HTTP + BeautifulSoup (CSS selector)."""

    def can_handle(self, crawler_config) -> bool:
        return (
            crawler_config.metodo == 'HTML_SCRAPING'
            and bool(crawler_config.css_selector)
            and 'investing.com' not in crawler_config.url_origem.lower()
        )

    def scrape(self, crawler_config) -> ScrapeResult:
        session = requests.Session()
        headers = {'User-Agent': crawler_config.user_agent or _DEFAULT_UA}
        if crawler_config.headers_customizados:
            headers.update(crawler_config.headers_customizados)
        session.headers.update(headers)

        try:
            resp = session.get(crawler_config.url_origem, timeout=crawler_config.timeout_segundos)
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

        soup = BeautifulSoup(resp.content, 'html.parser')
        element = soup.select_one(crawler_config.css_selector)

        if not element:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                response_size=len(resp.content),
                error=f'Elemento não encontrado: {crawler_config.css_selector}',
            )

        raw = element.get_text(strip=True)
        logger.debug('RequestsScraper extraiu: %r de %s', raw, crawler_config.url_origem)

        return ScrapeResult(
            success=True,
            raw_value=raw,
            http_status=resp.status_code,
            response_size=len(resp.content),
        )
