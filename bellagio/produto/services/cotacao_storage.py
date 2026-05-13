import logging
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger('produto.scrapers')

_STEP = {
    'DOLAR': Decimal('0.0001'),
    'BOLSA': Decimal('0.01'),
}


class CotacaoStorage:
    """Persiste cotações no banco com deduplicação e lock otimista."""

    def save(self, tipo: str, valor: Decimal, empresa, usuario) -> dict:
        """
        Salva cotação se o valor for diferente do último registrado.
        Retorna dict com: criada (bool), cotacao_dolar/cotacao_bolsa (instância ou None), ignorada (bool).
        """
        from produto.models import CotacaoDolar, CotacaoBolsa

        step = _STEP.get(tipo)
        if step is None:
            return {'criada': False, 'ignorada': False, 'erro': f'Tipo inválido: {tipo}'}

        valor_pad = valor.quantize(step, rounding=ROUND_HALF_UP)
        agora = timezone.now()

        model_map = {
            'DOLAR': (CotacaoDolar, 'cotacao_dolar'),
            'BOLSA': (CotacaoBolsa, 'cotacao_bolsa'),
        }
        Model, key = model_map[tipo]

        try:
            with transaction.atomic():
                ultima = (
                    Model.objects.select_for_update()
                    .filter(empresa=empresa)
                    .order_by('-data_hora')
                    .first()
                )

                if ultima and ultima.valor == valor_pad:
                    logger.debug('Cotação %s ignorada (valor idêntico: %s)', tipo, valor_pad)
                    return {'criada': False, 'ignorada': True, key: ultima}

                cotacao = Model.objects.create(
                    data_hora=agora,
                    valor=valor_pad,
                    empresa=empresa,
                    criado_por=usuario,
                    atualizado_por=usuario,
                    observacoes='Atualizado automaticamente via crawler',
                )
                logger.info('Cotação %s criada: %s em %s', tipo, valor_pad, agora)
                return {'criada': True, 'ignorada': False, key: cotacao}

        except Exception as exc:
            logger.exception('Erro ao salvar cotação %s', tipo)
            return {'criada': False, 'ignorada': False, 'erro': str(exc)}
