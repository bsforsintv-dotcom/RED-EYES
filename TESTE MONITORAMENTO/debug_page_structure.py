import cloudscraper
from bs4 import BeautifulSoup
import re

URL = "https://mudomix.com/market/items"

print("[*] Acessando página do mercado...")
scraper = cloudscraper.create_scraper()
response = scraper.get(URL, timeout=20)
print(f"[✓] Status: {response.status_code}")

html = response.text

# Salva arquivo completo
with open("debug_page_complete.html", "w", encoding="utf-8") as f:
    f.write(html)
print("[✓] HTML completo salvo em debug_page_complete.html")

soup = BeautifulSoup(html, 'html.parser')

# Procura por padrões de preço no HTML bruto
precos = re.findall(r'R\$\s*[\d.,]+', html)
print(f"\n[✓] Encontrados {len(precos)} preços no HTML: {precos[:5]}")

# Procura por elementos que contenham "créditos"
creditos_elements = soup.find_all(string=re.compile(r'créditos', re.IGNORECASE))
print(f"[✓] Encontrados {len(creditos_elements)} elementos com 'créditos': {creditos_elements[:3]}")

# Procura por divs com classe que possam ser cards
print("\n[*] Procurando estrutura de cards...")
divs_with_class = soup.find_all('div', class_=True, limit=50)
print(f"[✓] Total de DIVs com class: {len(divs_with_class)}")

# Mostra as classes mais comuns
from collections import Counter
classes_list = []
for div in divs_with_class:
    cls = ' '.join(div.get('class', []))
    classes_list.append(cls)

counter = Counter(classes_list)
print("\n[*] Classes mais frequentes:")
for cls, count in counter.most_common(10):
    print(f"    '{cls}': {count}x")

# Procura por elementos que possam conter preços
print("\n[*] Procurando spans/divs com preço...")
price_containers = soup.find_all(string=re.compile(r'R\$'))
print(f"[✓] Encontrados {len(price_containers)} elementos com 'R$'")

# Para cada elemento com preço, mostra seu contexto
print("\n[*] Contexto dos preços encontrados:")
for i, price_elem in enumerate(price_containers[:3]):
    parent = price_elem.parent
    print(f"\n  [{i}] Preço: {price_elem}")
    print(f"      Parent tag: {parent.name}")
    print(f"      Parent classes: {parent.get('class')}")
    
    # Procura pelo título (irmão ou ancestral)
    sibling = parent.find_previous_sibling()
    if sibling:
        print(f"      Sibling anterior: {sibling.name} - {sibling.get_text(strip=True)[:50]}")

# Procura por estrutura específica (como visto na screenshot)
print("\n[*] Procurando por cards no padrão visual...")
# Cards parecem estar em divs com imagens + nome + preço

# Busca por elementos que tenham imagens (img tags)
imgs = soup.find_all('img', limit=20)
print(f"[✓] Encontradas {len(soup.find_all('img'))} imagens no total")

for i, img in enumerate(imgs[:5]):
    parent = img.parent
    print(f"\n  Imagem {i}:")
    print(f"    Alt: {img.get('alt', 'N/A')[:50]}")
    print(f"    Parent: {parent.name}")
    
    # Procura por preço próximo à imagem
    price_near = parent.find(string=re.compile(r'R\$'))
    if price_near:
        print(f"    Preço próximo: {price_near}")

print("\n" + "="*60)
print("Analyze debug_page_complete.html in a browser!")
print("="*60)
