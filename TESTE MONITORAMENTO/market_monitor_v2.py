import json
import time
import os
import random
import requests
from datetime import datetime
from bs4 import BeautifulSoup
import subprocess
import sys
import cloudscraper

# ==========================================
# CONFIGURAÇÕES DO MONITOR
# ==========================================
TARGET_URL = "https://mudomix.com/market/items"
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1514261777897226331/_B_w1LLdz-noFqgCz0uXq-EnucQAy2LkKTiJ2dyrKCNb7Fjv2R9f4Ti9esCrTPX_ffv8"
DESCONTO_ALVO_PERCENTUAL = 15.0  # % abaixo da média para considerar "Bom Negócio"
CHECK_INTERVAL = 10  # 2 minutos em segundos
HISTORY_FILE = "market_history.json"
MAX_HISTORY_LENGTH = 50  # Máximo de preços a manter no histórico por item

# ==========================================
# CONFIGURAÇÕES DE VPN
# ==========================================
USE_VPN = False  # Ativar/desativar VPN (mantém desativado por padrão para evitar problemas)
VPN_PROVIDER = "protonvpn"  # Provedor VPN: "protonvpn" ou "socks5"
VPN_SERVER = None  # Ex: "br-01.protonvpn.net" ou None para seleção automática
SOCKS5_PROXY = "socks5://127.0.0.1:1080"  # Se usar proxy SOCKS5 manual

# Headers para simular navegador real
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'pt-BR,pt;q=0.9',
    'Accept-Encoding': 'gzip, deflate',
    'DNT': '1',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1'
}

def log(msg):
    """Função simples para log no terminal com timestamp."""
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

# ==========================================
# FUNÇÕES DE VPN
# ==========================================

def check_vpn_installed():
    """Verifica se ProtonVPN CLI está instalado."""
    try:
        subprocess.run(["protonvpn", "--version"], capture_output=True, check=True, timeout=5)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return False

