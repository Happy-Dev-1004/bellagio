import re
import logging
import requests
from bs4 import BeautifulSoup
from .base import ScraperStrategy, ScrapeResult

logger = logging.getLogger('produto.scrapers')

_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'pt-BR,pt;q=0.8,en-US;q=0.5,en;q=0.3',
    'Accept-Encoding': 'gzip, deflate',
    'DNT': '1',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Cache-Control': 'max-age=0',
}

_CSS_SELECTORS = [
    '[data-test="instrument-price-last"]',
    '.text-5xl',
    '[class*="instrument-price"]',
    '[class*="price-last"]',
    'span[data-test*="price"]',
]

_COFFEE_PRICE_MIN = 200.0
_COFFEE_PRICE_MAX = 600.0

_YAHOO_BASE_URL = 'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1m'

# Símbolo Yahoo Finance por tipo de crawler
_YAHOO_SYMBOLS = {
    'BOLSA': 'KC=F',     # Café arábica futuros
    'DOLAR': 'USDBRL=X', # Dólar / Real
}


class InvestingScraper(ScraperStrategy):
    """Cotações de café/dólar. Fonte primária: Yahoo Finance (API JSON estável).
    Fallback: HTML do Investing.com quando Yahoo falha ou o tipo não está mapeado."""

    def can_handle(self, crawler_config) -> bool:
        return 'investing.com' in crawler_config.url_origem.lower()

    def scrape(self, crawler_config) -> ScrapeResult:
        session = requests.Session()
        session.headers.update(_HEADERS)

        try:
            yahoo_result = self._scrape_yahoo(session, crawler_config)
            if yahoo_result is not None:
                return yahoo_result

            return self._scrape_investing_html(session, crawler_config)
        finally:
            session.close()

    def _scrape_yahoo(self, session: requests.Session, crawler_config) -> ScrapeResult | None:
        """Tenta Yahoo Finance. Retorna ScrapeResult em caso de sucesso, None para acionar fallback."""
        symbol = _YAHOO_SYMBOLS.get(crawler_config.tipo)
        if not symbol:
            logger.info('Sem símbolo Yahoo para tipo %s — indo direto para HTML', crawler_config.tipo)
            return None

        url = _YAHOO_BASE_URL.format(symbol=symbol)
        try:
            resp = session.get(url, timeout=10, headers={**_HEADERS, 'Accept': 'application/json'})
        except requests.RequestException as exc:
            logger.warning('Yahoo Finance falhou (%s): %s', symbol, exc)
            return None

        if resp.status_code != 200:
            logger.warning('Yahoo Finance retornou HTTP %s para %s', resp.status_code, symbol)
            return None

        try:
            data = resp.json()
        except ValueError as exc:
            logger.warning('Yahoo Finance retornou JSON inválido: %s', exc)
            return None

        result = (data or {}).get('chart', {}).get('result', [])
        if not result:
            return None

        price = result[0].get('meta', {}).get('regularMarketPrice')
        if not price:
            closes = result[0].get('indicators', {}).get('quote', [{}])[0].get('close', [])
            price = next((v for v in reversed(closes) if isinstance(v, (int, float))), None)

        if not price:
            return None

        logger.info('Yahoo Finance (%s) → %s', symbol, price)
        return ScrapeResult(
            success=True,
            raw_value=str(price),
            http_status=resp.status_code,
            response_size=len(resp.content),
            log=f'Fonte: Yahoo Finance ({symbol})',
        )

    def _scrape_investing_html(self, session: requests.Session, crawler_config) -> ScrapeResult:
        """Fallback: scraping HTML do Investing.com."""
        try:
            resp = session.get(crawler_config.url_origem, timeout=15)
        except requests.RequestException as exc:
            return ScrapeResult(
                success=False,
                error=f'Yahoo indisponível e Investing.com falhou: {exc}',
                log='Fonte: Investing.com (Yahoo indisponível)',
            )

        if resp.status_code != 200:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                error=f'Yahoo indisponível e Investing.com retornou HTTP {resp.status_code}: {resp.reason}',
                log='Fonte: Investing.com (Yahoo indisponível)',
            )

        soup = BeautifulSoup(resp.content, 'html.parser')
        raw = self._try_css_selectors(soup) or self._try_regex(resp.text)

        if not raw:
            return ScrapeResult(
                success=False,
                http_status=resp.status_code,
                error='Preço não encontrado no Investing.com (Yahoo também indisponível)',
                log='Fonte: Investing.com (Yahoo indisponível)',
            )

        logger.info('InvestingScraper HTML extraiu: %r de %s', raw, crawler_config.url_origem)
        return ScrapeResult(
            success=True,
            raw_value=raw,
            http_status=resp.status_code,
            response_size=len(resp.content),
            log='Fonte: Investing.com (HTML fallback)',
        )

    def _try_css_selectors(self, soup: BeautifulSoup) -> str | None:
        for selector in _CSS_SELECTORS:
            elements = soup.select(selector)
            if elements:
                value = elements[0].get_text().strip()
                logger.debug('Selector %r → %r', selector, value)
                return value
        return None

    def _try_regex(self, html: str) -> str | None:
        prices = re.findall(r'\b\d{3}[.,]\d{2}\b', html)
        valid = [
            p for p in prices
            if _COFFEE_PRICE_MIN <= float(p.replace(',', '.')) <= _COFFEE_PRICE_MAX
        ]
        if valid:
            logger.debug('Regex encontrou preço: %r', valid[0])
            return valid[0]
        return None
