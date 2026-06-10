import argparse
import asyncio
import json
import time
import os
import random
import re
import requests
from datetime import datetime
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup
import subprocess
import sys
import cloudscraper
import discord
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv

# Configura encoding UTF-8
import codecs
sys.stdout.reconfigure(encoding='utf-8')

# Carrega variáveis de ambiente do arquivo .env
load_dotenv()

# ==========================================
# CONFIGURAÇÕES DO MONITOR
# ==========================================
TARGET_URL = "https://mudomix.com/market/items"
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1514261777897226331/_B_w1LLdz-noFqgCz0uXq-EnucQAy2LkKTiJ2dyrKCNb7Fjv2R9f4Ti9esCrTPX_ffv8"
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_GUILD_ID = os.getenv("DISCORD_GUILD_ID", "")
DISCORD_STATUS_CHANNEL = os.getenv("DISCORD_STATUS_CHANNEL", "")  # Canal para avisar status (on/off)
DESCONTO_ALVO_PERCENTUAL = 15.0  # % abaixo da média para considerar "Bom Negócio"
CHECK_INTERVAL = 60  # 1 minuto em segundos
HISTORY_FILE = "market_history.json"
TRACKING_STATE_FILE = "tracking_state.json"
MAX_HISTORY_LENGTH = 50
MAX_PAGES = 5  # Máximo de páginas a monitorar
TRACKED_ITEMS_FILE = "tracked_items.json"
DEFAULT_TRACKED_ITEMS = [
    "bone helm",
    "luck dd +13",
    "luck dd",
    "add money amount drop rate",
    "luck zen"
]
PRIORITY_CATEGORIES = {
    "luck+dd+13": {
        "keyword_groups": [
            ["luck", "damage reduction", "+13"],
            ["luck", "add damage reduction", "+13"]
        ],
        "label": "Luck+DD +13"
    },
    "luck+dd": {
        "keyword_groups": [
            ["luck", "damage reduction"],
            ["luck", "add damage reduction"]
        ],
        "label": "Luck+DD"
    },
    "addmoneyamountdroprate": {
        "keyword_groups": [
            ["add money amount drop rate"],
            ["money amount drop rate"]
        ],
        "label": "AddMoneyAmountDropRate"
    },
    "luck+zen": {
        "keyword_groups": [
            ["luck", "zen"]
        ],
        "label": "Luck+Zen"
    }
}

SEARCH_TERMS = [
    "bone helm",
    "luck dd +13",
    "luck dd",
    "add money amount drop rate",
    "luck zen"
]

DEFAULT_TRACKING_STATE = {
    "enabled": True,
    "custom_query": None
}

# ==========================================
# VARIÁVEIS DE ESTADO DO MONITOR
# ==========================================
monitoring_active = False
custom_query = None

# ==========================================
# CLASSE DO BOT DISCORD COM COMMANDS
# ==========================================

