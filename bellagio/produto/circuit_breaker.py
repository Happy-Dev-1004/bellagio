"""
Circuit Breaker para crawlers.
Pausa automaticamente crawlers após falhas consecutivas para evitar consumo de recursos.
"""

import logging
from datetime import datetime, timedelta
from django.utils import timezone
from django.db import transaction

logger = logging.getLogger(__name__)


class CircuitBreaker:
    """
    Circuit Breaker para controlar execução de crawlers com falhas.
    
    Estados:
    - CLOSED: Normal, execuções permitidas
    - OPEN: Bloqueado após falhas consecutivas, aguarda timeout
    - HALF_OPEN: Período de teste após timeout
    """
    
    # Configurações padrão
    FALHAS_CONSECUTIVAS_LIMITE = 3
    TIMEOUT_MINUTOS = 2
    MAX_TENTATIVAS_HALF_OPEN = 1
    
    # Tempo máximo antes de auto-reset forçado (2 horas)
    AUTO_RESET_TIMEOUT_MINUTOS = 120
    
    def __init__(self, agendamento):
        """
        Inicializa o circuit breaker para um agendamento.
        
        Args:
            agendamento: Instância de CrawlerAgendamento
        """
        self.agendamento = agendamento
    
    def pode_executar(self):
        """
        Verifica se o agendamento pode ser executado baseado no estado do circuit breaker.
        
        Returns:
            bool: True se pode executar, False caso contrário
        """
        # Se não está ativo, não executa
        if self.agendamento.status != 'ATIVO':
            return False
        
        # Verificar estado do circuit breaker
        estado = self._get_estado()
        
        if estado == 'CLOSED':
            # Estado normal, pode executar
            return True
        
        elif estado == 'OPEN':
            # Verificar se já passou o timeout
            if self._timeout_expirado():
                logger.info(f"⚡ Circuit breaker {self.agendamento.nome}: OPEN -> HALF_OPEN (timeout expirado)")
                self._set_estado('HALF_OPEN')
                return True
            else:
                tempo_restante = self._tempo_restante_timeout()
                logger.debug(f"🚫 Circuit breaker {self.agendamento.nome}: OPEN (aguardar {tempo_restante}s)")
                return False
        
        elif estado == 'HALF_OPEN':
            # Permitir uma tentativa de teste
            logger.info(f"🔄 Circuit breaker {self.agendamento.nome}: HALF_OPEN (tentativa de recuperação)")
            return True
        
        return False
    
    def registrar_sucesso(self):
        """Registra uma execução bem-sucedida."""
        estado = self._get_estado()
        
        with transaction.atomic():
            # Resetar contadores de falha
            self.agendamento.circuit_breaker_falhas_consecutivas = 0
            self.agendamento.circuit_breaker_ultimo_erro = None
            
            if estado in ['OPEN', 'HALF_OPEN']:
                logger.info(f"✅ Circuit breaker {self.agendamento.nome}: {estado} -> CLOSED (recuperado)")
                self._set_estado('CLOSED')
            
            self.agendamento.save()
    
    def registrar_falha(self, mensagem_erro=""):
        """
        Registra uma falha de execução e atualiza o estado do circuit breaker.
        
        Args:
            mensagem_erro: Descrição do erro ocorrido
        """
        estado_atual = self._get_estado()
        
        with transaction.atomic():
            # Incrementar contador de falhas
            falhas = (self.agendamento.circuit_breaker_falhas_consecutivas or 0) + 1
            self.agendamento.circuit_breaker_falhas_consecutivas = falhas
            self.agendamento.circuit_breaker_ultimo_erro = timezone.now()
            
            logger.warning(f"❌ Circuit breaker {self.agendamento.nome}: Falha {falhas}/{self.FALHAS_CONSECUTIVAS_LIMITE}")
            
            if estado_atual == 'HALF_OPEN':
                # Falhou durante teste de recuperação, volta para OPEN
                logger.error(f"🔴 Circuit breaker {self.agendamento.nome}: HALF_OPEN -> OPEN (falha na recuperação)")
                self._set_estado('OPEN')
                self.agendamento.circuit_breaker_aberto_em = timezone.now()
                
            elif falhas >= self.FALHAS_CONSECUTIVAS_LIMITE:
                # Atingiu limite de falhas, abre o circuit breaker
                logger.error(
                    f"🔴 Circuit breaker {self.agendamento.nome}: CLOSED -> OPEN "
                    f"({falhas} falhas consecutivas, pausado por {self.TIMEOUT_MINUTOS} min)"
                )
                self._set_estado('OPEN')
                self.agendamento.circuit_breaker_aberto_em = timezone.now()
            
            self.agendamento.save()
    
    def resetar(self):
        """Reseta o circuit breaker para o estado inicial."""
        with transaction.atomic():
            logger.info(f"🔄 Circuit breaker {self.agendamento.nome}: RESET manual")
            self.agendamento.circuit_breaker_estado = 'CLOSED'
            self.agendamento.circuit_breaker_falhas_consecutivas = 0
            self.agendamento.circuit_breaker_aberto_em = None
            self.agendamento.circuit_breaker_ultimo_erro = None
            self.agendamento.save()
    
    def _get_estado(self):
        """Retorna o estado atual do circuit breaker."""
        return getattr(self.agendamento, 'circuit_breaker_estado', 'CLOSED') or 'CLOSED'
    
    def _set_estado(self, estado):
        """Define o estado do circuit breaker."""
        self.agendamento.circuit_breaker_estado = estado
    
    def _timeout_expirado(self):
        """Verifica se o timeout do circuit breaker expirou."""
        aberto_em = self.agendamento.circuit_breaker_aberto_em
        if not aberto_em:
            return True
        
        tempo_decorrido = timezone.now() - aberto_em
        return tempo_decorrido >= timedelta(minutes=self.TIMEOUT_MINUTOS)
    
    def _tempo_restante_timeout(self):
        """Retorna o tempo restante do timeout em segundos."""
        aberto_em = self.agendamento.circuit_breaker_aberto_em
        if not aberto_em:
            return 0
        
        tempo_decorrido = timezone.now() - aberto_em
        tempo_timeout = timedelta(minutes=self.TIMEOUT_MINUTOS)
        tempo_restante = tempo_timeout - tempo_decorrido
        
        return max(0, int(tempo_restante.total_seconds()))
    
    def get_status(self):
        """
        Retorna informações sobre o estado atual do circuit breaker.
        
        Returns:
            dict: Dicionário com informações de status
        """
        estado = self._get_estado()
        
        status = {
            'estado': estado,
            'falhas_consecutivas': self.agendamento.circuit_breaker_falhas_consecutivas or 0,
            'limite_falhas': self.FALHAS_CONSECUTIVAS_LIMITE,
            'pode_executar': self.pode_executar(),
        }
        
        if estado == 'OPEN':
            status['aberto_em'] = self.agendamento.circuit_breaker_aberto_em
            status['tempo_restante_segundos'] = self._tempo_restante_timeout()
        
        if self.agendamento.circuit_breaker_ultimo_erro:
            status['ultimo_erro'] = self.agendamento.circuit_breaker_ultimo_erro
        
        return status


