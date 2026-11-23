"""
FarmaAhorro - Script Piloto de Extracción Real (Módulo 01 & Módulo 02)
Valida la extracción directa con Requests + BeautifulSoup4 sin JavaScript,
extrayendo datos reales de medicamentos peruanos con trazabilidad completa.
"""

import requests
from bs4 import BeautifulSoup
import json
import re
import datetime
import pandas as pd
import numpy as np

# Lista de medicamentos a probar en ambas farmacias
MEDICAMENTOS_PRUEBA = [
    {
        "slug": "panadol-forte-65mg-500mg-tableta/072410",
        "categoria": "Analgésicos y Antigripales",
        "principio_activo": "Paracetamol + Cafeína",
        "concentracion": "500mg + 65mg",
        "forma": "Tableta",
        "cantidad": "Caja x 100 tabletas"
    },
    {
        "slug": "aspirina-100mg-tabletas/109005",
        "categoria": "Cardiovascular / Analgésicos",
        "principio_activo": "Ácido Acetilsalicílico",
        "concentracion": "100mg",
        "forma": "Tableta",
        "cantidad": "Caja x 100 tabletas"
    },
    {
        "slug": "apronax-275mg-tabletas-recubiertas/025764",
        "categoria": "Antiinflamatorios",
        "principio_activo": "Naproxeno Sódico",
        "concentracion": "275mg",
        "forma": "Tableta Recubierta",
        "cantidad": "Caja x 20 tabletas"
    },
    {
        "slug": "naproxeno-sodico-550mg-tableta-recubierta/085254",
        "categoria": "Antiinflamatorios",
        "principio_activo": "Naproxeno Sódico",
        "concentracion": "550mg",
        "forma": "Tableta Recubierta",
        "cantidad": "Caja x 100 tabletas"
    },
    {
        "slug": "panadol-500mg-tableta/036723",
        "categoria": "Analgésicos y Antipiréticos",
        "principio_activo": "Paracetamol",
        "concentracion": "500mg",
        "forma": "Tableta",
        "cantidad": "Caja x 100 tabletas"
    }
]

FUENTES = [
    {
        "farmacia": "Inkafarma",
        "base_url": "https://inkafarma.pe/producto/",
    },
    {
        "farmacia": "Mifarma",
        "base_url": "https://www.mifarma.com.pe/producto/",
    }
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-PE,es;q=0.9",
}

def extraer_ficha(url, farmacia_nombre):
    """Extrae datos de producto vía requests + BeautifulSoup desde HTML estático."""
    inicio = datetime.datetime.now(datetime.timezone.utc)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        duracion_ms = int((datetime.datetime.now(datetime.timezone.utc) - inicio).total_seconds() * 1000)
        
        if resp.status_code != 200:
            return None, f"HTTP Error {resp.status_code}", duracion_ms
            
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        # 1. Extracción de JSON-LD Schema.org embebido en HTML
        data = {}
        json_ld_script = soup.find('script', type='application/ld+json')
        if json_ld_script and json_ld_script.string:
            try:
                data = json.loads(json_ld_script.string)
            except Exception as je:
                pass
                
        name = data.get('name')
        if not name:
            h1 = soup.find('h1')
            name = h1.text.strip() if h1 else None
            
        brand = data.get('brand', {}).get('name') if isinstance(data.get('brand'), dict) else None
        sku = data.get('sku', '')
        
        offers = data.get('offers', {})
        price_val = offers.get('price')
        currency = offers.get('priceCurrency', 'PEN')
        availability = offers.get('availability', '')
        
        # 2. Extracción de respaldo en caso de fallo de JSON-LD
        unit_price_el = soup.find('span', class_=re.compile(r'fp-price-pdp__price--regular'))
        unit_price_text = unit_price_el.text.strip() if unit_price_el else None
        
        precio_final = None
        if price_val:
            try:
                precio_final = float(price_val)
            except ValueError:
                pass
        elif unit_price_text:
            m = re.search(r'[\d\.]+', unit_price_text.replace(',', '.'))
            if m:
                precio_final = float(m.group(0))
                
        if not name or precio_final is None or precio_final <= 0:
            return None, "Datos incompletos o precio ausente", duracion_ms
            
        return {
            "nombre_publicado": name,
            "marca": brand or "No especificada",
            "sku": sku,
            "precio": precio_final,
            "moneda": currency,
            "precio_unitario_html": unit_price_text,
            "disponibilidad": "En stock" if "InStock" in availability else "Disponible",
            "farmacia": farmacia_nombre,
            "url_origen": url,
            "fecha_observacion": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "latencia_ms": duracion_ms,
            "estado": "Válido"
        }, None, duracion_ms
        
    except requests.exceptions.Timeout:
        return None, "Timeout en conexión", 12000
    except requests.exceptions.RequestException as e:
        return None, f"Fallo de red: {type(e).__name__}", 0