class MarketMonitorBot(commands.Bot):
    def __init__(self):
        # Define os intents necessários para o bot
        intents = discord.Intents.default()
        intents.message_content = True  # Para ler o conteúdo das mensagens
        intents.members = True          # Para informações de membros
        intents.presences = True        # Para status de presença
        super().__init__(command_prefix="!", intents=intents) # O prefixo '!' é opcional para comandos slash

    async def setup_hook(self):
        # Sincroniza os comandos slash com o servidor (guilda) especificado
        # Isso faz com que os comandos apareçam mais rápido durante o desenvolvimento
        if DISCORD_GUILD_ID:
            try:
                guild = discord.Object(id=int(DISCORD_GUILD_ID))
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                log(f"✅ Comandos slash sincronizados para a guilda {DISCORD_GUILD_ID}")
            except Exception as e:
                log(f"❌ Erro ao sincronizar comandos slash para a guilda {DISCORD_GUILD_ID}: {e}")
        else:
            # Se não houver GUILD_ID, sincroniza globalmente (pode levar até 1 hora)
            await self.tree.sync()
            log("✅ Comandos slash sincronizados globalmente (pode levar até 1 hora).")

    async def on_ready(self):
        log(f'✅ Discord bot conectado como {self.user}')
        # Inicia o loop de monitoramento em segundo plano assim que o bot estiver pronto
        self.loop.create_task(self.market_monitor_background_task())

    async def market_monitor_background_task(self):
        """Loop de monitoramento de mercado em segundo plano."""
        global monitoring_active, custom_query
        
        await self.wait_until_ready() # Espera até o bot estar completamente pronto
        log("Loop de monitoramento iniciado em segundo plano.")
        while not self.is_closed():
            if monitoring_active:
                log(f"--- Executando verificação de mercado (Query: {custom_query if custom_query else 'Padrão'}) ---")
                
                # AQUI VOCÊ CHAMARÁ A FUNÇÃO PRINCIPAL DO SEU MONITOR
                # Por exemplo: await asyncio.to_thread(fetch_and_analyze, custom_query=custom_query)
                # Certifique-se de que fetch_and_analyze seja compatível com async/await ou use to_thread
                
                # Exemplo de como chamar sua função principal de monitoramento
                # Se fetch_and_analyze não for assíncrona, use asyncio.to_thread
                await asyncio.to_thread(fetch_and_analyze, custom_query=custom_query)

                await asyncio.sleep(CHECK_INTERVAL)
            else:
                # Se estiver inativo, espera um pouco e verifica novamente
                await asyncio.sleep(10) # Espera mais tempo para não consumir CPU desnecessariamente

# ==========================================
# CONFIGURAÇÕES DE VPN
# ==========================================
USE_VPN = True
VPN_PROVIDER = "protonvpn"
VPN_SERVER = None
SOCKS5_PROXY = "socks5://127.0.0.1:1080"

# Headers para simular navegador real
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'pt-BR,pt;q=0.9',
}

def log(msg):
    """Função simples para log no terminal com timestamp."""
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

# ==========================================# FUNÇÕES DE VPN
# ==========================================

def check_vpn_installed():
    try:
        subprocess.run(["protonvpn", "--version"], capture_output=True, check=True, timeout=10)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return False


