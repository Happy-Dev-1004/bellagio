import re
import json
import logging
import requests
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.utils import timezone
from django.conf import settings
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from .models import CrawlerConfig, CrawlerExecucao, CotacaoDolar, CotacaoBolsa
from .news_crawler_service import executar_crawler_noticias
from .webdriver_pool import get_global_pool
from django.db import transaction

logger = logging.getLogger(__name__)


class CrawlerService:
    """Fachada para execução de crawlers — delega ao CrawlerOrchestrator."""

    def __init__(self):
        from produto.services.crawler_orchestrator import CrawlerOrchestrator
        self._orchestrator = CrawlerOrchestrator()
        # Mantidos para compatibilidade com código legado que acessa estes atributos
        self.session = requests.Session()
        self.webdriver_pool = get_global_pool()

    def executar_crawler(self, crawler_config, usar_selenium=False, execucao_existente=None):  # noqa: ARG002
        """Executa um crawler específico usando o CrawlerOrchestrator."""
        logger.info('Iniciando crawler: %s (%s)', crawler_config.nome, crawler_config.metodo)

        execucao = execucao_existente or CrawlerExecucao.objects.create(
            crawler=crawler_config,
            empresa=crawler_config.empresa,
            criado_por=crawler_config.criado_por,
            status='INICIADA',
        )

        # Notícias mantém serviço próprio
        if crawler_config.tipo == 'NOTICIAS':
            return executar_crawler_noticias(crawler_config, execucao)

        try:
            execucao.status = 'EXECUTANDO'
            execucao.save()
            return self._orchestrator.executar(crawler_config, execucao)
        except Exception as exc:
            logger.exception('Erro inesperado no crawler %s', crawler_config.nome)
            execucao.status = 'ERRO'
            execucao.erro_detalhado = str(exc)
            execucao.data_fim = timezone.now()
            execucao.save()
            return execucao
    
    def _executar_com_requests(self, crawler_config, execucao):
        """Executa crawler usando requests + BeautifulSoup."""
        try:
            headers = {
                'User-Agent': crawler_config.user_agent or 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            if crawler_config.headers_customizados:
                headers.update(crawler_config.headers_customizados)
            
            self.session.headers.update(headers)
            
            response = self.session.get(
                crawler_config.url_origem,
                timeout=crawler_config.timeout_segundos
            )
            
            execucao.codigo_http = response.status_code
            execucao.tamanho_resposta = len(response.content)
            
            if response.status_code != 200:
                return {
                    'sucesso': False,
                    'erro': f'HTTP {response.status_code}: {response.reason}',
                    'log': f'URL: {crawler_config.url_origem}\nStatus: {response.status_code}'
                }
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extração do valor
            if crawler_config.css_selector:
                elemento = soup.select_one(crawler_config.css_selector)
            else:
                return {
                    'sucesso': False,
                    'erro': 'CSS Selector não definido',
                    'log': 'Configuração inválida'
                }
            
            if not elemento:
                return {
                    'sucesso': False,
                    'erro': 'Elemento não encontrado na página',
                    'log': f'Selector: {crawler_config.css_selector}\nURL: {crawler_config.url_origem}'
                }
            
            valor_raw = elemento.get_text(strip=True)
            
            # Processamento do valor
            resultado_processamento = self._processar_valor(valor_raw, crawler_config)
            
            if not resultado_processamento['sucesso']:
                return resultado_processamento
            
            # Criação da cotação
            cotacao_resultado = self._criar_cotacao(
                crawler_config.tipo,
                resultado_processamento['valor'],
                crawler_config.empresa,
                crawler_config.criado_por
            )
            
            return {
                'sucesso': True,
                'valor_raw': valor_raw,
                'valor_processado': resultado_processamento['valor'],
                'cotacao_criada': cotacao_resultado['criada'],
                'cotacao_dolar': cotacao_resultado.get('cotacao_dolar'),
                'cotacao_bolsa': cotacao_resultado.get('cotacao_bolsa'),
                'log': f'Valor extraído: {valor_raw}\nValor processado: {resultado_processamento["valor"]}'
            }
            
        except requests.RequestException as e:
            return {
                'sucesso': False,
                'erro': f'Erro de requisição: {str(e)}',
                'log': f'URL: {crawler_config.url_origem}'
            }
    
    def _executar_com_api_json(self, crawler_config, execucao):
        """Executa crawler usando API JSON (como a do Banco Central)."""
        try:
            print(f"[DEBUG] Iniciando execução para crawler: {crawler_config.nome}")
            
            headers = {
                'User-Agent': crawler_config.user_agent or 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            if crawler_config.headers_customizados:
                headers.update(crawler_config.headers_customizados)
            
            # Processa URL com parâmetros dinâmicos
            url = self._processar_url_com_parametros(crawler_config)
            print(f"[DEBUG] Fazendo requisição para: {url}")
            
            self.session.headers.update(headers)
            
            response = self.session.get(url, timeout=crawler_config.timeout_segundos)
            print(f"[DEBUG] Status HTTP: {response.status_code}")
            
            execucao.codigo_http = response.status_code
            execucao.tamanho_resposta = len(response.content)
            
            if response.status_code != 200:
                return {
                    'sucesso': False,
                    'erro': f'HTTP {response.status_code}: {response.reason}',
                    'log': f'URL: {url}\nStatus: {response.status_code}'
                }
            
            # Parse do JSON
            try:
                json_data = response.json()
                print(f"[DEBUG] JSON recebido: {json.dumps(json_data, indent=2)}")
            except json.JSONDecodeError as e:
                return {
                    'sucesso': False,
                    'erro': f'Erro ao decodificar JSON: {str(e)}',
                    'log': f'URL: {url}\nResponse: {response.text[:500]}...'
                }
            
            # Extração do valor usando JSON path
            print(f"[DEBUG] Extraindo valor usando path: {crawler_config.json_path}")
            print(f"[DEBUG] JSON recebido: {json.dumps(json_data, indent=2, ensure_ascii=False)}")
            valor_raw = self._extrair_valor_json(json_data, crawler_config.json_path)
            print(f"[DEBUG] Valor extraído: {valor_raw}")
            
            if valor_raw is None:
                # Fallback especial para BCB quando o endpoint do dia retorna vazio (fim de semana/feriado/horário)
                if 'olinda.bcb.gov.br' in url and 'CotacaoDolarDia' in url:
                    try:
                        hoje = timezone.now()
                        data_final = hoje.strftime('%m-%d-%Y')
                        data_inicial = (hoje - timedelta(days=7)).strftime('%m-%d-%Y')
                        fallback_url = (
                            "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
                            "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
                            f"?@dataInicial='%s'&@dataFinalCotacao='%s'&$orderby=dataHoraCotacao desc&$top=1&$format=json"
                        ) % (data_inicial, data_final)
                        print(f"[DEBUG] BCB fallback: consultando período {data_inicial} -> {data_final}")
                        print(f"[DEBUG] BCB fallback URL: {fallback_url}")
                        resp_fb = self.session.get(fallback_url, timeout=crawler_config.timeout_segundos)
                        if resp_fb.status_code == 200:
                            try:
                                json_fb = resp_fb.json()
                                print(f"[DEBUG] JSON fallback recebido: {json.dumps(json_fb, indent=2)}")
                                # Tentar o mesmo caminho; se falhar, forçar 'value[0].cotacaoVenda'
                                path_fb = crawler_config.json_path or 'value[0].cotacaoVenda'
                                valor_fb = self._extrair_valor_json(json_fb, path_fb)
                                if valor_fb is None:
                                    valor_fb = self._extrair_valor_json(json_fb, 'value[0].cotacaoVenda')
                                if valor_fb is not None:
                                    valor_raw = valor_fb
                                    json_data = json_fb  # para logs coerentes
                                else:
                                    print("[DEBUG] BCB fallback não encontrou valor")
                            except Exception:
                                print("[DEBUG] Erro ao decodificar JSON do fallback BCB")
                        else:
                            print(f"[DEBUG] BCB fallback HTTP {resp_fb.status_code}")
                    except Exception as e:
                        print(f"[DEBUG] Erro no fallback BCB: {e}")
                # Se ainda não encontrado, retornar erro
                if valor_raw is None:
                    return {
                        'sucesso': False,
                        'erro': f'Valor não encontrado no caminho JSON: {crawler_config.json_path}',
                        'log': f'JSON: {json.dumps(json_data, indent=2, ensure_ascii=False)[:1000]}...'
                    }
            
            # Processamento do valor
            resultado_processamento = self._processar_valor(str(valor_raw), crawler_config)
            print(f"[DEBUG] Resultado processamento: {resultado_processamento}")
            
            if not resultado_processamento['sucesso']:
                return resultado_processamento
            
            # Criação da cotação
            cotacao_resultado = self._criar_cotacao(
                crawler_config.tipo,
                resultado_processamento['valor'],
                crawler_config.empresa,
                crawler_config.criado_por
            )
            print(f"[DEBUG] Cotação criada: {cotacao_resultado}")
            
            return {
                'sucesso': True,
                'valor_raw': str(valor_raw),
                'valor_processado': resultado_processamento['valor'],
                'cotacao_criada': cotacao_resultado['criada'],
                'cotacao_dolar': cotacao_resultado.get('cotacao_dolar'),
                'cotacao_bolsa': cotacao_resultado.get('cotacao_bolsa'),
                'log': f'URL: {url}\nValor extraído: {valor_raw}\nValor processado: {resultado_processamento["valor"]}'
            }
            
        except requests.RequestException as e:
            print(f"[DEBUG] Erro de requisição: {e}")
            return {
                'sucesso': False,
                'erro': f'Erro de requisição: {str(e)}',
                'log': f'URL: {url if "url" in locals() else crawler_config.url_origem}'
            }
        except Exception as e:
            print(f"[DEBUG] Erro geral: {e}")
            return {
                'sucesso': False,
                'erro': f'Erro inesperado: {str(e)}',
                'log': f'Detalhes: {str(e)}'
            }
    
    def _processar_url_com_parametros(self, crawler_config):
        """Processa URL substituindo parâmetros dinâmicos."""
        url = crawler_config.url_origem
        
        print(f"[DEBUG] URL original: {url}")
        
        # Processa templates direto na URL (mais simples e confiável)
        if '{{data_hoje}}' in url:
            # API do BCB espera formato MM-DD-YYYY
            data_hoje = timezone.now().strftime('%m-%d-%Y')
            url = url.replace('{{data_hoje}}', data_hoje)
            print(f"[DEBUG] Data hoje formatada para BCB: {data_hoje}")
            print(f"[DEBUG] URL processada: {url}")
        
        # Se há parâmetros da API definidos, processa substituições adicionais
        if crawler_config.api_parametros:
            parametros = crawler_config.api_parametros
            
            for key, value in parametros.items():
                if isinstance(value, str) and value.startswith('{{') and value.endswith('}}'):
                    if value == '{{data_hoje}}':
                        data_hoje = timezone.now().strftime('%m-%d-%Y')  # BCB usa formato MM-dd-YYYY
                        print(f"[DEBUG] Data formatada para BCB: {data_hoje}")
                        # Substitui diferentes formatos possíveis
                        url = url.replace(f'%27{{{{{key}}}}}%27', f'%27{data_hoje}%27')
                        url = url.replace(f'{{{{{key}}}}}', data_hoje)
                        
        print(f"[DEBUG] URL final: {url}")
        return url
    
    def _extrair_valor_json(self, json_data, json_path):
        """Extrai valor do JSON usando um caminho."""
        if not json_path:
            return None
            
        try:
            print(f"[DEBUG] Iniciando extração JSON para path: {json_path}")
            # Suporte para caminhos simples como "value[0].cotacaoVenda"
            current = json_data
            
            # Remove espaços e divide por pontos, mas preserva índices de array
            partes = []
            path_atual = ""
            
            for char in json_path:
                if char == '.':
                    if path_atual:
                        partes.append(path_atual)
                        path_atual = ""
                else:
                    path_atual += char
            
            if path_atual:
                partes.append(path_atual)
            
            print(f"[DEBUG] Partes do caminho: {partes}")
            
            for i, parte in enumerate(partes):
                print(f"[DEBUG] Processando parte {i}: '{parte}'")
                if '[' in parte and ']' in parte:
                    # Processa arrays como "value[0]"
                    campo, resto = parte.split('[', 1)
                    indice = int(resto.split(']')[0])
                    
                    print(f"[DEBUG] Campo: '{campo}', Índice: {indice}")
                    
                    if campo:
                        current = current[campo]
                        print(f"[DEBUG] Após acessar campo '{campo}': tipo={type(current)}, len={len(current) if hasattr(current, '__len__') else 'N/A'}")
                    
                    if isinstance(current, list) and len(current) > indice:
                        current = current[indice]
                        print(f"[DEBUG] Após acessar índice {indice}: {current}")
                    else:
                        print(f"[DEBUG] ERRO: Lista não tem índice {indice} ou não é lista")
                        return None
                else:
                    if isinstance(current, dict) and parte in current:
                        current = current[parte]
                        print(f"[DEBUG] Após acessar '{parte}': {current}")
                    else:
                        print(f"[DEBUG] ERRO: Chave '{parte}' não encontrada em {type(current)}")
                        return None
            
            print(f"[DEBUG] Valor final extraído: {current}")
            return current
            
        except (KeyError, IndexError, TypeError, ValueError) as e:
            print(f"[DEBUG] Erro ao extrair valor JSON: {e}, path: {json_path}")
            logger.error(f"Erro ao extrair valor JSON: {e}, path: {json_path}, data: {json_data}")
            return None
    
    def _executar_com_selenium(self, crawler_config, execucao):
        """Executa crawler usando Selenium (para sites com JavaScript)."""
        print(f"[DEBUG] Iniciando execução com Selenium via pool...")
        
        try:
            # Usar driver do pool (context manager garante cleanup)
            with self.webdriver_pool.get_driver() as driver:
                print(f"[DEBUG] Driver obtido do pool")
                print(f"[DEBUG] Navegando para: {crawler_config.url_origem}")
                driver.get(crawler_config.url_origem)
                
                # Para Investing.com, aguarda mais tempo pois é site pesado
                timeout_personalizado = crawler_config.timeout_segundos
                if 'investing.com' in crawler_config.url_origem.lower():
                    timeout_personalizado = max(60, crawler_config.timeout_segundos)
                    print(f"[DEBUG] Aguardando carregamento inicial (timeout total {timeout_personalizado}s)...")
                    import time as _t
                    _t.sleep(1.5)  # pequeno respiro para iniciar JS
                
                # Tentar aceitar banner de cookies (OneTrust)
                try:
                    print("[DEBUG] Tentando aceitar cookies (OneTrust)...")
                    btn = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.ID, 'onetrust-accept-btn-handler'))
                    )
                    btn.click()
                    print("[DEBUG] Cookies aceitos")
                except Exception as _e:
                    print(f"[DEBUG] Banner de cookies não exibido/ignorado: {_e}")
                
                # Aguardar e tentar múltiplos seletores para o preço (fallbacks robustos)
                seletores_css = []
                if crawler_config.css_selector:
                    seletores_css.append(crawler_config.css_selector)
                seletores_css.extend([
                    '[data-test="instrument-price-last"]',
                    '#last_last',
                    'div[data-test="instrument-price"] [data-test="instrument-price-last"]',
                    'span[data-test*="price"]',
                    '[class*="instrument-price"] span',
                ])
                
                elemento = None
                valor_raw = ''
                for seletor in seletores_css:
                    try:
                        print(f"[DEBUG] Aguardando elemento com seletor: {seletor}")
                        elem = WebDriverWait(driver, min(12, timeout_personalizado)).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, seletor))
                        )
                        texto = (elem.text or '').strip() or (elem.get_attribute('innerText') or '').strip()
                        if texto:
                            elemento = elem
                            valor_raw = texto
                            print(f"[DEBUG] Elemento encontrado via CSS '{seletor}': '{valor_raw}'")
                            break
                    except Exception as _:
                        continue
                
                # Tentativa via XPath se configurado e ainda não encontrado
                if not elemento and crawler_config.xpath_selector:
                    try:
                        print(f"[DEBUG] Aguardando elemento com XPath: {crawler_config.xpath_selector}")
                        elem = WebDriverWait(driver, min(12, timeout_personalizado)).until(
                            EC.presence_of_element_located((By.XPATH, crawler_config.xpath_selector))
                        )
                        texto = (elem.text or '').strip() or (elem.get_attribute('innerText') or '').strip()
                        if texto:
                            elemento = elem
                            valor_raw = texto
                            print(f"[DEBUG] Elemento encontrado via XPath: '{valor_raw}'")
                    except Exception as _:
                        pass
                
                if not elemento:
                    return {
                        'sucesso': False,
                        'erro': f'Timeout: Elemento não encontrado em {timeout_personalizado}s',
                        'log': f'Selectores testados: {seletores_css}\nURL: {crawler_config.url_origem}'
                    }
                
                valor_raw = elemento.text.strip()
                print(f"[DEBUG] Valor extraído via Selenium: '{valor_raw}'")
                
                if not valor_raw:
                    # Tenta atributos alternativos para Investing.com
                    if 'investing.com' in crawler_config.url_origem.lower():
                        valor_raw = elemento.get_attribute('innerText') or elemento.get_attribute('textContent') or ''
                        valor_raw = valor_raw.strip()
                        print(f"[DEBUG] Valor alternativo extraído: '{valor_raw}'")
                    
                    if not valor_raw:
                        return {
                            'sucesso': False,
                            'erro': 'Elemento encontrado mas sem conteúdo',
                            'log': f'Elemento: {elemento}, HTML: {elemento.get_attribute("outerHTML")[:500]}...'
                        }
                
                # Processamento do valor
                resultado_processamento = self._processar_valor(valor_raw, crawler_config)
                
                if not resultado_processamento['sucesso']:
                    return resultado_processamento
                
                # Criação da cotação
                cotacao_resultado = self._criar_cotacao(
                    crawler_config.tipo,
                    resultado_processamento['valor'],
                    crawler_config.empresa,
                    crawler_config.criado_por
                )
                
                print(f"[DEBUG] Selenium executado com sucesso! Cotação criada: {cotacao_resultado['criada']}")
                
                return {
                    'sucesso': True,
                    'valor_raw': valor_raw,
                    'valor_processado': resultado_processamento['valor'],
                    'cotacao_criada': cotacao_resultado['criada'],
                    'cotacao_dolar': cotacao_resultado.get('cotacao_dolar'),
                    'cotacao_bolsa': cotacao_resultado.get('cotacao_bolsa'),
                    'log': f'Selenium via pool - Valor: {valor_raw} -> {resultado_processamento["valor"]}'
                }
            
        except TimeoutException:
            return {
                'sucesso': False,
                'erro': 'Timeout aguardando elemento',
                'log': f'Selector: {crawler_config.css_selector or crawler_config.xpath_selector}'
            }
        except WebDriverException as e:
            return {
                'sucesso': False,
                'erro': f'Erro do WebDriver: {str(e)}',
                'log': f'URL: {crawler_config.url_origem}'
            }
        except Exception as e:
            logger.exception(f"Erro inesperado no Selenium: {e}")
            return {
                'sucesso': False,
                'erro': f'Erro inesperado: {str(e)}',
                'log': f'Detalhes: {str(e)}'
            }
    
    def _executar_investing_requests_otimizado(self, crawler_config, execucao):
        """Executa crawler do Investing.com com requests otimizado."""
        print(f"[DEBUG] Executando requests otimizado para Investing.com")
        
        try:
            session = requests.Session()
            
            # Headers realistas para evitar bloqueios
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
                'Accept-Language': 'pt-BR,pt;q=0.8,en-US;q=0.5,en;q=0.3',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Cache-Control': 'max-age=0',
            }
            
            session.headers.update(headers)
            
            print(f"[DEBUG] Fazendo requisição otimizada para: {crawler_config.url_origem}")
            response = session.get(crawler_config.url_origem, timeout=15)
            
            execucao.codigo_http = response.status_code
            execucao.tamanho_resposta = len(response.content)
            
            if response.status_code != 200:
                return {
                    'sucesso': False,
                    'erro': f'HTTP {response.status_code}: {response.reason}',
                    'log': f'URL: {crawler_config.url_origem}'
                }
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Múltiplos seletores para maior chance de sucesso
            seletores = [
                '[data-test="instrument-price-last"]',
                '.text-5xl',
                '[class*="instrument-price"]',
                '[class*="price-last"]',
                'span[data-test*="price"]'
            ]
            
            valor_raw = None
            for seletor in seletores:
                elementos = soup.select(seletor)
                if elementos:
                    valor_raw = elementos[0].get_text().strip()
                    print(f"[DEBUG] Valor encontrado com '{seletor}': '{valor_raw}'")
                    break
            
            if not valor_raw:
                # Fallback: buscar padrões de preço no HTML
                import re
                precos = re.findall(r'\b\d{3}[.,]\d{2}\b', response.text)
                if precos:
                    # Filtra preços que fazem sentido para café (200-600 range típico)
                    precos_validos = [p for p in precos if 200.0 <= float(p.replace(',', '.')) <= 600.0]
                    if precos_validos:
                        valor_raw = precos_validos[0]
                        print(f"[DEBUG] Preço extraído por regex: '{valor_raw}'")
            
            if not valor_raw:
                # Fallback final: Yahoo Finance (KC=F)
                try:
                    yf_headers = {**headers, 'Accept': 'application/json'}
                    yf_resp = session.get('https://query1.finance.yahoo.com/v8/finance/chart/KC=F?range=1d&interval=1m', timeout=10, headers=yf_headers)
                    jd = yf_resp.json()
                    result = (jd or {}).get('chart', {}).get('result', [])
                    if result:
                        meta = result[0].get('meta', {})
                        price = meta.get('regularMarketPrice')
                        if not price:
                            closes = result[0].get('indicators', {}).get('quote', [{}])[0].get('close', [])
                            # pega o último valor numérico válido
                            for v in reversed(closes):
                                if isinstance(v, (int, float)):
                                    price = v
                                    break
                        if price:
                            valor_raw = str(price)
                            print(f"[DEBUG] Valor obtido via Yahoo Finance fallback: '{valor_raw}'")
                except Exception as _yfe:
                    print(f"[DEBUG] Yahoo Finance fallback falhou: {_yfe}")
            
            if not valor_raw:
                return {
                    'sucesso': False,
                    'erro': 'Preço não encontrado na página (Investing) e falha nos fallbacks',
                    'log': f'Seletores testados: {seletores}\nPreços encontrados: {precos[:10] if "precos" in locals() else "nenhum"}\nFallback: Yahoo Finance sem sucesso'
                }
            
            # Processamento do valor
            resultado_processamento = self._processar_valor(valor_raw, crawler_config)
            
            if not resultado_processamento['sucesso']:
                return resultado_processamento
            
            # Criação da cotação
            cotacao_resultado = self._criar_cotacao(
                crawler_config.tipo,
                resultado_processamento['valor'],
                crawler_config.empresa,
                crawler_config.criado_por
            )
            
            return {
                'sucesso': True,
                'valor_raw': valor_raw,
                'valor_processado': resultado_processamento['valor'],
                'cotacao_criada': cotacao_resultado['criada'],
                'cotacao_dolar': cotacao_resultado.get('cotacao_dolar'),
                'cotacao_bolsa': cotacao_resultado.get('cotacao_bolsa'),
                'log': f'Requests otimizado - Valor: {valor_raw} -> {resultado_processamento["valor"]}'
            }
            
        except requests.RequestException as e:
            return {
                'sucesso': False,
                'erro': f'Erro de requisição: {str(e)}',
                'log': f'URL: {crawler_config.url_origem}'
            }
        except Exception as e:
            return {
                'sucesso': False,
                'erro': f'Erro inesperado: {str(e)}',
                'log': f'Detalhes: {str(e)}'
            }
            
            valor_raw = elemento.text.strip()
            
            # Processamento do valor
            resultado_processamento = self._processar_valor(valor_raw, crawler_config)
            
            if not resultado_processamento['sucesso']:
                return resultado_processamento
            
            # Criação da cotação
            cotacao_resultado = self._criar_cotacao(
                crawler_config.tipo,
                resultado_processamento['valor'],
                crawler_config.empresa,
                crawler_config.criado_por
            )
            
            return {
                'sucesso': True,
                'valor_raw': valor_raw,
                'valor_processado': resultado_processamento['valor'],
                'cotacao_criada': cotacao_resultado['criada'],
                'cotacao_dolar': cotacao_resultado.get('cotacao_dolar'),
                'cotacao_bolsa': cotacao_resultado.get('cotacao_bolsa'),
                'log': f'Valor extraído: {valor_raw}\nValor processado: {resultado_processamento["valor"]}'
            }
    
    def _processar_valor(self, valor_raw, crawler_config):
        """Processa e valida o valor extraído."""
        try:
            # Remove caracteres não numéricos, mantendo ponto e vírgula
            valor_limpo = re.sub(r'[^\d.,+-]', '', valor_raw)
            
            # Converte vírgula para ponto se necessário
            if ',' in valor_limpo and '.' in valor_limpo:
                # Formato brasileiro: 1.234,56
                valor_limpo = valor_limpo.replace('.', '').replace(',', '.')
            elif ',' in valor_limpo:
                # Apenas vírgula: 1234,56
                valor_limpo = valor_limpo.replace(',', '.')
            
            # Validação com regex se definida
            if crawler_config.regex_validacao:
                if not re.match(crawler_config.regex_validacao, valor_raw):
                    return {
                        'sucesso': False,
                        'erro': f'Valor não passou na validação regex: {valor_raw}',
                        'log': f'Regex: {crawler_config.regex_validacao}'
                    }
            
            valor_decimal = Decimal(valor_limpo)
            
            # Validação de limites
            if crawler_config.valor_minimo and valor_decimal < crawler_config.valor_minimo:
                return {
                    'sucesso': False,
                    'erro': f'Valor abaixo do mínimo: {valor_decimal} < {crawler_config.valor_minimo}',
                    'log': f'Valor extraído: {valor_raw}'
                }
            
            if crawler_config.valor_maximo and valor_decimal > crawler_config.valor_maximo:
                return {
                    'sucesso': False,
                    'erro': f'Valor acima do máximo: {valor_decimal} > {crawler_config.valor_maximo}',
                    'log': f'Valor extraído: {valor_raw}'
                }
            
            return {
                'sucesso': True,
                'valor': valor_decimal
            }
            
        except (InvalidOperation, ValueError) as e:
            return {
                'sucesso': False,
                'erro': f'Erro ao converter valor: {valor_raw} -> {str(e)}',
                'log': f'Valor original: {valor_raw}'
            }
    
    def _criar_cotacao(self, tipo, valor, empresa, usuario):
        """Regra: se o último valor for igual, não cria nem atualiza; se diferente, cria novo."""
        agora = timezone.now()
        
        try:
            if tipo == 'DOLAR':
                passo = Decimal('0.0001')
                valor_pad = valor.quantize(passo, rounding=ROUND_HALF_UP)
                with transaction.atomic():
                    # Bloqueia a última linha para evitar corridas
                    ultima = (
                        CotacaoDolar.objects.select_for_update()
                        .filter(empresa=empresa)
                        .order_by('-data_hora')
                        .first()
                    )
                    if ultima and ultima.valor == valor_pad:
                        return {
                            'criada': False,
                            'atualizada': False,
                            'ignorada': True,
                            'cotacao_dolar': ultima
                        }
                    cotacao = CotacaoDolar.objects.create(
                        data_hora=agora,
                        valor=valor_pad,
                        empresa=empresa,
                        criado_por=usuario,
                        atualizado_por=usuario,
                        observacoes='Atualizado automaticamente via crawler'
                    )
                    return {
                        'criada': True,
                        'cotacao_dolar': cotacao
                    }
            elif tipo == 'BOLSA':
                passo = Decimal('0.01')
                valor_pad = valor.quantize(passo, rounding=ROUND_HALF_UP)
                with transaction.atomic():
                    ultima = (
                        CotacaoBolsa.objects.select_for_update()
                        .filter(empresa=empresa)
                        .order_by('-data_hora')
                        .first()
                    )
                    if ultima and ultima.valor == valor_pad:
                        return {
                            'criada': False,
                            'atualizada': False,
                            'ignorada': True,
                            'cotacao_bolsa': ultima
                        }
                    cotacao = CotacaoBolsa.objects.create(
                        data_hora=agora,
                        valor=valor_pad,
                        empresa=empresa,
                        criado_por=usuario,
                        atualizado_por=usuario,
                        observacoes='Atualizado automaticamente via crawler'
                    )
                    return {
                        'criada': True,
                        'cotacao_bolsa': cotacao
                    }
            else:
                return {
                    'criada': False,
                    'erro': f'Tipo de cotação inválido: {tipo}'
                }
        except Exception as e:
            logger.exception(f"Erro ao criar/atualizar cotação tipo {tipo}")
            return {
                'criada': False,
                'erro': str(e)
            }
        except Exception as e:
            logger.exception(f"Erro ao criar/atualizar cotação tipo {tipo}")
            return {
                'criada': False,
                'erro': str(e)
            }
    
    def _setup_selenium(self):
        """DEPRECATED: O pool de WebDrivers gerencia tudo automaticamente."""
        # Este método não faz nada - o pool gerencia os drivers
        logger.debug("⚠️ _setup_selenium() deprecated - usando WebDriverPool")
        pass
    
    def _cleanup(self):
        """DEPRECATED: O pool de WebDrivers gerencia cleanup automaticamente."""
        # O pool gerencia cleanup de drivers
        # Apenas limpamos a sessão requests
        if self.session:
            try:
                self.session.close()
            except:
                pass
        logger.debug("✅ Sessão requests limpa (drivers gerenciados pelo pool)")
    
    def get_pool_stats(self):
        """Retorna estatísticas do pool de WebDrivers."""
        return self.webdriver_pool.get_stats()


