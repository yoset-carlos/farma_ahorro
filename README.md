# 💊 FarmaAhorro — Comparador y Análisis Estadístico de Precios de Medicamentos en Perú

> **Proyecto Final Grupal — Lenguaje de Programación Concurrente (DSI IV)**  
> **Estado:** 100% Funcional y Verificado con Datos Reales de Farmacias Peruanas.

---

## 🎯 Propósito del Proyecto
**FarmaAhorro** es una plataforma web académica orientada a la consulta, comparación objetiva y análisis estadístico de precios públicos de medicamentos en el mercado farmacéutico peruano.  
* **Regla de Transparencia (D25):** En cumplimiento de las directrices aprobadas, **NO** calcula ni exhibe cifras de "ahorro potencial". Su enfoque es la rigurosidad estadística, la veracidad y la comparabilidad clínica verificable.
* **Datos Reales (D37):** Todos los precios proceden de páginas públicas de farmacias peruanas (**Inkafarma** y **Mifarma**) extraídos mediante **Requests + BeautifulSoup4**. Cero datos simulados o inventados.

---

## 🔬 Las 5 Etapas Obligatorias de la Rúbrica Académica

| # | Etapa / Requisito | Tecnología | Implementación en FarmaAhorro |
|---|---|---|---|
| **1** | **Web Scraping Real** | `requests` + `beautifulsoup4` | Extracción directa del HTML estático (JSON-LD Schema.org y selectores CSS) sin navegadores simulados (Selenium/Playwright) ni APIs externas. Control de timeouts y status HTTP. |
| **2** | **Limpieza y Calidad** | `pandas` | Normalización de cadenas (`strip`, `lower`), conversión numérica de precios PEN, descarte de nulos (`dropna`), deduplicación y separación de anomalías estadísticas. |
| **3** | **Cálculo Estadístico** | `numpy` | Operaciones vectorizadas con `to_numpy()`. Indicadores adaptativos según $N$: Mínimo, Máximo, Promedio, Mediana ($N \ge 3$), Desviación Estándar ($N \ge 3$) y Percentiles ($N \ge 5$). |
| **4** | **Visualización de Datos** | `matplotlib` | Generación de **3 tipos distintos de gráficos** guardados con `plt.savefig()` antes de mostrar: <br>1. **Barras:** Comparativo de precios por farmacia.<br>2. **Histograma:** Distribución de frecuencia de la muestra.<br>3. **Líneas:** Evolución temporal de precios observados. |
| **5** | **Aplicación Web** | `flask` + `jinja2` | Rutas dinámicas, filtrado en tiempo real, alternancia de vistas (Tarjetas vs Tabla), diseño responsive con paleta verde esmeralda y azul suave, y panel administrativo protegido con contraseñas seguras. |

---

## 📁 Estructura del Código Fuente
```text
farma_ahorro/
│
├── app.py                      # Servidor Flask principal y definición de rutas públicas/admin
├── database.py                 # Persistencia relacional SQLite, migraciones y esquemas
├── scraper.py                  # Extractor HTTP con Requests + BeautifulSoup y trazabilidad
├── analytics.py                # Servicio de análisis estadístico vectorial con NumPy
├── visualizer.py               # Generador de gráficos dinámicos con Matplotlib (savefig PNG)
├── piloto_extraccion.py        # Script certificador del piloto de scraping real
├── piloto_evidencia_extraccion.csv # Archivo de evidencia de scraping generado con Pandas
├── requirements.txt            # Dependencias del proyecto
├── farma_ahorro.db             # Base de datos SQLite local
│
├── static/
│   ├── css/style.css           # Estilos modernos, diseño responsive, paleta esmeralda
│   ├── js/main.js              # Alternador de vista Tarjetas/Tabla y filtros interactivos
│   └── charts/                 # Gráficos PNG generados por Matplotlib
│       ├── grafico_barras.png
│       ├── grafico_histograma.png
│       └── grafico_lineas.png
│
└── templates/
    ├── base.html               # Plantilla base compartida con navbar y avisos
    ├── index.html              # Portada con buscador rápido y categorías
    ├── catalogo.html           # Catálogo con filtros y vista dual tarjetas/tabla
    ├── comparador.html         # Comparador de ofertas (Mismo producto vs Comparables)
    ├── ficha.html              # Ficha técnica, atributos, historial y gráfico individual
    ├── estadisticas.html       # Panel estadístico NumPy con los 3 gráficos Matplotlib
    ├── fuentes.html            # Metodología y trazabilidad de fuentes
    └── admin/
        ├── login.html          # Inicio de sesión protegido para administrador
        ├── dashboard.html      # Panel de control, ejecuciones y botón de extracción
        └── anomalias.html      # Auditoría y resolución de precios atípicos
```