def install_vpn_client():
    log("⚠️ ProtonVPN CLI não encontrado. Tentando instalar...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "protonvpn-cli"], check=True, timeout=120)
        log("✅ ProtonVPN CLI instalado com sucesso.")
        return True
    except Exception as e:
        log(f"❌ Falha ao instalar ProtonVPN CLI: {e}")
        return False


def connect_vpn():
    if not USE_VPN:
        log("❌ A VPN deve estar ativa. Ajuste USE_VPN = True.")
        return False

    if not check_vpn_installed():
        if not install_vpn_client():
            return False

    try:
        if VPN_SERVER:
            log(f"🔐 Conectando à ProtonVPN no servidor {VPN_SERVER}...")
            subprocess.run(["protonvpn", "connect", "--server", VPN_SERVER], capture_output=True, check=True, timeout=120)
        else:
            log("🔐 Conectando à ProtonVPN no melhor servidor disponível...")
            subprocess.run(["protonvpn", "connect", "-f"], capture_output=True, check=True, timeout=120)
        log("✅ Conectado à VPN ProtonVPN.")
        return True
    except Exception as e:
        log(f"❌ Erro ao conectar à ProtonVPN: {e}")
        return False


def disconnect_vpn():
    if not USE_VPN:
        return True
    try:
        log("🔓 Desconectando da ProtonVPN...")
        subprocess.run(["protonvpn", "disconnect"], capture_output=True, check=True, timeout=60)
        log("✅ VPN desconectada.")
        return True
    except Exception as e:
        log(f"❌ Erro ao desconectar da VPN: {e}")
        return False


def get_vpn_status():
    if not USE_VPN:
        return "VPN desativada"
    try:
        result = subprocess.run(["protonvpn", "status"], capture_output=True, text=True, timeout=20)
        return result.stdout.strip()
    except Exception as e:
        return f"Erro ao verificar status VPN: {e}"

# ==========================================
# FUNÇÕES DE PREÇO
# ==========================================

def clean_price(price_str):
    """
    Limpa a string de preço e converte para float.
    Ex: 'R$ 2,00' ou 'R$ 2.00' -> 2.00
    """
    try:
        if not price_str:
            return None
        # Remove tudo que não é número ou separador decimal
        clean_str = price_str.lower().replace('r$', '').replace('créditos', '').strip()
        clean_str = clean_str.replace('.', '').replace(',', '.')  # Converte vírgula em ponto
        return float(clean_str)
    except Exception as e:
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


def load_tracked_items():
    """Carrega palavras-chave rastreadas de arquivo ou usa o padrão."""
    if os.path.exists(TRACKED_ITEMS_FILE):
        try:
            with open(TRACKED_ITEMS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    return [str(item).strip() for item in data if item]
        except Exception as e:
            log(f"Erro ao carregar itens rastreados: {e}")
    return DEFAULT_TRACKED_ITEMS


def normalize_text(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.lower()).strip()


def categorize_item(name, details):
    """Classifica o item em uma categoria de prioridade com base nos detalhes."""
    normalized = normalize_text(f"{name} {details}")
    for category, info in PRIORITY_CATEGORIES.items():
        for group in info.get("keyword_groups", []):
            if all(keyword in normalized for keyword in group):
                return info["label"]
    return None


def fetch_tooltip_details(scraper, tooltip_url, proxies=None):
    """Busca os detalhes do tooltip do item para classificação por atributos."""
    if not tooltip_url:
        return ""
    try:
        full_url = urljoin("https://mudomix.com", tooltip_url)
        response = scraper.get(full_url, timeout=20, proxies=proxies)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        return normalize_text(soup.get_text(separator=' ', strip=True))
    except Exception as e:
        log(f"   ❌ Falha ao buscar tooltip {tooltip_url}: {e}")
        return ""


def save_history(history):
    """Salva o histórico de preços em JSON."""
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=4, ensure_ascii=False)
    except Exception as e:
        log(f"Erro ao salvar histórico: {e}")


def load_tracking_state():
    if os.path.exists(TRACKING_STATE_FILE):
        try:
            with open(TRACKING_STATE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            log(f"Erro ao carregar estado de tracking: {e}")
    return DEFAULT_TRACKING_STATE.copy()


def save_tracking_state(state):
    try:
        with open(TRACKING_STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=4, ensure_ascii=False)
    except Exception as e:
        log(f"Erro ao salvar estado de tracking: {e}")


def set_tracking_state(enabled=None, custom_query=None):
    state = load_tracking_state()
    if enabled is not None:
        state["enabled"] = enabled
    if custom_query is not None:
        state["custom_query"] = custom_query
    save_tracking_state(state)
    return state


def get_active_query():
    state = load_tracking_state()
    if not state.get("enabled", True):
        return None
    return state.get("custom_query")


def get_average_price(key, current_price, history):
    """Calcula o preço médio por chave de histórico."""
    if key not in history:
        history[key] = []
    
    history[key].append(current_price)
    
    if len(history[key]) > MAX_HISTORY_LENGTH:
        history[key] = history[key][-MAX_HISTORY_LENGTH:]
    
    prices = history[key]
    if len(prices) > 1:
        historical_avg = sum(prices[:-1]) / len(prices[:-1])
        return historical_avg
    else:
        return current_price

# ==========================================
# FUNÇÕES DE DISCORD
# ==========================================

def send_discord_alert(item_name, current_price, avg_price, discount_pct, item_url=None, alert_type="desconto", item_category=None, search_query=None):
    """Envia alerta para Discord com informações completas e link."""
    
    if not item_url:
        item_url = f"{TARGET_URL}?search={quote_plus(search_query or item_name)}"
    
    if alert_type == "desconto":
        title = f"🚨 {item_name} está BARATO! 🚨"
        color = 16711680  # Vermelho
        description = f"O item está com preço abaixo da média. Aproveite! 🎁"
    elif alert_type == "aumento":
        title = f"📈 {item_name} subiu de preço! 📈"
        color = 16776960  # Amarelo
        description = f"O item está mais caro que a média. Cuidado ao comprar. ⚠️"
    else:
        title = f"💰 Monitorando {item_name} 💰"
        color = 65280  # Verde
        description = f"Monitorando o preço deste item..."
    
    embed = {
        "title": title,
        "description": description,
        "color": color,
        "url": item_url,
        "fields": [
            {"name": "📦 ITEM", "value": item_name, "inline": False},
            {"name": "🔎 Busca", "value": search_query or "N/A", "inline": True},
            {"name": "🏷️ Categoria", "value": item_category or "N/A", "inline": True},
            {"name": "💵 Preço Atual", "value": f"R$ {current_price:.2f} Créditos", "inline": True},
            {"name": "📊 Média Histórica", "value": f"R$ {avg_price:.2f} Créditos", "inline": True},
            {"name": "📈 Variação", "value": f"{discount_pct:+.1f}%", "inline": True},
            {"name": "🔗 Link da página", "value": f"[Clique aqui]({item_url})", "inline": False}
        ],
        "footer": {"text": "Mu Domix Market Monitor 📊"},
        "timestamp": datetime.utcnow().isoformat()
    }

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json={"embeds": [embed]}, timeout=10)
        response.raise_for_status()
        log(f"✅ Alerta enviado para Discord: {item_name}")
    except Exception as e:
        log(f"❌ Erro ao enviar para Discord: {e}")

# ==========================================
# FUNÇÕES DE SCRAPING
# ==========================================

def extract_items_from_html(soup, scraper, search_query, proxies=None):
    """Extrai itens e preços do HTML usando os cards da página e buscar tooltip para filtro."""
    items = []

    for card in soup.select('div.product'):
        try:
            name_elem = card.select_one('div.product-name span') or card.select_one('div.product-name')
            price_elem = card.select_one('div.product-price span')
            tooltip_div = card.select_one('div.product-image')

            if not name_elem or not price_elem:
                continue

            name = name_elem.get_text(strip=True)
            price_str = price_elem.get_text(strip=True)
            price_value = clean_price(price_str)
            if price_value is None:
                continue

            tooltip_url = tooltip_div.get('data-tooltip-url') if tooltip_div else None
            tooltip_details = fetch_tooltip_details(scraper, tooltip_url, proxies=proxies)
            category = categorize_item(name, tooltip_details)

            if not category:
                continue

            items.append({
                "item_name": name,
                "price": price_str,
                "price_value": price_value,
                "tooltip_url": tooltip_url,
                "tooltip_details": tooltip_details,
                "category": category,
                "search_query": search_query
            })
        except Exception:
            continue

    return items

def search_best_item_for_query(search_query, proxies=None):
    """Busca o melhor item correspondente a uma query em múltiplas páginas."""
    best_item = None
    unique_keys = set()
    scraper = cloudscraper.create_scraper()

    for page in range(1, MAX_PAGES + 1):
        search_url = f"{TARGET_URL}?search={quote_plus(search_query)}&page={page}&order=selling_start_date_desc"
        log(f"📡 Buscando '{search_query}' na página {page}...")

        response = scraper.get(search_url, timeout=20, proxies=proxies)
        response.raise_for_status()

        html_content = response.text
        soup = BeautifulSoup(html_content, 'html.parser')

        page_items = extract_items_from_html(soup, scraper, search_query, proxies=proxies)
        if not page_items:
            log(f"   ⚠️  Página {page}: Nenhum item encontrado para '{search_query}' (fim da busca?)")
            break

        log(f"   ✅ Página {page}: {len(page_items)} itens encontrados para '{search_query}'")
        for item in page_items:
            item["item_url"] = search_url
            item["search_query"] = search_query
            unique_key = f"{item['item_name']}|{item.get('tooltip_url', '')}|{item['search_query']}"
            if unique_key in unique_keys:
                continue
            unique_keys.add(unique_key)

            if best_item is None or item["price_value"] < best_item["price_value"]:
                best_item = item

        time.sleep(random.uniform(2, 4))

    return best_item


def fetch_and_analyze(custom_query=None):
    """Faz o scraping de múltiplas páginas e analisa os preços."""
    log("🔍 Iniciando varredura do mercado por termo de busca...")

    all_items = []
    tracked_terms = [custom_query] if custom_query else load_tracked_items()

    proxies = None
    if USE_VPN and VPN_PROVIDER == "socks5":
        proxies = {
            'http': SOCKS5_PROXY,
            'https': SOCKS5_PROXY,
        }

    for search_query in tracked_terms:
        try:
            best_item = search_best_item_for_query(search_query, proxies=proxies)
            if not best_item:
                continue
            all_items.append(best_item)
        except Exception as e:
            log(f"   ❌ Erro ao buscar melhor item para '{search_query}': {e}")

    if not all_items:
        log("❌ Nenhum item encontrado em nenhuma página")
        return

    log(f"✅ Total de {len(all_items)} itens encontrados em todas as páginas!")

    history = load_history()
    alertas = {"desconto": 0, "aumento": 0, "novo": 0}

    for item_data in all_items:
        name = item_data.get('item_name')
        price_str = item_data.get('price')
        
        if not name or not price_str:
            continue
            
        current_price = clean_price(price_str)
        if current_price is None:
            continue
        
        history_key = f"{name}|{item_data.get('category')}|{item_data.get('search_query')}"
        avg_price = get_average_price(history_key, current_price, history)
        
        # Se tem histórico (mais de 1 preço registrado)
        if len(history.get(history_key, [])) > 1:
            discount = avg_price - current_price
            discount_pct = (discount / avg_price) * 100 if avg_price > 0 else 0
            
            # ALERTA 1: Desconto significativo (preço baixo)
            if discount_pct >= DESCONTO_ALVO_PERCENTUAL:
                log(f"🎯 BOM NEGÓCIO! {name} ({item_data.get('category')})")
                log(f"   💰 Preço: R$ {current_price:.2f} | Média: R$ {avg_price:.2f} | Desconto: {discount_pct:.1f}%")
                send_discord_alert(
                    name,
                    current_price,
                    avg_price,
                    discount_pct,
                    item_url=item_data.get('item_url'),
                    alert_type="desconto",
                    item_category=item_data.get('category'),
                    search_query=item_data.get('search_query')
                )
                alertas["desconto"] += 1
            
            elif discount_pct < -10:
                log(f"⚠️  PREÇO ALTO! {name} ({item_data.get('category')})")
                log(f"   💸 Preço: R$ {current_price:.2f} | Média: R$ {avg_price:.2f} | Aumento: {abs(discount_pct):.1f}%")
                send_discord_alert(
                    name,
                    current_price,
                    avg_price,
                    discount_pct,
                    item_url=item_data.get('item_url'),
                    alert_type="aumento",
                    item_category=item_data.get('category'),
                    search_query=item_data.get('search_query')
                )
                alertas["aumento"] += 1
        else:
            # Primeiro registro do item
            log(f"📝 Novo item: {name} - R$ {current_price:.2f} Créditos")
            alertas["novo"] += 1

    save_history(history)
    log(f"📊 Varredura concluída - Itens: {len(all_items)} | Descontos: {alertas['desconto']} | Aumentos: {alertas['aumento']} | Novos: {alertas['novo']}")

# ==========================================
# FUNÇÃO PRINCIPAL
# ==========================================

# Instancia o bot
bot = MarketMonitorBot()

@bot.tree.command(name="tracking", description="Gerencia o monitoramento de itens.")
@app_commands.describe(
    action="Ação: 'on' (ativar), 'off' (desativar), 'query' (definir busca) ou vazio para status.",
    value="Valor para a ação (ex: 'bronze armor zen' para query)."
)
async def tracking(interaction: discord.Interaction, action: str = None, value: str = None):
    global monitoring_active, custom_query

    # Função auxiliar para postar no canal de status
    async def post_status_message(title, description, color_val):
        if DISCORD_STATUS_CHANNEL:
            try:
                channel = bot.get_channel(int(DISCORD_STATUS_CHANNEL))
                if channel:
                    embed = discord.Embed(title=title, description=description, color=color_val)
                    embed.add_field(name="👤 Usuário", value=interaction.user.mention, inline=False)
                    embed.add_field(name="⏰ Hora", value=f"<t:{int(datetime.now().timestamp())}:T>", inline=False)
                    if custom_query:
                        embed.add_field(name="🔍 Query Ativa", value=custom_query, inline=False)
                    embed.set_footer(text="Mu Domix Market Monitor")
                    await channel.send(embed=embed)
                else:
                    log(f"❌ Canal não encontrado! ID: {DISCORD_STATUS_CHANNEL}")
            except Exception as e:
                log(f"❌ Erro ao postar no canal de status: {type(e).__name__}: {e}")

    if action == "on":
        monitoring_active = True
        await interaction.response.send_message("✅ Monitoramento de mercado **ativado**!", ephemeral=True)
        await post_status_message("🟢 MONITOR LIGADO", "O monitoramento de mercado foi **ativado**! 🚀", discord.Color.green())
        log(f"✅ Monitoramento ativado por {interaction.user.name}")
    
    elif action == "off":
        monitoring_active = False
        await interaction.response.send_message("❌ Monitoramento de mercado **desativado**.", ephemeral=True)
        await post_status_message("🔴 MONITOR DESLIGADO", "O monitoramento de mercado foi **desativado**! ⏹️", discord.Color.red())
        log(f"❌ Monitoramento desativado por {interaction.user.name}")
    
    elif action == "query" and value:
        custom_query = value
        monitoring_active = True # Ativa o monitoramento ao definir uma nova query
        await interaction.response.send_message(f"🔍 Monitoramento **ativado** com a query: `{value}`", ephemeral=True)
        await post_status_message("🟡 NOVA QUERY DEFINIDA", f"Monitor ativado com busca customizada: **{value}** 🎯", discord.Color.gold())
        log(f"🔍 Query customizada '{value}' ativada por {interaction.user.name}")
    
    elif action is None:
        # Mostra o status atual
        status = "✅ **ATIVO**" if monitoring_active else "❌ **INATIVO**"
        q_text = f"`{custom_query}`" if custom_query else "*Padrão (bone helm, luck dd +13, etc)*"
        
        embed = discord.Embed(title="📊 Status do Monitor de Mercado", color=discord.Color.blue())
        embed.add_field(name="Estado", value=status, inline=True)
        embed.add_field(name="Intervalo", value=f"{CHECK_INTERVAL}s", inline=True)
        embed.add_field(name="Query Atual", value=q_text, inline=False)
        embed.add_field(name="Páginas", value=f"1-{MAX_PAGES}", inline=True)
        embed.add_field(name="Threshold", value=f"{DESCONTO_ALVO_PERCENTUAL}%", inline=True)
        embed.add_field(name="💾 Histórico", value=HISTORY_FILE, inline=True)
        embed.set_footer(text="Use /tracking on|off|query <valor> para alterar. Avisos no canal de status!")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        log(f"📊 Status solicitado por {interaction.user.name}")
    
    else:
        await interaction.response.send_message(
            "⚠️ **Comando inválido!**\n\n"
            "Uso correto:\n"
            "• `/tracking` - Ver status completo\n"
            "• `/tracking on` - Ativar monitor\n"
            "• `/tracking off` - Desativar monitor\n"
            "• `/tracking query bronze armor zen` - Busca customizada",
            ephemeral=True
        )


def monitor_loop(args):
    proxies = None
    if USE_VPN and VPN_PROVIDER == "socks5":
        proxies = {
            'http': SOCKS5_PROXY,
            'https': SOCKS5_PROXY,
        }

    while True:
        try:
            state = load_tracking_state()
            if not state.get("enabled", True):
                log("⏸️ Tracking desativado, aguardando comando /tracking on")
            else:
                custom_query = state.get("custom_query")
                fetch_and_analyze(custom_query=custom_query)
        except Exception as e:
            log(f"❌ Erro no monitor de background: {e}")
        time.sleep(CHECK_INTERVAL)


def main():
    parser = argparse.ArgumentParser(description='Mu Domix Market Monitor')
    parser.add_argument('--query', '-q', help='Consulta customizada, ex: "bronze armor add zen"')
    parser.add_argument('--no-vpn', action='store_true', help='Rodar sem VPN para teste local')
    parser.add_argument('--bot', action='store_true', help='Rodar com bot Discord para receber comando /tracking')
    parser.add_argument('--guild', help='ID da guilda Discord para sincronizar comandos de slash')
    args = parser.parse_args()

    if args.no_vpn:
        global USE_VPN
        USE_VPN = False

    log("=" * 60)
    log("🤖 MU DOMIX MARKET MONITOR v3.0 - MULTIPÁGINAS")
    log(f"🌐 Monitorando: {TARGET_URL}")
    log(f"📄 Páginas: 1-{MAX_PAGES}")
    log(f"⏱️  Intervalo: {CHECK_INTERVAL}s")
    log(f"💰 Limiar de Desconto: {DESCONTO_ALVO_PERCENTUAL}%")
    log(f"📊 Histórico: {HISTORY_FILE}")
    if args.query:
        log(f"🔎 Consulta customizada: {args.query}")
    if args.bot:
        log("🤖 Modo bot Discord ativado")
        log(f"📛 Token bot presente: {'sim' if DISCORD_BOT_TOKEN else 'não'}")
        if args.guild or DISCORD_GUILD_ID:
            log(f"🛡️ Guilda de comando: {args.guild or DISCORD_GUILD_ID}")
    log("=" * 60)

    if args.bot:
        if not DISCORD_BOT_TOKEN:
            log("❌ DISCORD_BOT_TOKEN não configurado. Não é possível iniciar o bot.")
            return

        # Se a VPN for usada, conecte antes de iniciar o bot
        if USE_VPN:
            if not connect_vpn():
                log("❌ Não foi possível conectar à VPN. O monitor não pode continuar sem VPN.")
                return
            log(f"Status VPN:\n{get_vpn_status()}")
        
        # Inicia o bot
        bot.run(DISCORD_BOT_TOKEN)
        return

    # Lógica de monitoramento sem o bot (se o --bot não for usado)
    try:
        if USE_VPN:
            if not connect_vpn():
                log("❌ Não foi possível conectar à VPN. O monitor não pode continuar sem VPN.")
                return
            log(f"Status VPN:\n{get_vpn_status()}")

        iteration = 0
        while True:
            iteration += 1
            log(f"\n--- Ciclo #{iteration} às {datetime.now().strftime('%H:%M:%S')} ---")
            fetch_and_analyze(custom_query=args.query)
            log(f"⏳ Próxima varredura em {CHECK_INTERVAL}s...")
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        log("\n⛔ Monitoramento interrompido pelo usuário")
    except Exception as e:
        log(f"❌ Erro fatal: {e}")
    finally:
        if USE_VPN:
            disconnect_vpn()
        log("✅ Programa finalizado")

if __name__ == "__main__":
    main()