def ejecutar_piloto():
    print("=" * 70)
    print("FARMAAHORRO - EJECUCIÓN DEL PILOTO TÉCNICO DE EXTRACCIÓN REAL")
    print("Cumplimiento Módulo 01 & Módulo 02 (Requests + BS4 + Pandas + NumPy)")
    print("=" * 70)
    
    registros_validos = []
    errores_extraccion = []
    
    for med in MEDICAMENTOS_PRUEBA:
        for fuente in FUENTES:
            url = fuente["base_url"] + med["slug"]
            print(f"-> Extrayendo [{fuente['farmacia']}] {med['slug']} ... ", end="")
            
            res, err, lat = extraer_ficha(url, fuente["farmacia"])
            if res:
                # Enriquecer con metadatos clínicos/farmacéuticos
                res["principio_activo"] = med["principio_activo"]
                res["concentracion"] = med["concentracion"]
                res["forma_farmaceutica"] = med["forma"]
                res["presentacion"] = med["cantidad"]
                res["categoria"] = med["categoria"]
                registros_validos.append(res)
                print(f"OK ({res['moneda']} {res['precio']:.2f}) [{lat}ms]")
            else:
                errores_extraccion.append({
                    "url": url,
                    "farmacia": fuente["farmacia"],
                    "error": err,
                    "latencia_ms": lat,
                    "fecha": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                })
                print(f"ERROR: {err}")
                
    # Procesamiento con Pandas (Módulo 02)
    df = pd.DataFrame(registros_validos)
    df_errores = pd.DataFrame(errores_extraccion)
    
    print("\n" + "=" * 70)
    print("RESULTADOS DE CALIDAD DE DATOS (PANDAS)")
    print("=" * 70)
    print(f"Total observaciones válidas extraídas: {len(df)}")
    print(f"Total fallos / errores: {len(df_errores)}")
    
    # Limpieza y validaciones Pandas
    df["nombre_publicado"] = df["nombre_publicado"].str.strip()
    df["precio"] = pd.to_numeric(df["precio"], errors="coerce")
    df = df.dropna(subset=["precio", "nombre_publicado"])
    df = df[df["precio"] > 0]
    
    # Exportar CSV de evidencia exigido por el hito
    csv_path = "piloto_evidencia_extraccion.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"\n[+] Archivo CSV de evidencia guardado exitosamente: {csv_path}")
    
    # Análisis comparativo con NumPy (Módulo 05)
    print("\n" + "=" * 70)
    print("COMPARACIÓN REAL ENTRE FARMACIAS Y ESTADÍSTICAS NUMPY")
    print("=" * 70)
    
    for pa in df["principio_activo"].unique():
        sub_df = df[df["principio_activo"] == pa]
        precios = sub_df["precio"].to_numpy()
        n = len(precios)
        print(f"\nMedicamento / Principio Activo: {pa}")
        for _, row in sub_df.iterrows():
            print(f"  • {row['farmacia']:<12}: S/ {row['precio']:>6.2f} ({row['nombre_publicado']})")
            
        if n >= 2:
            p_min = np.min(precios)
            p_max = np.max(precios)
            p_mean = np.mean(precios)
            p_med = np.median(precios)
            p_diff = p_max - p_min
            farmacia_min = sub_df[sub_df["precio"] == p_min]["farmacia"].tolist()
            print(f"  --> N={n} | Mín: S/ {p_min:.2f} (compartido por: {', '.join(farmacia_min)}) | Máx: S/ {p_max:.2f} | Dif: S/ {p_diff:.2f} | Promedio: S/ {p_mean:.2f}")
        else:
            print(f"  --> N={n} | Oferta única: S/ {precios[0]:.2f} (Sin suficientes precios para comparar)")
            
    return df

if __name__ == "__main__":
    ejecutar_piloto()
