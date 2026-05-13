from django.apps import AppConfig
import logging
import sys

logger = logging.getLogger(__name__)

class ProdutoConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'produto'
    
    def ready(self):
        """Executado quando o app está pronto."""
        # Iniciar scheduler automaticamente em produção
        try:
            import os
            
            # Só iniciar em produção/Render e não durante migrações
            if (os.getenv('RENDER') or not os.getenv('DEBUG', 'True').lower() == 'true') and \
               'migrate' not in sys.argv and 'collectstatic' not in sys.argv:
                
                # Aguardar um pouco para o Django terminar de inicializar
                import threading
                import time
                
                def start_delayed_scheduler():
                    time.sleep(5)  # Aguardar 5 segundos
                    try:
                        from .scheduler_thread import ensure_scheduler_running
                        scheduler = ensure_scheduler_running()
                        if scheduler:
                            logger.info("🚀 Scheduler iniciado automaticamente com WebDriver Pool otimizado")
                        else:
                            logger.warning("⚠️ Falha ao iniciar scheduler automaticamente")
                    except Exception as e:
                        logger.error(f"❌ Erro ao iniciar scheduler: {e}")
                
                # Iniciar em thread separada para não bloquear o Django
                threading.Thread(
                    target=start_delayed_scheduler,
                    name="SchedulerAutoStart",
                    daemon=True
                ).start()
                
        except Exception as e:
            logger.error(f"Erro na inicialização automática do scheduler: {e}")
