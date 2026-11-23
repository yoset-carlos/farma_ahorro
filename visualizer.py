"""
FarmaAhorro - Módulo de Visualización con Matplotlib (Módulo 06)
Generación de gráficos dinámicos guardados en PNG (savefig) antes de renderizar.
Incluye 3 tipos distintos: Barras, Histograma y Líneas de evolución temporal.
Estilizado con paleta esmeralda, azul suave y blanco con title, xlabel, ylabel, legend y grid.
"""

import os
import matplotlib
matplotlib.use("Agg")  # Backend no interactivo para entornos web
import matplotlib.pyplot as plt
from matplotlib import font_manager

# Match the locally hosted interface font while retaining a safe plotting fallback.
_font_dir = os.path.join(os.path.dirname(__file__), "static", "fonts")
for _font_file in ("Manrope-Regular.ttf", "Manrope-SemiBold.ttf"):
    _font_path = os.path.join(_font_dir, _font_file)
    if os.path.exists(_font_path):
        font_manager.fontManager.addfont(_font_path)
plt.rcParams["font.family"] = "Manrope"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#dce7e2", "text.color": "#182f2b",
                     "xtick.color": "#526963", "ytick.color": "#526963",
                     "savefig.dpi": 160})
import numpy as np
import pandas as pd
from database import get_connection

CHARTS_DIR = os.path.join(os.path.dirname(__file__), "static", "charts")
os.makedirs(CHARTS_DIR, exist_ok=True)

# Configuración visual compartida
COLOR_INKA = "#0f766e"    # Esmeralda
COLOR_MIFA = "#497b99"    # Azul
COLOR_ACCENT = "#a77928"  # Ámbar
COLOR_BG = "#f7f9f6"      # Slate suave