def install_vpn_client():
    """Tenta instalar ProtonVPN CLI."""
    log("ProtonVPN CLI não detectado. Tentando instalar...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "protonvpn-cli"], check=True, timeout=60)
        log("✅ ProtonVPN CLI instalado com sucesso!")
        return True
    except Exception as e:
        log(f"❌ Erro ao instalar ProtonVPN CLI: {e}")
        log("Você pode instalar manualmente com: pip install protonvpn-cli")
        return False

def connect_vpn():
    """Conecta à VPN ProtonVPN."""
    if not USE_VPN:
        log("⏭️  VPN desativada na configuração")
        return True
    
    if not check_vpn_installed():
        log("⚠️  ProtonVPN CLI não está instalado")
        if not install_vpn_client():
            log("❌ Impossível usar VPN. Continuando sem VPN...")
            return False
    
    try:
        if VPN_SERVER:
            log(f"🔐 Conectando à VPN ProtonVPN ({VPN_SERVER})...")
            subprocess.run(["protonvpn", "connect", "--server", VPN_SERVER], 
                         capture_output=True, check=True, timeout=30)
        else:
            log("🔐 Conectando à VPN ProtonVPN (servidor automático)...")
            subprocess.run(["protonvpn", "connect", "-f"], 
                         capture_output=True, check=True, timeout=30)
        
        log("✅ Conectado à VPN com sucesso!")
        time.sleep(3)  # Aguarda estabilização da conexão
        return True
    except Exception as e:
        log(f"❌ Erro ao conectar à VPN: {e}")
        return False

def disconnect_vpn():
    """Desconecta da VPN ProtonVPN."""
    if not USE_VPN:
        return True
    
    try:
        log("🔓 Desconectando da VPN...")
        subprocess.run(["protonvpn", "disconnect"], capture_output=True, check=True, timeout=30)
        log("✅ VPN desconectada")
        return True
    except Exception as e:
        log(f"❌ Erro ao desconectar da VPN: {e}")
        return False

def get_vpn_status():
    """Obtém o status da conexão VPN."""
    if not USE_VPN:
        return "VPN desativada"
    
    try:
        result = subprocess.run(["protonvpn", "status"], capture_output=True, text=True, timeout=10)
        return result.stdout.strip()
    except Exception as e:
        return f"Erro ao verificar status: {e}"

# ==========================================
# FUNÇÕES DE PREÇO
# ==========================================

def clean_price(price_str):
    """
    Limpa a string de preço e converte para float.
    Ex: 'R$ 800,00' -> 800.00
    """
    try:
        if not price_str:
            return None
        clean_str = price_str.lower().replace('r$', '').replace('each', '').strip()
        clean_str = clean_str.replace('.', '').replace(',', '.')
        return float(clean_str)
    except Exception as e:
        # log(f"Erro ao limpar preço '{price_str}': {e}")
        return None

def load_history():
    """Carrega o histórico de preços do arquivo JSON."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            log(f"Erro ao carregar histórico: {e}")
            return {}
    return {}

def save_history(history):
    """Salva o histórico de preços em JSON."""
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=4, ensure_ascii=False)
    except Exception as e:
        log(f"Erro ao salvar histórico: {e}")

def get_average_price(item_name, current_price, history):
    """Calcula o preço médio do item."""
    if item_name not in history:
        history[item_name] = []
    
    history[item_name].append(current_price)
    
    if len(history[item_name]) > MAX_HISTORY_LENGTH:
        history[item_name] = history[item_name][-MAX_HISTORY_LENGTH:]
    
    prices = history[item_name]
    if len(prices) > 1:
        historical_avg = sum(prices[:-1]) / len(prices[:-1])
        return historical_avg
    else:
        return current_price

# ==========================================
# FUNÇÕES DE DISCORD
# ==========================================

def send_discord_alert(item_name, current_price, avg_price, discount_pct):
    """Envia alerta para Discord."""
    embed = {
        "title": "🚨 ALERTA DE OPORTUNIDADE 🚨",
        "description": f"O item **{item_name}** está com um excelente preço!",
        "color": 16711680,
        "url": TARGET_URL,
        "fields": [
            {"name": "Item", "value": item_name, "inline": False},
            {"name": "Preço Atual", "value": f"R$ {current_price:.2f}", "inline": True},
            {"name": "Média de Preço", "value": f"R$ {avg_price:.2f}", "inline": True},
            {"name": "Desconto", "value": f"🔥 {discount_pct:.1f}% abaixo da média", "inline": False}
        ],
        "footer": {"text": "Mu Domix Market Monitor"},
        "timestamp": datetime.utcnow().isoformat()
    }

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json={"embeds": [embed]}, timeout=10)
        response.raise_for_status()
        log(f"✅ Alerta enviado para o Discord: {item_name}")
    except Exception as e:
        log(f"❌ Erro ao enviar alerta para o Discord: {e}")

# ==========================================
# FUNÇÕES DE SCRAPING
# ==========================================

def fetch_and_analyze():
    """Faz o scraping da página e analisa os preços."""
    log("Iniciando varredura do mercado...")
    
    try:
        # Define proxies se usar SOCKS5
        proxies = None
        if USE_VPN and VPN_PROVIDER == "socks5":
            proxies = {
                'http': SOCKS5_PROXY,
                'https': SOCKS5_PROXY,
            }
            log(f"🔐 Usando proxy SOCKS5: {SOCKS5_PROXY}")
        
        # Faz a requisição HTTP com cloudscraper (contorna Cloudflare)
        log("Tentando acessar com cloudscraper...")
        scraper = cloudscraper.create_scraper()
        response = scraper.get(TARGET_URL, timeout=20, proxies=proxies)
        response.raise_for_status()
        
        html_content = response.text
        
    except requests.exceptions.RequestException as e:
        log(f"❌ Erro ao acessar o site: {e}")
        return
    except Exception as e:
        log(f"❌ Erro geral ao acessar: {e}")
        return

    # Parseia o HTML
    soup = BeautifulSoup(html_content, 'html.parser')
    
    items = []
    
    # Tenta diferentes estruturas de mercado
    # Estrutura 1: div com classe market-item
    item_cards = soup.find_all('div', class_='market-item')
    
    for card in item_cards:
        try:
            name_elem = card.find('h3', class_='item-name')
            price_elem = card.find('span', class_='item-price')
            if name_elem and price_elem:
                name = name_elem.text.strip()
                price_str = price_elem.text.strip()
                items.append({"item_name": name, "price": price_str})
        except:
            continue

    # Estrutura 2: Tabela (se não encontrou div cards)
    if not items:
        log("Procurando por estrutura de tabela...")
        rows = soup.find_all('tr')
        for row in rows:
            cols = row.find_all('td')
            if len(cols) >= 2:
                try:
                    name = cols[0].text.strip()
                    price_str = cols[1].text.strip()
                    if "R$" in price_str or "Créditos" in price_str or any(c.isdigit() for c in price_str):
                        items.append({"item_name": name, "price": price_str})
                except:
                    continue

    # Estrutura 3: Lista genérica
    if not items:
        log("Procurando por estrutura genérica...")
        all_text = soup.get_text()
        if "R$" in all_text or "Créditos" in all_text:
            log("⚠️  HTML encontrado, mas estrutura não reconhecida")
            log("Dica: Inspecione o site manualmente (F12) e informe a estrutura dos cards")
        else:
            log("❌ Nenhum item com preço encontrado. Site pode estar bloqueando ou mudou de estrutura.")
            log(f"HTML recebido ({len(html_content)} bytes). Inspecione o arquivo debug_html.txt")
            with open("debug_html.txt", "w", encoding="utf-8") as f:
                f.write(html_content[:5000])  # Salva os primeiros 5000 caracteres
            return

    if not items:
        log("❌ Nenhum item extraído. O HTML pode estar diferente do esperado.")
        return

    log(f"✅ {len(items)} itens encontrados!")

    history = load_history()
    novos_alertas = 0

    for item_data in items:
        name = item_data.get('item_name')
        price_str = item_data.get('price')
        
        if not name or not price_str:
            continue
            
        current_price = clean_price(price_str)
        if current_price is None:
            continue
            
        # log(f"Analisando: {name} | Preço: R$ {current_price:.2f}")
        
        avg_price = get_average_price(name, current_price, history)
        
        if len(history.get(name, [])) > 1:
            discount = avg_price - current_price
            discount_pct = (discount / avg_price) * 100 if avg_price > 0 else 0
            
            if discount_pct >= DESCONTO_ALVO_PERCENTUAL:
                log(f"🎯 OPORTUNIDADE: {name} (R$ {current_price:.2f} vs Média R$ {avg_price:.2f} - Desconto de {discount_pct:.1f}%)")
                send_discord_alert(name, current_price, avg_price, discount_pct)
                novos_alertas += 1

    save_history(history)
    log(f"Varredura concluída. Itens processados: {len(items)}. Oportunidades encontradas: {novos_alertas}")

# ==========================================
# FUNÇÃO PRINCIPAL
# ==========================================

def main():
    log("=" * 50)
    log("🤖 Iniciando Mu Domix Market Monitor v2.0")
    log(f"🌐 Alvo: {TARGET_URL}")
    log(f"⏱️  Intervalo: {CHECK_INTERVAL} segundos")
    log(f"💰 Desconto Alvo: {DESCONTO_ALVO_PERCENTUAL}%")
    
    # Status da VPN
    if USE_VPN:
        log(f"🔐 Modo VPN: ATIVADO ({VPN_PROVIDER.upper()})")
    else:
        log("🔓 Modo VPN: DESATIVADO")
    
    log("=" * 50)
    
    # Conectar à VPN
    vpn_connected = False
    if USE_VPN and VPN_PROVIDER == "protonvpn":
        vpn_connected = connect_vpn()
        if vpn_connected:
            log(f"Status VPN:\n{get_vpn_status()}")
    
    try:
        iteration = 0
        while True:
            iteration += 1
            log(f"\n--- Ciclo #{iteration} ---")
            fetch_and_analyze()
            log(f"⏳ Aguardando {CHECK_INTERVAL} segundos para o próximo ciclo...")
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        log("\n⛔ Monitoramento encerrado pelo usuário.")
    except Exception as e:
        log(f"❌ Erro fatal: {e}")
    finally:
        # Desconectar da VPN
        if vpn_connected:
            disconnect_vpn()
        
        log("✅ Programa finalizado")

if __name__ == "__main__":
    main()
