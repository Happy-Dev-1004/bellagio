import time
import logging
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from .base import ScraperStrategy, ScrapeResult

logger = logging.getLogger('produto.scrapers')

_CSS_FALLBACKS = [
    '[data-test="instrument-price-last"]',
    '#last_last',
    'div[data-test="instrument-price"] [data-test="instrument-price-last"]',
    'span[data-test*="price"]',
    '[class*="instrument-price"] span',
]

_INVESTING_TIMEOUT_MIN = 60


class SeleniumScraper(ScraperStrategy):
    """Fallback Selenium para sites com conteúdo JavaScript pesado."""

    def can_handle(self, crawler_config) -> bool:
        # Último recurso — aceita tudo que os outros não consigam tratar
        return True

    def scrape(self, crawler_config) -> ScrapeResult:
        from produto.webdriver_pool import get_global_pool

        pool = get_global_pool()
        timeout = crawler_config.timeout_segundos
        if 'investing.com' in crawler_config.url_origem.lower():
            timeout = max(_INVESTING_TIMEOUT_MIN, timeout)

        try:
            with pool.get_driver() as driver:
                logger.debug('SeleniumScraper → %s', crawler_config.url_origem)
                driver.get(crawler_config.url_origem)

                if 'investing.com' in crawler_config.url_origem.lower():
                    time.sleep(1.5)

                # Tenta aceitar banner de cookies
                try:
                    btn = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.ID, 'onetrust-accept-btn-handler'))
                    )
                    btn.click()
                except Exception:
                    pass  # sem banner, continua

                selectors = list(filter(None, [crawler_config.css_selector])) + _CSS_FALLBACKS
                raw = ''
                for selector in selectors:
                    try:
                        elem = WebDriverWait(driver, min(12, timeout)).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                        )
                        raw = (elem.text or '').strip() or (elem.get_attribute('innerText') or '').strip()
                        if raw:
                            logger.debug('Selenium selector %r → %r', selector, raw)
                            break
                    except Exception:
                        continue

                # Tenta XPath se configurado e CSS não encontrou
                if not raw and crawler_config.xpath_selector:
                    try:
                        elem = WebDriverWait(driver, min(12, timeout)).until(
                            EC.presence_of_element_located((By.XPATH, crawler_config.xpath_selector))
                        )
                        raw = (elem.text or '').strip() or (elem.get_attribute('innerText') or '').strip()
                        if raw:
                            logger.debug('Selenium xpath → %r', raw)
                    except Exception:
                        pass

                if not raw:
                    return ScrapeResult(
                        success=False,
                        error=f'Elemento não encontrado em {timeout}s (Selenium)',
                    )

                logger.info('SeleniumScraper extraiu: %r', raw)
                return ScrapeResult(success=True, raw_value=raw)

        except TimeoutException:
            return ScrapeResult(success=False, error='Timeout aguardando elemento (Selenium)')
        except WebDriverException as exc:
            return ScrapeResult(success=False, error=f'WebDriver error: {exc}')
        except Exception as exc:
            logger.exception('Erro inesperado no SeleniumScraper')
            return ScrapeResult(success=False, error=str(exc))