def generar_grafico_barras_comparativo(medicamento_id=None, categoria=None, filename="grafico_barras.png"):
    """
    TIPO 1: Gráfico de Barras.
    Compara los precios vigentes entre farmacias (Inkafarma vs Mifarma) por producto.
    """
    conn = get_connection()
    query = """
        SELECT m.nombre as medicamento, f.cadena as farmacia, o.precio
        FROM observaciones o
        JOIN medicamentos m ON o.medicamento_id = m.id
        JOIN farmacias f ON o.farmacia_id = f.id
        WHERE o.estado = 'Aprobado'
          AND o.id = (
              SELECT o2.id FROM observaciones o2
              WHERE o2.medicamento_id = o.medicamento_id
                AND o2.farmacia_id = o.farmacia_id
                AND o2.estado = 'Aprobado'
              ORDER BY o2.fecha_observacion DESC, o2.id DESC
              LIMIT 1
          )
    """
    params = []
    if medicamento_id:
        query += " AND m.id = ?"
        params.append(medicamento_id)
    elif categoria:
        query += " AND m.categoria = ?"
        params.append(categoria)

    query += " ORDER BY m.nombre, f.cadena"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    output_path = os.path.join(CHARTS_DIR, filename)

    if df.empty:
        return _generar_grafico_vacio("Sin datos suficientes para el gráfico de barras", output_path)

    # Reestructurar para barras agrupadas
    pivoted = df.pivot_table(index="medicamento", columns="farmacia", values="precio", aggfunc="first")

    fig, ax = plt.subplots(figsize=(10, 5.5), facecolor="white")
    ax.set_facecolor(COLOR_BG)

    x = np.arange(len(pivoted.index))
    width = 0.35

    farmacias = list(pivoted.columns)
    colors = [COLOR_INKA if "Inka" in f else COLOR_MIFA for f in farmacias]

    for i, farm in enumerate(farmacias):
        offset = (i - (len(farmacias)-1)/2) * width
        valores = pivoted[farm].fillna(0).to_numpy()
        bars = ax.bar(x + offset, valores, width, label=farm, color=colors[i % len(colors)], edgecolor="white", alpha=0.9)
        # Etiquetas de valores sobre cada barra
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax.annotate(f"S/ {height:.2f}",
                            xy=(bar.get_x() + bar.get_width() / 2, height),
                            xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=8, fontweight=600)

    # Nombres de medicamentos limpios para el eje X
    nombres_cortos = [n[:22] + "..." if len(n) > 22 else n for n in pivoted.index]
    ax.set_title("Comparación de Precios Actuales por Farmacia (PEN)", fontsize=13, fontweight=600, pad=15, color="#182f2b")
    ax.set_xlabel("Medicamento / Presentación", fontsize=10, fontweight=600, color="#526963")
    ax.set_ylabel("Precio Regular (S/)", fontsize=10, fontweight=600, color="#526963")
    ax.set_xticks(x)
    ax.set_xticklabels(nombres_cortos, rotation=15, ha="right", fontsize=9)
    ax.legend(title="Farmacia", frameon=True, facecolor="white", edgecolor="#dce7e2")
    ax.grid(axis="y", linestyle="--", alpha=0.5, color="#dce7e2")
    ax.set_axisbelow(True)

    plt.tight_layout()
    # Cumplimiento estricto: savefig antes de cerrar
    plt.savefig(output_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return filename

def generar_histograma_precios(categoria=None, filename="grafico_histograma.png"):
    """
    TIPO 2: Histograma de Distribución.
    Visualiza la frecuencia y concentración de precios en la muestra analizada.
    """
    conn = get_connection()
    query = """
        SELECT o.precio
        FROM observaciones o
        JOIN medicamentos m ON o.medicamento_id = m.id
        WHERE o.estado = 'Aprobado'
          AND o.id = (
              SELECT o2.id FROM observaciones o2
              WHERE o2.medicamento_id = o.medicamento_id
                AND o2.farmacia_id = o.farmacia_id
                AND o2.estado = 'Aprobado'
              ORDER BY o2.fecha_observacion DESC, o2.id DESC
              LIMIT 1
          )
    """
    params = []
    if categoria:
        query += " AND m.categoria = ?"
        params.append(categoria)

    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    output_path = os.path.join(CHARTS_DIR, filename)

    if df.empty or len(df) < 2:
        return _generar_grafico_vacio("Se requieren al menos 2 precios para el histograma", output_path)

    precios = df["precio"].to_numpy()

    fig, ax = plt.subplots(figsize=(8.5, 5), facecolor="white")
    ax.set_facecolor(COLOR_BG)

    # Número de bins adaptativo
    num_bins = min(8, max(3, len(precios) // 2))
    n_counts, bins, patches = ax.hist(precios, bins=num_bins, color=COLOR_INKA, edgecolor="white", alpha=0.85, label="Ofertas")

    # Línea de media y mediana calculadas con NumPy
    media = float(np.mean(precios))
    mediana = float(np.median(precios))
    ax.axvline(media, color="#dc2626", linestyle="--", linewidth=2, label=f"Media: S/ {media:.2f}")
    ax.axvline(mediana, color="#2563eb", linestyle=":", linewidth=2, label=f"Mediana: S/ {mediana:.2f}")

    ax.set_title("Distribución de Frecuencia de Precios de Medicamentos", fontsize=13, fontweight=600, pad=15, color="#182f2b")
    ax.set_xlabel("Rango de Precios en Soles (PEN)", fontsize=10, fontweight=600, color="#526963")
    ax.set_ylabel("Cantidad de Ofertas", fontsize=10, fontweight=600, color="#526963")
    ax.legend(frameon=True, facecolor="white", edgecolor="#dce7e2")
    ax.grid(axis="y", linestyle="--", alpha=0.5, color="#dce7e2")
    ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(output_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return filename

def generar_grafico_evolucion_temporal(medicamento_id=None, filename="grafico_lineas.png"):
    """
    TIPO 3: Gráfico de Líneas / Evolución Temporal.
    Muestra la serie histórica de precios observados en distintas fechas por farmacia.
    """
    conn = get_connection()
    query = """
        SELECT 
            m.nombre as medicamento,
            f.cadena as farmacia,
            o.precio,
            o.fecha_observacion
        FROM observaciones o
        JOIN medicamentos m ON o.medicamento_id = m.id
        JOIN farmacias f ON o.farmacia_id = f.id
        WHERE o.estado = 'Aprobado'
    """
    params = []
    if medicamento_id:
        query += " AND m.id = ?"
        params.append(medicamento_id)

    query += " ORDER BY o.fecha_observacion ASC"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    output_path = os.path.join(CHARTS_DIR, filename)

    if df.empty:
        return _generar_grafico_vacio("Sin historial de precios para este medicamento", output_path)

    # Convertir fechas
    df["fecha_corta"] = pd.to_datetime(df["fecha_observacion"]).dt.strftime("%d/%m %H:%M")

    fig, ax = plt.subplots(figsize=(9, 5), facecolor="white")
    ax.set_facecolor(COLOR_BG)

    # Trazar una línea por cada farmacia
    farmacias = df["farmacia"].unique()
    colores_map = {"Inkafarma": COLOR_INKA, "Mifarma": COLOR_MIFA}

    puntos_totales = 0
    for farm in farmacias:
        sub = df[df["farmacia"] == farm].sort_values("fecha_observacion")
        if not sub.empty:
            puntos_totales += len(sub)
            color = colores_map.get(farm, COLOR_ACCENT)
            ax.plot(sub["fecha_corta"], sub["precio"], marker="o", linewidth=2.2, markersize=6, label=farm, color=color)
            for _, r in sub.iterrows():
                ax.annotate(f"S/ {r['precio']:.2f}",
                            xy=(r["fecha_corta"], r["precio"]),
                            xytext=(0, 6), textcoords="offset points",
                            ha="center", fontsize=8, fontweight=600)

    titulo_med = df["medicamento"].iloc[0] if medicamento_id else "Medicamentos Monitoreados"
    ax.set_title(f"Evolución Temporal de Precios: {titulo_med[:30]}", fontsize=12, fontweight=600, pad=15, color="#182f2b")
    ax.set_xlabel("Fecha y Hora de Observación", fontsize=10, fontweight=600, color="#526963")
    ax.set_ylabel("Precio Registrado (S/)", fontsize=10, fontweight=600, color="#526963")
    ax.legend(title="Cadena", frameon=True, facecolor="white", edgecolor="#dce7e2")
    ax.grid(True, linestyle="--", alpha=0.5, color="#dce7e2")
    ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(output_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return filename

def generar_todos_los_graficos(medicamento_id=None):
    """Genera el trío de gráficos obligatorios y retorna sus nombres de archivo."""
    b = generar_grafico_barras_comparativo(medicamento_id=medicamento_id)
    h = generar_histograma_precios()
    l = generar_grafico_evolucion_temporal(medicamento_id=medicamento_id)
    return {
        "barras": b,
        "histograma": h,
        "lineas": l
    }

def _generar_grafico_vacio(mensaje, output_path):
    fig, ax = plt.subplots(figsize=(7, 4), facecolor="white")
    ax.set_facecolor(COLOR_BG)
    ax.text(0.5, 0.5, mensaje, ha="center", va="center", fontsize=11, color="#64748b", fontweight=600)
    ax.set_xticks([])
    ax.set_yticks([])
    plt.tight_layout()
    plt.savefig(output_path, dpi=100)
    plt.close(fig)
    return os.path.basename(output_path)

if __name__ == "__main__":
    res = generar_todos_los_graficos()
    print("Gráficos generados con éxito:", res)