class CrawlerInvestingService:
    """Serviço especializado para crawling do Investing.com."""
    
    @staticmethod
    def criar_crawler_cafe_bolsa(empresa, usuario):
        """Cria configuração padrão para o crawler do café na bolsa."""
        crawler = CrawlerConfig.objects.create(
            nome='Café Arábica - Investing.com',
            tipo='BOLSA',
            url_origem='https://br.investing.com/commodities/us-coffee-c',
            css_selector='[data-test="instrument-price-last"]',
            periodicidade='30MIN',
            empresa=empresa,
            criado_por=usuario,
            timeout_segundos=30,
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            headers_customizados={
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            },
            regex_validacao=r'^\d+[.,]\d+$',
            valor_minimo=Decimal('100.00'),
            valor_maximo=Decimal('1000.00'),
            observacoes='Crawler automático para cotação do café arábica do Investing.com'
        )
        return crawler
    
    @staticmethod
    def criar_crawler_dolar(empresa, usuario):
        """Cria configuração padrão para o crawler do dólar."""
        crawler = CrawlerConfig.objects.create(
            nome='USD/BRL - Investing.com',
            tipo='DOLAR',
            url_origem='https://br.investing.com/currencies/usd-brl',
            css_selector='[data-test="instrument-price-last"]',
            periodicidade='15MIN',
            empresa=empresa,
            criado_por=usuario,
            timeout_segundos=30,
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            headers_customizados={
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            },
            regex_validacao=r'^\d+[.,]\d+$',
            valor_minimo=Decimal('3.00'),
            valor_maximo=Decimal('10.00'),
            observacoes='Crawler automático para cotação do dólar do Investing.com'
        )
        return crawler


