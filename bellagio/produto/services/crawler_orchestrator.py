import logging
import time
from produto.scrapers import InvestingScraper, JsonApiScraper, RequestsScraper, SeleniumScraper
from produto.scrapers.base import ScrapeResult
from produto.services.value_processor import ValueProcessor
from produto.services.cotacao_storage import CotacaoStorage

logger = logging.getLogger('produto.scrapers')


class CrawlerOrchestrator:
    """
    Orquestra a execução de crawlers escolhendo a estratégia adequada
    e delegando persistência ao CotacaoStorage.

    Ordem de preferência:
      1. InvestingScraper  — específico para Investing.com
      2. JsonApiScraper    — APIs JSON (BCB, etc.)
      3. RequestsScraper   — HTML + CSS selector (rápido)
      4. SeleniumScraper   — fallback pesado (JS-heavy)
    """

    def __init__(self):
        self._strategies = [
            InvestingScraper(),
            JsonApiScraper(),
            RequestsScraper(),
            SeleniumScraper(),
        ]
        self._processor = ValueProcessor()
        self._storage = CotacaoStorage()

    def executar(self, crawler_config, execucao):
        """
        Executa o crawler usando a primeira estratégia capaz de lidar com o config.
        Atualiza o objeto `execucao` com os resultados e persiste a cotação se bem-sucedido.
        """
        inicio = time.time()

        strategy = next(
            (s for s in self._strategies if s.can_handle(crawler_config)),
            None,
        )

        if strategy is None:
            execucao.status = 'ERRO'
            execucao.erro_detalhado = 'Nenhuma estratégia disponível para este crawler'
            execucao.save()
            return execucao

        logger.info(
            'Crawler %s → estratégia %s',
            crawler_config.nome,
            type(strategy).__name__,
        )

        result: ScrapeResult = strategy.scrape(crawler_config)

        execucao.tempo_execucao_ms = int((time.time() - inicio) * 1000)
        if result.http_status:
            execucao.codigo_http = result.http_status
        if result.response_size:
            execucao.tamanho_resposta = result.response_size

        if not result.success:
            execucao.status = 'ERRO'
            execucao.erro_detalhado = result.error or 'Falha na extração'
            execucao.log_execucao = result.log
            execucao.save()
            return execucao

        # Processar valor
        valor, erro = self._processor.process(result.raw_value, crawler_config)
        if erro:
            execucao.status = 'ERRO'
            execucao.erro_detalhado = erro
            execucao.valor_extraido = result.raw_value
            execucao.save()
            return execucao

        # Persistir cotação
        storage_result = self._storage.save(
            tipo=crawler_config.tipo,
            valor=valor,
            empresa=crawler_config.empresa,
            usuario=crawler_config.criado_por,
        )

        execucao.status = 'SUCESSO'
        execucao.valor_extraido = result.raw_value
        execucao.valor_processado = valor
        execucao.cotacao_criada = storage_result.get('criada', False)
        execucao.log_execucao = result.log or f'Valor: {result.raw_value} → {valor}'

        if storage_result.get('cotacao_dolar'):
            execucao.cotacao_dolar = storage_result['cotacao_dolar']
        if storage_result.get('cotacao_bolsa'):
            execucao.cotacao_bolsa = storage_result['cotacao_bolsa']

        execucao.save()
        return execucao
