from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class ScrapeResult:
    success: bool
    raw_value: str = ''
    processed_value: Decimal | None = None
    http_status: int | None = None
    response_size: int | None = None
    error: str | None = None
    log: str = ''


class ScraperStrategy(ABC):
    """Contrato para todas as estratégias de scraping."""

    @abstractmethod
    def can_handle(self, crawler_config) -> bool:
        """Retorna True se esta estratégia sabe lidar com o CrawlerConfig dado."""
        ...

    @abstractmethod
    def scrape(self, crawler_config) -> ScrapeResult:
        """Executa a extração e retorna um ScrapeResult."""
        ...
