import cloudscraper
from bs4 import BeautifulSoup
import json

TARGET_URL = "https://mudomix.com/market/items"

print("[*] Acessando site...")
scraper = cloudscraper.create_scraper()
response = scraper.get(TARGET_URL, timeout=20)

print(f"[✓] Status: {response.status_code}")
print(f"[✓] Tamanho: {len(response.text)} bytes\n")

# Salva o HTML completo
with open("debug_full.html", "w", encoding="utf-8") as f:
    f.write(response.text)

print("[✓] HTML salvo em debug_full.html\n")

# Parseia e inspeciona
soup = BeautifulSoup(response.text, 'html.parser')

# Tenta encontrar estruturas comuns
print("=" * 60)
print("ESTRUTURAS ENCONTRADAS:")
print("=" * 60)

# Procura por divs com classes comuns de cards/items
divs = soup.find_all('div', limit=20)
print(f"\n1. Primeiras DIVs (até 20):")
for i, div in enumerate(divs[:5]):
    classes = div.get('class', [])
    print(f"   [{i}] classes: {classes}")

# Procura por elementos com preço
print("\n2. Elementos com 'price', 'preço', 'r$':")
elements_with_price = soup.find_all(string=lambda text: text and ('price' in text.lower() or 'preço' in text.lower() or 'r$' in text.lower()))
for i, elem in enumerate(elements_with_price[:5]):
    print(f"   [{i}] {elem[:100]}")

# Procura por tabelas
tables = soup.find_all('table')
print(f"\n3. Tabelas encontradas: {len(tables)}")
if tables:
    rows = tables[0].find_all('tr', limit=3)
    for i, row in enumerate(rows):
        cols = row.find_all('td')
        print(f"   Linha {i}: {len(cols)} colunas")
        for j, col in enumerate(cols[:2]):
            print(f"      Col {j}: {col.text[:50]}")

# Procura por qualquer elemento com atributo data-price ou similar
print("\n4. Elementos com atributos de preço:")
all_with_data = soup.find_all(True)
for elem in all_with_data[:50]:
    attrs = elem.attrs
    if any('price' in str(k).lower() or 'price' in str(v).lower() for k, v in attrs.items()):
        print(f"   {elem.name}: {attrs}")
        break

# Procura por scripts com dados
print("\n5. Scripts com JSON/dados:")
scripts = soup.find_all('script')
for i, script in enumerate(scripts[:3]):
    if script.string and ('price' in script.string.lower() or 'item' in script.string.lower()):
        print(f"   Script {i}: {script.string[:200]}...")

# Análise de classes CSS
print("\n6. Classes mais comuns:")
all_elements = soup.find_all(True)
classes_dict = {}
for elem in all_elements:
    if elem.get('class'):
        class_str = ' '.join(elem.get('class'))
        classes_dict[class_str] = classes_dict.get(class_str, 0) + 1

sorted_classes = sorted(classes_dict.items(), key=lambda x: x[1], reverse=True)
for class_name, count in sorted_classes[:10]:
    print(f"   '{class_name}': {count}x")

print("\n" + "=" * 60)
print("Inspecione o arquivo debug_full.html no navegador!")
print("=" * 60)
