import requests
from bs4 import BeautifulSoup
import json
import re

urls = [
    "https://inkafarma.pe/producto/panadol-500mg-tableta/036723",
    "https://inkafarma.pe/producto/aspirina-100mg-tabletas/109005",
    "https://inkafarma.pe/producto/naproxeno-sodico-550mg-tableta-recubierta/085254",
    "https://inkafarma.pe/producto/omeprazol-20mg-capsulas/093127",
    "https://inkafarma.pe/producto/apronax-275mg-tabletas-recubiertas/025764",
    "https://inkafarma.pe/producto/panadol-forte-65mg-500mg-tableta/072410"
]

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-PE,es;q=0.9",
}

print("="*60)
print("PILOTO DE EXTRACCIÓN HTML REAL - INKAFARMA")
print("="*60)

results = []

for url in urls:
    print(f"\nConsultando: {url}")
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        print(f"Status HTTP: {resp.status_code}")
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # 1. Extracción de JSON-LD Schema.org
            json_ld_script = soup.find('script', type='application/ld+json')
            data = {}
            if json_ld_script and json_ld_script.string:
                try:
                    data = json.loads(json_ld_script.string)
                except Exception:
                    pass
            
            name = data.get('name')
            if not name:
                h1 = soup.find('h1')
                name = h1.text.strip() if h1 else 'Desconocido'
                
            brand = data.get('brand', {}).get('name') if isinstance(data.get('brand'), dict) else 'Desconocida'
            sku = data.get('sku', '')
            
            offers = data.get('offers', {})
            price_json = offers.get('price')
            currency = offers.get('priceCurrency', 'PEN')
            
            # 2. Extracción alternativa por selectores HTML si no viniera en JSON-LD
            unit_price_el = soup.find('span', class_=re.compile(r'fp-price-pdp__price--regular'))
            unit_price_text = unit_price_el.text.strip() if unit_price_el else None
            
            # Determinar precio final
            precio_final = None
            if price_json:
                precio_final = float(price_json)
            elif unit_price_text:
                m = re.search(r'[\d\.]+', unit_price_text.replace(',', '.'))
                if m:
                    precio_final = float(m.group(0))
                    
            item = {
                "nombre": name,
                "marca": brand,
                "sku": sku,
                "precio": precio_final,
                "moneda": currency,
                "precio_unitario_html": unit_price_text,
                "url": url,
                "farmacia": "Inkafarma",
                "valido": bool(name and precio_final and precio_final > 0)
            }
            results.append(item)
            print(f"-> Extraído: {name} | Marca: {brand} | Precio: {currency} {precio_final} | Unitario: {unit_price_text}")
        else:
            print(f"-> Error HTTP: {resp.status_code}")
    except Exception as e:
        print(f"-> Error de conexión: {e}")

print("\n" + "="*60)
print(f"Total productos extraídos con éxito: {sum(1 for r in results if r['valido'])} / {len(urls)}")
print("="*60)