class CircuitBreakerManager:
    """Gerenciador centralizado de circuit breakers."""
    
    @staticmethod
    def get_circuit_breaker(agendamento):
        """
        Obtém ou cria um circuit breaker para um agendamento.
        
        Args:
            agendamento: Instância de CrawlerAgendamento
            
        Returns:
            CircuitBreaker: Instância do circuit breaker
        """
        return CircuitBreaker(agendamento)
    
    @staticmethod
    def resetar_todos():
        """Reseta todos os circuit breakers do sistema."""
        from produto.models import CrawlerAgendamento
        
        count = 0
        for agendamento in CrawlerAgendamento.objects.filter(status='ATIVO'):
            cb = CircuitBreaker(agendamento)
            if cb._get_estado() != 'CLOSED':
                cb.resetar()
                count += 1
        
        logger.info(f"🔄 {count} circuit breakers resetados")
        return count
    
    @staticmethod
    def get_estatisticas():
        """
        Retorna estatísticas gerais dos circuit breakers.
        
        Returns:
            dict: Estatísticas agregadas
        """
        from produto.models import CrawlerAgendamento
        
        agendamentos = CrawlerAgendamento.objects.filter(status='ATIVO')
        
        stats = {
            'total': agendamentos.count(),
            'closed': 0,
            'open': 0,
            'half_open': 0,
            'com_falhas': 0,
        }
        
        for agendamento in agendamentos:
            estado = getattr(agendamento, 'circuit_breaker_estado', 'CLOSED') or 'CLOSED'
            stats[estado.lower()] = stats.get(estado.lower(), 0) + 1
            
            if (agendamento.circuit_breaker_falhas_consecutivas or 0) > 0:
                stats['com_falhas'] += 1
        
        return stats