class CrawlerBancoCentralService:
    """Serviço especializado para API do Banco Central do Brasil."""
    
    @staticmethod
    def criar_crawler_dolar_bcb(empresa, usuario):
        """Cria configuração para o crawler do dólar usando a API do BCB."""
        crawler = CrawlerConfig.objects.create(
            nome='Cotação Dólar - Banco Central do Brasil',
            tipo='DOLAR',
            metodo='JSON_API',
            url_origem='https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoDolarDia(dataCotacao=@data)?@data=%27{{data_hoje}}%27&$top=100&$format=json',
            json_path='value[0].cotacaoVenda',
            api_parametros={
                'data_hoje': '{{data_hoje}}',  # Será substituído pela data atual
                'formato': 'json',
                'top': 100
            },
            periodicidade='1HORA',
            empresa=empresa,
            criado_por=usuario,
            timeout_segundos=30,
            user_agent='Sistema de Cotações - Corretora',
            headers_customizados={
                'Accept': 'application/json',
                'Content-Type': 'application/json',
                'Cache-Control': 'no-cache'
            },
            regex_validacao=r'^\d+[.,]\d+$',
            valor_minimo=Decimal('3.00'),
            valor_maximo=Decimal('10.00'),
            observacoes='Crawler automático para cotação do dólar usando API oficial do Banco Central do Brasil'
        )
        return crawler