---

## 🚀 Guía de Instalación y Ejecución

### 1. Activar el Entorno Virtual
Clona el repositorio, entra en su carpeta y prepara el entorno:
```powershell
git clone https://github.com/yoset-carlos/farma_ahorro.git
cd farma_ahorro
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Ejecutar la Aplicación Web
Antes del primer inicio, configura `ADMIN_PASSWORD` en tu entorno con una contraseña propia. Configura también `SECRET_KEY` con un valor aleatorio privado para mantener las sesiones entre reinicios. Estas variables no se guardan en el repositorio. Si `SECRET_KEY` no está definida, se genera una clave temporal al arrancar.

La base SQLite se crea al iniciar la aplicación y queda excluida de Git.

```powershell
.\.venv\Scripts\python app.py
```
Abre tu navegador en: **`http://127.0.0.1:5000`**

### 3. Credenciales de Administrador
* **URL:** `http://127.0.0.1:5000/admin/login`
* **Usuario:** `admin`
* **Contraseña:** el valor de `ADMIN_PASSWORD` usado al crear la base de datos.

---

## 🎓 Guion para la Exposición y Defensa Técnica (45 minutos)
1. **Presentación del Problema y Alcance (5 min):** Explicar la necesidad de transparencia de precios de medicamentos en Perú sin fomentar la automedicación ni caer en ofertas engañosas.
2. **Demostración de Scraping en Vivo (`scraper.py`) (10 min):** Mostrar cómo `requests` y `beautifulsoup4` obtienen el HTML oficial de Inkafarma y Mifarma, extrayendo precio regular y unitario sin requerir JavaScript.
3. **Limpieza con Pandas y Métricas con NumPy (5 min):** Mostrar el uso de DataFrames, deduplicación y el cálculo vectorial mediante `to_numpy()` en `analytics.py`.
4. **Visualizaciones Matplotlib (5 min):** Mostrar los tres gráficos guardados en `static/charts/` cumpliendo con título, leyenda, ejes y cuadrícula.
5. **Navegación del Sistema (10 min):**
   * Buscador y catálogo con alternador de tarjetas/tabla.
   * Comparador en modo idéntico vs comparable (resaltando empates por igual según D27).
   * Ficha técnica con enlace a la fuente oficial.
   * Panel de administración con botón *"Actualizar Precios"* y visor de anomalías.
6. **Preguntas y Modificación de Código en Vivo (10 min):** Preparado para ajustar filtros, agregar un medicamento nuevo o recalcular métricas en vivo.


## Interfaz renovada

Todas las pantallas públicas y administrativas comparten una identidad verde, Manrope local, iconos SVG y componentes responsive. La portada se inspira en la composición de Pharmez y mantiene el carácter informativo del proyecto. Los estilos de los componentes están en `static/css/style.css`; las utilidades compartidas, en `static/css/utilities.css`.

El menú móvil funciona con teclado y Escape. Las tablas extensas se desplazan dentro de su propia región. Los indicadores sin muestra suficiente muestran un guion en lugar de un precio ficticio de cero. La fuente, la fotografía y sus licencias se documentan en `static/images/ASSETS.md` y `static/fonts/OFL.txt`.

### Verificación

```powershell
.\.venv\Scripts\python -m unittest test_app -v
```

La suite copia SQLite y genera los gráficos en un directorio temporal antes de importar la aplicación. Las pruebas de contraseña, fuentes y anomalías usan esa copia; la extracción de red se sustituye por una respuesta controlada durante las pruebas. No se alteran los datos de trabajo.

Las capturas de escritorio y móvil y el informe de la revisión visual se encuentran en `artifacts/ui/`.
