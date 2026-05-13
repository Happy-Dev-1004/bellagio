#!/usr/bin/env python3
"""
Pool de WebDrivers reutilizáveis para reduzir consumo de memória.
Mantém instâncias ativas por 5 minutos e as reutiliza entre execuções.
"""

import time
import logging
import threading
import tempfile
import shutil
from contextlib import contextmanager
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

logger = logging.getLogger(__name__)


class WebDriverInstance:
    """Representa uma instância de WebDriver no pool."""
    
    def __init__(self, driver, tmp_dir):
        self.driver = driver
        self.tmp_dir = tmp_dir
        self.created_at = time.time()
        self.last_used = time.time()
        self.use_count = 0
        self.in_use = False
        
    def is_expired(self, max_age=300):
        """Verifica se o driver expirou (padrão: 5 minutos)."""
        return (time.time() - self.created_at) > max_age
    
    def is_stale(self, max_idle=180):
        """Verifica se o driver está ocioso há muito tempo (padrão: 3 minutos)."""
        return (time.time() - self.last_used) > max_idle
    
    def mark_used(self):
        """Marca como usado."""
        self.last_used = time.time()
        self.use_count += 1
    
    def cleanup(self):
        """Limpa recursos do driver."""
        try:
            if self.driver:
                self.driver.quit()
                logger.debug(f"🧹 WebDriver finalizado (usos: {self.use_count})")
        except Exception as e:
            logger.warning(f"⚠️ Erro ao finalizar driver: {e}")
        
        try:
            if self.tmp_dir:
                shutil.rmtree(self.tmp_dir, ignore_errors=True)
                logger.debug(f"🧹 Diretório temporário removido")
        except Exception as e:
            logger.warning(f"⚠️ Erro ao remover diretório temporário: {e}")


