#!/usr/bin/env python3
"""
Serviço otimizado para crawler de notícias de café.
Integrado ao sistema de agendamento existente.
Usa Selenium robusto como fallback quando requests falha.
"""

import requests
import hashlib
import time
from datetime import datetime
from urllib.parse import urljoin
from bs4 import BeautifulSoup, SoupStrainer
from django.core.files.base import ContentFile
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import NoticiaCafe, CrawlerExecucao


class NoticiasService:
    """Serviço otimizado para crawler de notícias sem Selenium."""
    
    def __init__(self):
        self.base_url = "https://br.investing.com"
        self.news_url = "https://br.investing.com/commodities/us-coffee-c-news"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.8,en;q=0.6',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
    def _gerar_hash_conteudo(self, titulo, url, data_pub):
        """Gera hash único para evitar duplicatas."""
        conteudo = f"{titulo}|{url}|{data_pub}"
        return hashlib.sha256(conteudo.encode('utf-8')).hexdigest()
    
    def _download_image(self, image_url, filename):
        """Download otimizado de imagem."""
        try:
            response = self.session.get(image_url, timeout=10, stream=True)
            response.raise_for_status()
            
            if response.headers.get('content-type', '').startswith('image/'):
                return ContentFile(response.content, name=filename)
        except Exception as e:
            print(f"Erro ao baixar imagem {image_url}: {e}")
        return None
    
    def _parse_date(self, date_str):
        """Parse otimizado de datas."""
        try:
            # Formatos comuns do Investing.com
            date_formats = [
                '%d/%m/%Y %H:%M:%S',
                '%d/%m/%Y %H:%M',
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%dT%H:%M:%S',
                '%Y-%m-%dT%H:%M:%SZ',
            ]
            
            for fmt in date_formats:
                try:
                    dt = datetime.strptime(date_str.strip(), fmt)
                    return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
                except ValueError:
                    continue
                    
            # Fallback para parser automático
            parsed = parse_datetime(date_str.strip())
            if parsed:
                return timezone.make_aware(parsed) if timezone.is_naive(parsed) else parsed
                
        except Exception as e:
            print(f"Erro ao parsear data '{date_str}': {e}")
            
        # Fallback para agora
        return timezone.now()
    
    def _instalar_webdriver(self):
        """Instala webdriver-manager se necessário"""
        try:
            from webdriver_manager.chrome import ChromeDriverManager
            return True
        except ImportError:
            print("📦 Instalando webdriver-manager...")
            import os
            os.system("pip install webdriver-manager")
            try:
                from webdriver_manager.chrome import ChromeDriverManager
                return True
            except ImportError:
                return False

    def _criar_driver_robusto(self):
        """Cria driver Chrome com múltiplas tentativas e configurações - cópia exata do código que funcionou"""
        
        print("🔧 Configurando Chrome WebDriver robusto...")
        
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            
            # Instalar webdriver-manager
            if self._instalar_webdriver():
                from webdriver_manager.chrome import ChromeDriverManager
                from selenium.webdriver.chrome.service import Service
            
            # Configurações robustas para WSL/Linux - EXATAMENTE como no arquivo que funcionou
            configuracoes = [
                # Configuração 1: Básica
                {
                    'args': [
                        '--headless=new',
                        '--no-sandbox', 
                        '--disable-dev-shm-usage',
                        '--disable-gpu',
                        '--disable-extensions',
                        '--disable-images',
                        '--disable-plugins',
                        '--disable-web-security',
                        '--allow-running-insecure-content',
                        '--ignore-certificate-errors',
                        '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                    ],
                    'timeout': 45
                },
                # Configuração 2: Com mais otimizações
                {
                    'args': [
                        '--headless',
                        '--no-sandbox',
                        '--disable-dev-shm-usage', 
                        '--disable-gpu',
                        '--disable-software-rasterizer',
                        '--disable-background-timer-throttling',
                        '--disable-backgrounding-occluded-windows',
                        '--disable-renderer-backgrounding',
                        '--disable-features=TranslateUI',
                        '--disable-ipc-flooding-protection',
                        '--window-size=1920,1080',
                        '--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
                    ],
                    'timeout': 60
                },
                # Configuração 3: Sem headless (para debug)
                {
                    'args': [
                        '--no-sandbox',
                        '--disable-dev-shm-usage',
                        '--disable-gpu',
                        '--start-maximized',
                        '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    ],
                    'timeout': 30,
                    'headless': False
                }
            ]
            
            for i, config in enumerate(configuracoes, 1):
                try:
                    print(f"🔄 Tentativa {i}/3: {config.get('timeout', 30)}s timeout...")
                    
                    chrome_options = Options()
                    
                    # Adicionar argumentos
                    for arg in config['args']:
                        chrome_options.add_argument(arg)
                    
                    # Configurações experimentais
                    chrome_options.add_experimental_option("useAutomationExtension", False)
                    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
                    
                    # Preferências do Chrome
                    prefs = {
                        "profile.default_content_setting_values": {
                            "images": 2,  # Bloquear imagens
                            "plugins": 2,  # Bloquear plugins
                            "popups": 2,  # Bloquear popups
                            "geolocation": 2,  # Bloquear geolocalização
                            "notifications": 2,  # Bloquear notificações
                            "media_stream": 2,  # Bloquear média stream
                        },
                        "profile.managed_default_content_settings": {
                            "images": 2
                        }
                    }
                    chrome_options.add_experimental_option("prefs", prefs)
                    
                    # Tentar com webdriver-manager primeiro
                    try:
                        if 'ChromeDriverManager' in globals():
                            service = Service(ChromeDriverManager().install())
                            driver = webdriver.Chrome(service=service, options=chrome_options)
                        else:
                            driver = webdriver.Chrome(options=chrome_options)
                    except Exception:
                        # Fallback para Chrome padrão
                        driver = webdriver.Chrome(options=chrome_options)
                    
                    # Configurar timeouts
                    driver.set_page_load_timeout(config['timeout'])
                    driver.implicitly_wait(10)
                    
                    # Teste rápido
                    print(f"   ✅ Chrome iniciado! Versão: {driver.capabilities.get('browserVersion', 'N/A')}")
                    return driver, config
                    
                except Exception as e:
                    print(f"   ❌ Configuração {i} falhou: {str(e)[:50]}...")
                    continue
            
            raise Exception("Todas as configurações de Chrome falharam")
            
        except ImportError:
            raise Exception("Selenium não instalado. Execute: pip install selenium webdriver-manager")
    
    def _extrair_com_selenium(self, empresa, max_noticias=20):
        """Extração robusta usando Selenium - cópia exata do código que funcionou"""
        resultado = {
            'sucesso': False,
            'noticias_criadas': 0,
            'total_encontradas': 0,
            'erro': None,
            'tempo_execucao': 0
        }
        
        driver = None
        inicio = timezone.now()
        
        try:
            print("🤖 Usando Selenium robusto...")
            driver_result = self._criar_driver_robusto()
            
            if not driver_result:
                resultado['erro'] = "Falha ao criar driver Selenium"
                return resultado
            
            driver, config = driver_result
            
            print(f"🌐 Acessando: {self.news_url}")
            
            # Tentar carregar página
            driver.get(self.news_url)
            print(f"✅ Página carregada!")
            
            # Aguardar um pouco para JavaScript
            time.sleep(5)
            
            print(f"📄 Título: {driver.title}")
            
            # Importar Selenium utilities
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.common.exceptions import TimeoutException, NoSuchElementException
            
            # Aguardar lista de notícias com múltiplos seletores
            wait = WebDriverWait(driver, 15)
            
            selectors_container = [
                'ul[data-test="news-list"]',
                '[data-test="news-list"]', 
                '.news-list',
                'ul:has(article)',
                'main ul',
                'div[id*="news"]'
            ]
            
            container = None
            for selector in selectors_container:
                try:
                    print(f"🔍 Procurando container: {selector}")
                    container = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    print(f"✅ Container encontrado: {selector}")
                    break
                except TimeoutException:
                    continue
            
            if not container:
                print("❌ Container de notícias não encontrado")
                # Salvar HTML para debug
                try:
                    with open('debug_html_selenium.html', 'w', encoding='utf-8') as f:
                        f.write(driver.page_source)
                    print("💾 HTML salvo em debug_html_selenium.html")
                except:
                    pass
                resultado['erro'] = "Container de notícias não encontrado"
                return resultado
            
            # Aguardar mais um pouco
            time.sleep(3)
            
            # Buscar artigos com múltiplos seletores
            selectors_articles = [
                'article[data-test="article-item"]',
                'li article',
                'article',
                '.article',
                '[class*="article"]'
            ]
            
            articles = []
            for selector in selectors_articles:
                articles = driver.find_elements(By.CSS_SELECTOR, selector)
                if articles:
                    print(f"✅ {len(articles)} artigos encontrados com: {selector}")
                    break
            
            if not articles:
                print("❌ Nenhum artigo encontrado")
                resultado['erro'] = "Nenhum artigo encontrado"
                return resultado
            
            resultado['total_encontradas'] = len(articles)
            
            # Processar artigos
            for i, article in enumerate(articles[:max_noticias]):  # Limitar para ser mais rápido
                try:
                    # Scroll para o elemento para garantir visibilidade
                    driver.execute_script("arguments[0].scrollIntoView(true);", article)
                    time.sleep(0.5)
                    
                    # Título - múltiplos seletores
                    title_selectors = [
                        'a[data-test="article-title-link"]',
                        'a[href*="/news/"]',
                        'h1 a, h2 a, h3 a, h4 a',
                        'a'
                    ]
                    
                    titulo = ""
                    url_noticia = ""
                    
                    for t_selector in title_selectors:
                        try:
                            title_elem = article.find_element(By.CSS_SELECTOR, t_selector)
                            titulo = title_elem.text.strip()
                            url_noticia = title_elem.get_attribute('href')
                            if titulo and url_noticia and 'news' in url_noticia:
                                break
                        except NoSuchElementException:
                            continue
                    
                    if not titulo or not url_noticia:
                        continue
                    
                    # URL absoluta
                    if not url_noticia.startswith('http'):
                        url_noticia = urljoin('https://br.investing.com', url_noticia)
                    
                    # Descrição
                    descricao = ""
                    desc_selectors = [
                        'p[data-test="article-description"]',
                        'p[class*="description"]',
                        'p'
                    ]
                    
                    for d_selector in desc_selectors:
                        try:
                            desc_elem = article.find_element(By.CSS_SELECTOR, d_selector)
                            desc_text = desc_elem.text.strip()
                            if len(desc_text) > 20:  # Apenas descrições substanciais
                                descricao = desc_text
                                break
                        except NoSuchElementException:
                            continue
                    
                    # Fonte
                    fonte = "Investing.com"
                    fonte_selectors = [
                        'a[data-test="article-provider-link"]',
                        'a[href="/brokers/"]',
                        '.source, .author'
                    ]
                    
                    for f_selector in fonte_selectors:
                        try:
                            fonte_elem = article.find_element(By.CSS_SELECTOR, f_selector)
                            fonte_text = fonte_elem.text.strip()
                            if fonte_text and fonte_text != "":
                                fonte = fonte_text
                                break
                        except NoSuchElementException:
                            continue
                    
                    # Data
                    data_publicacao = timezone.now()
                    date_selectors = [
                        'time[data-test="article-publish-date"]',
                        'time',
                        '[datetime]'
                    ]
                    
                    for date_selector in date_selectors:
                        try:
                            date_elem = article.find_element(By.CSS_SELECTOR, date_selector)
                            datetime_attr = date_elem.get_attribute('datetime')
                            if datetime_attr:
                                try:
                                    dt_parsed = datetime.fromisoformat(datetime_attr.replace('Z', '+00:00'))
                                    data_publicacao = timezone.make_aware(dt_parsed) if timezone.is_naive(dt_parsed) else dt_parsed
                                    break
                                except:
                                    pass
                        except NoSuchElementException:
                            continue
                    
                    # Imagem
                    url_imagem_original = ""
                    try:
                        img_elem = article.find_element(By.CSS_SELECTOR, 'img')
                        url_imagem_original = img_elem.get_attribute('src')
                        if url_imagem_original and not url_imagem_original.startswith('http'):
                            url_imagem_original = urljoin('https://br.investing.com', url_imagem_original)
                    except NoSuchElementException:
                        pass
                    
                    # Hash para evitar duplicatas
                    hash_content = f"{titulo}|{url_noticia}|{str(data_publicacao)}"
                    hash_conteudo = hashlib.sha256(hash_content.encode()).hexdigest()
                    
                    # Verificar duplicata
                    if NoticiaCafe.objects.filter(hash_conteudo=hash_conteudo).exists():
                        print(f"   ⚠️ Notícia já existe: {titulo[:50]}...")
                        continue
                    
                    # Criar notícia
                    noticia = NoticiaCafe.objects.create(
                        empresa=empresa,
                        titulo=titulo[:300],
                        descricao=descricao[:1000] if descricao else "",
                        url_noticia=url_noticia,
                        fonte=fonte[:100],
                        data_publicacao=data_publicacao,
                        url_imagem_original=url_imagem_original[:500] if url_imagem_original else "",
                        hash_conteudo=hash_conteudo
                    )
                    
                    resultado['noticias_criadas'] += 1
                    print(f"   ✅ {resultado['noticias_criadas']}. {titulo[:50]}...")
                    
                except Exception as e:
                    print(f"   ❌ Erro no artigo {i+1}: {str(e)[:50]}...")
                    continue
            
            resultado['sucesso'] = True
            
        except Exception as e:
            resultado['erro'] = str(e)
            print(f"❌ Erro Selenium: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            if driver:
                try:
                    driver.quit()
                    print("🔧 Chrome WebDriver fechado")
                except:
                    pass
            
            fim = timezone.now()
            resultado['tempo_execucao'] = int((fim - inicio).total_seconds() * 1000)
        
        return resultado

    def extrair_noticias_otimizado(self, empresa, max_noticias=10):
        """
        Extração otimizada com limites de memória e timeout reduzidos.
        """
        resultado = {
            'sucesso': False,
            'noticias_criadas': 0,
            'total_encontradas': 0,
            'erro': None,
            'tempo_execucao': 0
        }
        
        inicio = timezone.now()
        
        try:
            print(f"🚀 [NEWS] Buscando máximo {max_noticias} notícias")
            
            # Verificar quantas notícias já existem
            noticias_existentes = NoticiaCafe.objects.filter(empresa=empresa).count()
            print(f"📊 [NEWS] Notícias já no banco: {noticias_existentes}")
            
            # Request otimizado com encoding explícito
            response = self.session.get(self.news_url, timeout=10)
            response.raise_for_status()
            # Detectar melhor encoding para evitar REPLACEMENT CHARACTER
            try:
                response.encoding = response.apparent_encoding or 'utf-8'
            except Exception:
                response.encoding = 'utf-8'
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Debug: salvar HTML para análise se não encontrar artigos
            debug_html = False
            
            # Seletores baseados na estrutura HTML real exata + seletores mais genéricos
            news_selectors = [
                'ul[data-test="news-list"] li article[data-test="article-item"]',  # Estrutura completa: ul > li > article
                'li article[data-test="article-item"]',  # li > article
                'article[data-test="article-item"]',  # Seletor direto dos artigos
                'ul[data-test="news-list"] article',  # ul > article (fallback)
                'article',  # Qualquer artigo (mais genérico)
                'li[class*="article"]',  # li com classe contendo "article"
                'div[class*="news"] article',  # div news + article
                '.article-item',  # classe article-item
            ]
            
            articles = []
            selector_usado = None
            for selector in news_selectors:
                articles = soup.select(selector)
                if articles:
                    print(f"✅ Encontrados {len(articles)} artigos com seletor: {selector}")
                    selector_usado = selector
                    break
                else:
                    print(f"🔍 Seletor '{selector}' não encontrou artigos")
            
            if not articles:
                print("❌ Nenhum artigo encontrado com nenhum seletor - salvando HTML para debug")
                debug_html = True
                # Salvar uma amostra do HTML para debug
                try:
                    html_sample = soup.get_text()[:1000] + "..." if len(soup.get_text()) > 1000 else soup.get_text()
                    print(f"📄 Amostra do HTML recebido: {html_sample}")
                    
                    # Procurar por possíveis containers de notícias
                    possible_containers = soup.find_all(['ul', 'div', 'section'], attrs={'data-test': True})
                    if possible_containers:
                        print(f"🔍 Containers encontrados com data-test:")
                        for container in possible_containers[:5]:
                            print(f"   - {container.name}[data-test='{container.get('data-test')}']")
                    
                    # Procurar qualquer elemento com "news" ou "article"
                    news_elements = soup.find_all(attrs={'class': lambda x: x and ('news' in str(x).lower() or 'article' in str(x).lower())})
                    if news_elements:
                        print(f"🔍 Elementos com 'news' ou 'article' na classe:")
                        for elem in news_elements[:5]:
                            print(f"   - {elem.name}.{' '.join(elem.get('class', []))}")
                            
                except Exception as e:
                    print(f"Erro no debug HTML: {e}")
                
                resultado['erro'] = 'Nenhum artigo encontrado via HTML - estrutura pode ter mudado'
                return resultado
            
            resultado['total_encontradas'] = len(articles)
            duplicadas_encontradas = 0
            
            # Processar apenas as primeiras notícias limitadas
            for i, article in enumerate(articles[:max_noticias]):
                try:
                    # Timeout de processamento por artigo (evitar worker timeout)
                    if (timezone.now() - inicio).total_seconds() > 45:
                        print(f"⏰ [NEWS] Timeout de segurança atingido - processadas {i} notícias")
                        break
                        
                    # Extrair título
                    title_elem = article.select_one('a[data-test="article-title-link"]')
                    if not title_elem:
                        title_elem = article.select_one('a.block.text-base.font-bold')
                    if not title_elem:
                        continue
                        
                    titulo = title_elem.get_text(strip=True)
                    url_noticia = urljoin(self.base_url, title_elem.get('href', ''))
                    
                    if not titulo or not url_noticia:
                        continue
                    
                    # Descrição usando seletor específico exato
                    desc_elem = article.select_one('p[data-test="article-description"]')
                    if not desc_elem:
                        # Fallback usando classes específicas da estrutura HTML real
                        desc_elem = article.select_one('p.mt-2.hidden.text-xs.leading-5.text-secondary.md\\:block')
                    descricao = desc_elem.get_text(strip=True) if desc_elem else ""
                    
                    # Fonte usando seletor específico exato
                    fonte_elem = article.select_one('a[data-test="article-provider-link"]')
                    if not fonte_elem:
                        # Fallback procurando por qualquer link com texto após "Por"
                        fonte_elem = article.select_one('li a.text-link')
                    fonte = fonte_elem.get_text(strip=True) if fonte_elem else "Investing.com"
                    
                    # Data usando seletor específico
                    data_elem = article.select_one('time[data-test="article-publish-date"]')
                    if data_elem:
                        data_str = data_elem.get('datetime') or data_elem.get_text(strip=True)
                        data_publicacao = self._parse_date(data_str)
                    else:
                        data_publicacao = timezone.now()
                    
                    # Imagem usando seletor específico
                    img_elem = article.select_one('img[data-test="item-image"]')
                    url_imagem_original = ""
                    if img_elem:
                        url_imagem_original = img_elem.get('src', '')
                        if url_imagem_original and not url_imagem_original.startswith('http'):
                            url_imagem_original = urljoin(self.base_url, url_imagem_original)
                    
                    # Gerar hash para verificar duplicatas
                    hash_conteudo = self._gerar_hash_conteudo(titulo, url_noticia, str(data_publicacao))
                    
                    # Verificar se já existe
                    if NoticiaCafe.objects.filter(hash_conteudo=hash_conteudo).exists():
                        print(f"   ⚠️ Notícia já existe: {titulo[:50]}...")
                        duplicadas_encontradas += 1
                        continue
                    
                    # Criar notícia
                    noticia = NoticiaCafe.objects.create(
                        empresa=empresa,
                        titulo=titulo[:300],  # Truncar se necessário
                        descricao=descricao,
                        url_noticia=url_noticia,
                        fonte=fonte[:100],
                        data_publicacao=data_publicacao,
                        url_imagem_original=url_imagem_original,
                        hash_conteudo=hash_conteudo
                    )
                    
                    # Download de imagem desabilitado para evitar timeout
                    # Salvar apenas a URL da imagem original
                    
                    resultado['noticias_criadas'] += 1
                    print(f"✅ Notícia {i+1}: {titulo[:50]}...")
                    
                except Exception as e:
                    print(f"Erro ao processar artigo {i+1}: {e}")
                    continue
            
            resultado['sucesso'] = True
            
            # Resumo final
            print(f"\n📊 RESUMO FINAL:")
            print(f"   📰 Total encontradas: {resultado['total_encontradas']}")
            print(f"   ✅ Novas criadas: {resultado['noticias_criadas']}")
            print(f"   ⚠️ Já existentes: {duplicadas_encontradas}")
            
        except Exception as e:
            resultado['erro'] = str(e)
            print(f"❌ Erro geral: {e}")
        
        finally:
            fim = timezone.now()
            resultado['tempo_execucao'] = int((fim - inicio).total_seconds() * 1000)
            print(f"⏱️ Tempo total: {resultado['tempo_execucao']}ms")
        
        return resultado


def executar_crawler_noticias(crawler_config, execucao_existente=None):
    """
    Executa o crawler de notícias integrado ao sistema existente.
    """
    from django.utils import timezone
    
    # Criar ou usar execução existente
    if not execucao_existente:
        execucao = CrawlerExecucao.objects.create(
            crawler=crawler_config,
            empresa=crawler_config.empresa,
            status='EXECUTANDO'
        )
    else:
        execucao = execucao_existente
        execucao.status = 'EXECUTANDO'
        execucao.save()
    
    inicio = timezone.now()
    
    try:
        # Executar crawler otimizado
        service = NoticiasService()
        resultado = service.extrair_noticias_otimizado(
            empresa=crawler_config.empresa,
            max_noticias=5  # Reduzir drasticamente para evitar timeout
        )
        
        # Atualizar execução
        execucao.data_fim = timezone.now()
        execucao.tempo_execucao_ms = resultado.get('tempo_execucao', 0)
        
        if resultado['sucesso']:
            execucao.status = 'SUCESSO'
            execucao.valor_extraido = f"{resultado['noticias_criadas']} notícias"
            execucao.valor_processado = resultado['noticias_criadas']
            execucao.cotacao_criada = resultado['noticias_criadas'] > 0
            execucao.log_execucao = f"Processadas {resultado['total_encontradas']} notícias, criadas {resultado['noticias_criadas']}"
        else:
            execucao.status = 'ERRO'
            execucao.erro_detalhado = resultado.get('erro', 'Erro desconhecido')
            
        execucao.save()
        return execucao
        
    except Exception as e:
        execucao.status = 'ERRO'
        execucao.data_fim = timezone.now()
        execucao.erro_detalhado = str(e)
        execucao.save()
        return execucao