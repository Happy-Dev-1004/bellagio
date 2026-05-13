"""
Serviço para expurgo automático de dados antigos.
Pode ser executado via cron job ou scheduler interno.
"""

import logging
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from django.conf import settings

from produto.models import CotacaoDolar, CotacaoBolsa, CrawlerExecucao

logger = logging.getLogger(__name__)


class ExpurgoService:
    """Serviço para limpeza automática de dados antigos."""
    
    # Configurações padrão (podem ser sobrescritas via settings)
    DEFAULT_DIAS_COTACOES = 30
    DEFAULT_DIAS_EXECUCOES = 7
    
    @classmethod
    def get_config(cls):
        """Obtém configurações de expurgo do settings ou usa padrão."""
        return {
            'dias_cotacoes': getattr(settings, 'EXPURGO_DIAS_COTACOES', cls.DEFAULT_DIAS_COTACOES),
            'dias_execucoes': getattr(settings, 'EXPURGO_DIAS_EXECUCOES', cls.DEFAULT_DIAS_EXECUCOES),
        }
    
    @classmethod
    def expurgar_cotacoes_dolar(cls, dias=None):
        """Remove cotações de dólar antigas."""
        if dias is None:
            dias = cls.get_config()['dias_cotacoes']
        
        data_corte = timezone.now() - timedelta(days=dias)
        
        try:
            with transaction.atomic():
                cotacoes = CotacaoDolar.objects.filter(data_hora__lt=data_corte)
                count = cotacoes.count()
                
                if count > 0:
                    cotacoes.delete()
                    logger.info(f'🗑️ Expurgo Dólar: {count} registros removidos (> {dias} dias)')
                else:
                    logger.debug(f'Expurgo Dólar: nenhum registro para remover')
                
                return count
        except Exception as e:
            logger.exception(f'Erro ao expurgar cotações de dólar: {e}')
            raise
    
    @classmethod
    def expurgar_cotacoes_bolsa(cls, dias=None):
        """Remove cotações de bolsa antigas."""
        if dias is None:
            dias = cls.get_config()['dias_cotacoes']
        
        data_corte = timezone.now() - timedelta(days=dias)
        
        try:
            with transaction.atomic():
                cotacoes = CotacaoBolsa.objects.filter(data_hora__lt=data_corte)
                count = cotacoes.count()
                
                if count > 0:
                    cotacoes.delete()
                    logger.info(f'🗑️ Expurgo Bolsa: {count} registros removidos (> {dias} dias)')
                else:
                    logger.debug(f'Expurgo Bolsa: nenhum registro para remover')
                
                return count
        except Exception as e:
            logger.exception(f'Erro ao expurgar cotações de bolsa: {e}')
            raise
    
    @classmethod
    def expurgar_execucoes_crawler(cls, dias=None):
        """Remove logs de execução de crawlers antigos."""
        if dias is None:
            dias = cls.get_config()['dias_execucoes']
        
        data_corte = timezone.now() - timedelta(days=dias)
        
        try:
            with transaction.atomic():
                execucoes = CrawlerExecucao.objects.filter(data_inicio__lt=data_corte)
                count = execucoes.count()
                
                if count > 0:
                    execucoes.delete()
                    logger.info(f'🗑️ Expurgo Execuções: {count} logs removidos (> {dias} dias)')
                else:
                    logger.debug(f'Expurgo Execuções: nenhum registro para remover')
                
                return count
        except Exception as e:
            logger.exception(f'Erro ao expurgar execuções de crawler: {e}')
            raise
    
    @classmethod
    def executar_expurgo_completo(cls, dias_cotacoes=None, dias_execucoes=None):
        """
        Executa expurgo completo de todos os tipos de dados.
        Retorna estatísticas do expurgo.
        """
        logger.info('🧹 Iniciando expurgo automático de dados...')
        
        resultados = {
            'inicio': timezone.now(),
            'cotacoes_dolar': 0,
            'cotacoes_bolsa': 0,
            'execucoes_crawler': 0,
            'total': 0,
            'sucesso': True,
            'erros': []
        }
        
        try:
            # Expurgar cotações de dólar
            resultados['cotacoes_dolar'] = cls.expurgar_cotacoes_dolar(dias_cotacoes)
        except Exception as e:
            resultados['erros'].append(f'Dólar: {str(e)}')
            resultados['sucesso'] = False
        
        try:
            # Expurgar cotações de bolsa
            resultados['cotacoes_bolsa'] = cls.expurgar_cotacoes_bolsa(dias_cotacoes)
        except Exception as e:
            resultados['erros'].append(f'Bolsa: {str(e)}')
            resultados['sucesso'] = False
        
        try:
            # Expurgar logs de execução
            resultados['execucoes_crawler'] = cls.expurgar_execucoes_crawler(dias_execucoes)
        except Exception as e:
            resultados['erros'].append(f'Execuções: {str(e)}')
            resultados['sucesso'] = False
        
        resultados['total'] = (
            resultados['cotacoes_dolar'] + 
            resultados['cotacoes_bolsa'] + 
            resultados['execucoes_crawler']
        )
        resultados['fim'] = timezone.now()
        resultados['duracao'] = (resultados['fim'] - resultados['inicio']).total_seconds()
        
        if resultados['sucesso']:
            logger.info(
                f'✅ Expurgo concluído: {resultados["total"]} registros removidos '
                f'(dólar: {resultados["cotacoes_dolar"]}, bolsa: {resultados["cotacoes_bolsa"]}, '
                f'execuções: {resultados["execucoes_crawler"]}) em {resultados["duracao"]:.2f}s'
            )
        else:
            logger.error(f'⚠️ Expurgo concluído com erros: {resultados["erros"]}')
        
        return resultados
    
    @classmethod
    def get_estatisticas(cls):
        """Retorna estatísticas atuais dos dados."""
        config = cls.get_config()
        data_corte_cotacoes = timezone.now() - timedelta(days=config['dias_cotacoes'])
        data_corte_execucoes = timezone.now() - timedelta(days=config['dias_execucoes'])
        
        return {
            'config': config,
            'cotacoes_dolar': {
                'total': CotacaoDolar.objects.count(),
                'a_expurgar': CotacaoDolar.objects.filter(data_hora__lt=data_corte_cotacoes).count(),
            },
            'cotacoes_bolsa': {
                'total': CotacaoBolsa.objects.count(),
                'a_expurgar': CotacaoBolsa.objects.filter(data_hora__lt=data_corte_cotacoes).count(),
            },
            'execucoes_crawler': {
                'total': CrawlerExecucao.objects.count(),
                'a_expurgar': CrawlerExecucao.objects.filter(data_inicio__lt=data_corte_execucoes).count(),
            },
        }
