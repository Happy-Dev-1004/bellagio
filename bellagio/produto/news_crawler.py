#!/usr/bin/env python3
"""
Crawler específico para notícias de café do Investing.com
"""

import os
import hashlib
import requests
from datetime import datetime
from urllib.parse import urljoin, urlparse
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from django.core.files.base import ContentFile
from django.utils import timezone
from .models import NoticiaCafe


class NoticiasCafeCrawler:
    """Crawler otimizado para notícias de café do Investing.com"""
    
    def __init__(self, empresa):
        self.empresa = empresa
        self.base_url = "https://br.investing.com"
        self.news_url = "https://br.investing.com/commodities/us-coffee-c"
        
    def _get_optimized_driver(self):
        """Cria driver Chrome otimizado para velocidade"""
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox') 
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-logging')
        options.add_argument('--disable-background-timer-throttling')
        options.add_argument('--disable-renderer-backgrounding')
        options.add_argument('--disable-backgrounding-occluded-windows')
        options.add_argument('--disable-web-security')
        options.add_argument('--window-size=1920,1080')
        
        # User agent realístico
        options.add_argument('--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            return webdriver.Chrome(options=options)
        except Exception:
            # Fallback com resolução robusta de binário e driver
            from selenium.webdriver.chrome.service import Service
            import os, shutil
            chrome_bin = os.getenv('GOOGLE_CHROME_BIN') or os.getenv('CHROME_BIN') or \
                shutil.which('chromium') or shutil.which('google-chrome') or \
                shutil.which('google-chrome-stable') or shutil.which('chromium-browser') or \
                '/usr/bin/chromium'
            if isinstance(chrome_bin, str) and chrome_bin.strip():
                options.binary_location = chrome_bin
            driver_path = os.getenv('CHROMEDRIVER_PATH') or '/usr/bin/chromedriver'
            service = Service(driver_path)
            return webdriver.Chrome(service=service, options=options)
    
    def _gerar_hash_conteudo(self, titulo, url, data_pub):
        """Gera hash único para identificar conteúdo duplicado"""
        content = f"{titulo}{url}{data_pub}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _download_image(self, image_url, filename):
        """Baixa imagem e retorna ContentFile"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
                'Referer': self.base_url
            }
            response = requests.get(image_url, headers=headers, timeout=10)
            response.raise_for_status()
            
            return ContentFile(response.content, filename)
        except Exception as e:
            print(f"❌ Erro ao baixar imagem {image_url}: {e}")
            return None
    
    def _parse_date(self, date_str, datetime_attr):
        """Converte string de data em datetime"""
        try:
            # Se tem datetime attribute, usar ele
            if datetime_attr:
                return datetime.fromisoformat(datetime_attr.replace('Z', '+00:00'))
            
            # Casos comuns no texto
            now = timezone.now()
            if 'hora' in date_str:
                hours = int(date_str.split()[0])
                return now - timezone.timedelta(hours=hours)
            elif 'minuto' in date_str:
                minutes = int(date_str.split()[0])
                return now - timezone.timedelta(minutes=minutes)
            else:
                # Tentar parse direto
                return datetime.strptime(date_str, '%d de %b. de %Y')
        except:
            return timezone.now()
    
    def extrair_noticias(self):
        """Extrai todas as notícias da página"""
        driver = None
        noticias_criadas = 0
        
        try:
            print("🚀 Iniciando crawler de notícias...")
            driver = self._get_optimized_driver()
            
            print(f"📡 Navegando para: {self.news_url}")
            driver.get(self.news_url)
            
            # Aguardar carregar as notícias
            wait = WebDriverWait(driver, 10)
            news_list = wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[data-test="new-and-analysis-list"]'))
            )
            
            # Extrair todos os artigos
            articles = driver.find_elements(By.CSS_SELECTOR, '[data-test="article-item"]')
            print(f"📰 Encontrado {len(articles)} artigos")
            
            for i, article in enumerate(articles):
                try:
                    # Extrair dados do artigo
                    title_elem = article.find_element(By.CSS_SELECTOR, '[data-test="article-title-link"]')
                    titulo = title_elem.text.strip()
                    url_noticia = title_elem.get_attribute('href')
                    
                    # Descrição (pode estar oculta)
                    try:
                        desc_elem = article.find_element(By.CSS_SELECTOR, '[data-test="article-description"]')
                        descricao = desc_elem.text.strip()
                    except:
                        descricao = ""
                    
                    # Fonte
                    try:
                        fonte_elem = article.find_element(By.CSS_SELECTOR, '[data-test="news-provider-name"]')
                        fonte = fonte_elem.text.strip()
                    except:
                        fonte = "Investing.com"
                    
                    # Data de publicação
                    try:
                        date_elem = article.find_element(By.CSS_SELECTOR, '[data-test="article-publish-date"]')
                        datetime_attr = date_elem.get_attribute('datetime')
                        date_text = date_elem.text.strip()
                        data_publicacao = self._parse_date(date_text, datetime_attr)
                    except:
                        data_publicacao = timezone.now()
                    
                    # Imagem
                    url_imagem_original = ""
                    try:
                        img_elem = article.find_element(By.CSS_SELECTOR, '[data-test="item-image"]')
                        url_imagem_original = img_elem.get_attribute('src')
                    except:
                        pass
                    
                    # Gerar hash para evitar duplicatas
                    hash_conteudo = self._gerar_hash_conteudo(titulo, url_noticia, str(data_publicacao))
                    
                    # Verificar se já existe
                    if NoticiaCafe.objects.filter(
                        empresa=self.empresa,
                        hash_conteudo=hash_conteudo
                    ).exists():
                        print(f"⏭️  Notícia {i+1} já existe: {titulo[:50]}...")
                        continue
                    
                    # Criar notícia
                    noticia = NoticiaCafe(
                        empresa=self.empresa,
                        titulo=titulo,
                        descricao=descricao,
                        url_noticia=url_noticia,
                        fonte=fonte,
                        data_publicacao=data_publicacao,
                        url_imagem_original=url_imagem_original,
                        hash_conteudo=hash_conteudo
                    )
                    
                    # Baixar imagem se disponível (desabilitado por padrão para velocidade)
                    # if url_imagem_original:
                    #     filename = f"noticia_{hash_conteudo[:8]}.jpg"
                    #     image_file = self._download_image(url_imagem_original, filename)
                    #     if image_file:
                    #         noticia.imagem.save(filename, image_file, save=False)
                    
                    noticia.save()
                    noticias_criadas += 1
                    print(f"✅ Notícia {i+1} criada: {titulo[:50]}...")
                    
                except Exception as e:
                    print(f"❌ Erro ao processar artigo {i+1}: {e}")
                    continue
            
            return {
                'sucesso': True,
                'noticias_criadas': noticias_criadas,
                'total_encontradas': len(articles)
            }
            
        except Exception as e:
            return {
                'sucesso': False,
                'erro': str(e),
                'noticias_criadas': noticias_criadas
            }
        finally:
            if driver:
                driver.quit()