class WebDriverPool:
    """Pool de WebDrivers reutilizáveis com gestão automática de ciclo de vida."""
    
    def __init__(self, max_drivers=2, max_age=300, max_idle=180):
        self.max_drivers = max_drivers
        self.max_age = max_age  # Tempo máximo de vida (segundos)
        self.max_idle = max_idle  # Tempo máximo ocioso (segundos)
        self.pool = []
        self.lock = threading.Lock()
        self._cleanup_thread = None
        self._start_cleanup_thread()
        logger.info(f"🏊 WebDriverPool criado (max: {max_drivers}, idade: {max_age}s, ocioso: {max_idle}s)")
    
    def _start_cleanup_thread(self):
        """Inicia thread de limpeza automática."""
        if self._cleanup_thread and self._cleanup_thread.is_alive():
            return
        
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            name="WebDriverPoolCleanup",
            daemon=True
        )
        self._cleanup_thread.start()
    
    def _cleanup_loop(self):
        """Loop de limpeza automática (roda a cada 30 segundos)."""
        while True:
            try:
                time.sleep(30)
                self._cleanup_expired_drivers()
            except Exception as e:
                logger.error(f"❌ Erro no loop de limpeza: {e}")
    
    def _cleanup_expired_drivers(self):
        """Remove drivers expirados ou ociosos."""
        with self.lock:
            to_remove = []
            
            for instance in self.pool:
                if instance.in_use:
                    continue
                
                if instance.is_expired(self.max_age):
                    logger.info(f"⏰ Driver expirado (idade: {int(time.time() - instance.created_at)}s)")
                    to_remove.append(instance)
                elif instance.is_stale(self.max_idle):
                    logger.info(f"💤 Driver ocioso (idle: {int(time.time() - instance.last_used)}s)")
                    to_remove.append(instance)
            
            for instance in to_remove:
                self.pool.remove(instance)
                instance.cleanup()
            
            if to_remove:
                logger.info(f"🧹 {len(to_remove)} driver(s) removido(s) - Pool: {len(self.pool)}/{self.max_drivers}")
    
    def _create_driver(self):
        """Cria nova instância de WebDriver otimizada."""
        chrome_options = Options()
        
        # Otimizações EXTREMAS de memória para ambientes containerizados (Render)
        chrome_options.add_argument('--headless=new')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-setuid-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-software-rasterizer')
        chrome_options.add_argument('--remote-debugging-port=9222')
        
        # Opções agressivas para reduzir consumo de memória
        chrome_options.add_argument('--no-zygote')
        chrome_options.add_argument('--single-process')  # Crítico: reduz processos
        chrome_options.add_argument('--disable-renderer-backgrounding')
        chrome_options.add_argument('--disable-background-networking')
        chrome_options.add_argument('--disable-background-timer-throttling')
        chrome_options.add_argument('--disable-backgrounding-occluded-windows')
        chrome_options.add_argument('--disable-breakpad')
        chrome_options.add_argument('--disable-component-update')
        chrome_options.add_argument('--disable-default-apps')
        chrome_options.add_argument('--disable-hang-monitor')
        chrome_options.add_argument('--disable-ipc-flooding-protection')
        chrome_options.add_argument('--disable-prompt-on-repost')
        chrome_options.add_argument('--disable-sync')
        chrome_options.add_argument('--metrics-recording-only')
        chrome_options.add_argument('--no-first-run')
        
        # Limites explícitos de memória (CRÍTICO para Render)
        chrome_options.add_argument('--max-old-space-size=256')  # Limita heap V8
        chrome_options.add_argument('--js-flags=--max-old-space-size=256')
        chrome_options.add_argument('--disable-features=NetworkService,NetworkServiceInProcess')
        chrome_options.add_argument('--disable-features=VizDisplayCompositor')
        
        # Desabilitar imagens e CSS para maior velocidade (50% mais rápido)
        prefs = {
            'profile.managed_default_content_settings.images': 2,  # Bloquear imagens
            'profile.managed_default_content_settings.stylesheets': 2,  # Bloquear CSS
            'profile.managed_default_content_settings.cookies': 2,
            'profile.managed_default_content_settings.javascript': 1,  # Permitir JS
            'disk-cache-size': 4096,  # Cache pequeno
        }
        chrome_options.add_experimental_option('prefs', prefs)
        
        # Otimizações adicionais
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_argument('--window-size=1280,720')
        chrome_options.add_argument('--disable-logging')
        chrome_options.add_argument('--log-level=3')
        chrome_options.add_argument('--silent')
        chrome_options.add_argument('--disable-notifications')
        chrome_options.add_argument('--disable-popup-blocking')
        
        # Diretório temporário para user data
        tmp_dir = tempfile.mkdtemp(prefix='chrome_driver_')
        chrome_options.add_argument(f'--user-data-dir={tmp_dir}')
        
        # User agent realista
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            driver = webdriver.Chrome(options=chrome_options)
            driver.set_page_load_timeout(30)  # Aumentado para ambientes lentos
            driver.implicitly_wait(8)  # Aumentado para maior tolerância
            
            logger.debug(f"✅ Novo WebDriver criado (tmp: {tmp_dir})")
            return WebDriverInstance(driver, tmp_dir)
            
        except Exception as e:
            logger.error(f"❌ Erro ao criar WebDriver: {e}")
            # Limpar diretório temporário em caso de erro
            try:
                shutil.rmtree(tmp_dir, ignore_errors=True)
            except:
                pass
            raise
    
    @contextmanager
    def get_driver(self):
        """Context manager para obter driver do pool."""
        instance = None
        
        try:
            # Tentar obter driver disponível do pool
            with self.lock:
                available = [i for i in self.pool if not i.in_use and not i.is_expired(self.max_age)]
                
                if available:
                    instance = available[0]
                    instance.in_use = True
                    instance.mark_used()
                    logger.debug(f"♻️ Driver reutilizado (usos: {instance.use_count}, pool: {len(self.pool)})")
                elif len(self.pool) < self.max_drivers:
                    instance = self._create_driver()
                    instance.in_use = True
                    self.pool.append(instance)
                    logger.info(f"➕ Novo driver adicionado ao pool ({len(self.pool)}/{self.max_drivers})")
                else:
                    # Pool cheio, aguardar um pouco
                    logger.warning(f"⏳ Pool cheio ({self.max_drivers}), aguardando...")
            
            # Se pool estava cheio, tentar novamente após aguardar
            if not instance:
                time.sleep(1)
                with self.lock:
                    available = [i for i in self.pool if not i.in_use]
                    if available:
                        instance = available[0]
                        instance.in_use = True
                        instance.mark_used()
                        logger.debug(f"♻️ Driver reutilizado após espera")
                    else:
                        # Última tentativa: criar temporário fora do pool
                        logger.warning("⚠️ Criando driver temporário fora do pool")
                        instance = self._create_driver()
                        instance.in_use = True
            
            yield instance.driver
            
        finally:
            # Liberar driver
            if instance:
                with self.lock:
                    instance.in_use = False
                    
                    # Se for temporário (não está no pool), limpar imediatamente
                    if instance not in self.pool:
                        logger.debug("🧹 Limpando driver temporário")
                        instance.cleanup()
    
    def cleanup_all(self):
        """Limpa todos os drivers do pool."""
        with self.lock:
            logger.info(f"🧹 Limpando todos os drivers do pool ({len(self.pool)})")
            for instance in self.pool:
                instance.cleanup()
            self.pool.clear()
    
    def get_stats(self):
        """Retorna estatísticas do pool."""
        with self.lock:
            return {
                'total': len(self.pool),
                'max': self.max_drivers,
                'in_use': sum(1 for i in self.pool if i.in_use),
                'available': sum(1 for i in self.pool if not i.in_use),
                'total_uses': sum(i.use_count for i in self.pool),
                'avg_age': sum(time.time() - i.created_at for i in self.pool) / len(self.pool) if self.pool else 0,
            }


# Instância global do pool
_global_pool = None


def get_global_pool():
    """Retorna a instância global do pool."""
    global _global_pool
    if _global_pool is None:
        _global_pool = WebDriverPool(max_drivers=2, max_age=300, max_idle=180)
    return _global_pool


def cleanup_global_pool():
    """Limpa o pool global."""
    global _global_pool
    if _global_pool:
        _global_pool.cleanup_all()
        _global_pool = None
