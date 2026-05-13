import logging

from celery import shared_task

logger = logging.getLogger('produto.tasks')


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    queue='crawlers',
    name='produto.tasks.executar_crawler',
)
def executar_crawler(self, crawler_id: str):
    """Executa um CrawlerConfig dado seu UUID. Retentativas automáticas com backoff."""
    from produto.models import CrawlerConfig
    from produto.crawler_service import CrawlerService

    try:
        crawler = CrawlerConfig.objects.get(id=crawler_id, ativo=True)
        logger.info('Iniciando crawler %s (%s)', crawler.nome, crawler_id)
        service = CrawlerService()
        resultado = service.executar_crawler(crawler)
        logger.info('Crawler %s concluído: %s', crawler.nome, resultado)
        return {'status': 'sucesso', 'crawler': crawler.nome}
    except CrawlerConfig.DoesNotExist:
        logger.warning('Crawler %s não encontrado ou inativo', crawler_id)
        return {'status': 'ignorado', 'motivo': 'nao_encontrado'}
    except Exception as exc:
        logger.exception('Erro no crawler %s: %s', crawler_id, exc)
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


@shared_task(
    queue='crawlers',
    name='produto.tasks.disparar_crawlers_agendados',
)
def disparar_crawlers_agendados():
    """Dispara tasks individuais para cada crawler ativo que pode executar agora."""
    from produto.models import CrawlerAgendamento

    agendamentos = (
        CrawlerAgendamento.objects.filter(status='ATIVO')
        .select_related('crawler')
    )

    disparados = 0
    for ag in agendamentos:
        if ag.pode_executar_agora():
            executar_crawler.delay(str(ag.crawler.id))
            disparados += 1
            logger.info('Task disparada para crawler: %s', ag.crawler.nome)

    logger.info('Total de crawlers disparados: %d', disparados)
    return {'disparados': disparados}


@shared_task(
    queue='default',
    name='produto.tasks.expurgo_cotacoes',
)
def expurgo_cotacoes(dias: int = 7, tipo: str = 'ambos', dias_noticias: int = 30):
    """Remove cotações e notícias antigas do banco.

    tipo: 'dolar' | 'bolsa' | 'ambos' (cotações) | 'noticias' | 'tudo' (tudo acima)
    dias: retenção de CotacaoDolar e CotacaoBolsa (padrão 7 — gráficos usam só 24h)
    dias_noticias: retenção de NoticiaCafe (padrão 30)
    """
    from django.utils import timezone
    from datetime import timedelta
    from produto.models import CotacaoDolar, CotacaoBolsa, NoticiaCafe

    limite_cotacoes = timezone.now() - timedelta(days=dias)
    limite_noticias = timezone.now() - timedelta(days=dias_noticias)
    resultado = {}

    if tipo in ('dolar', 'ambos', 'tudo'):
        count, _ = CotacaoDolar.objects.filter(data_hora__lt=limite_cotacoes).delete()
        resultado['dolar_removidos'] = count
        logger.info('Expurgo dólar: %d registros removidos (>%d dias)', count, dias)

    if tipo in ('bolsa', 'ambos', 'tudo'):
        count, _ = CotacaoBolsa.objects.filter(data_hora__lt=limite_cotacoes).delete()
        resultado['bolsa_removidos'] = count
        logger.info('Expurgo bolsa: %d registros removidos (>%d dias)', count, dias)

    if tipo in ('noticias', 'tudo'):
        count, _ = NoticiaCafe.objects.filter(data_publicacao__lt=limite_noticias).delete()
        resultado['noticias_removidas'] = count
        logger.info('Expurgo notícias: %d registros removidos (>%d dias)', count, dias_noticias)

    return resultado
