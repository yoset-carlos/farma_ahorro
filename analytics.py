"""
FarmaAhorro - Módulo de Estadísticas con NumPy (Módulo 05)
Cálculo de indicadores estadísticos sobre precios reales homogéneos.
Aplica to_numpy() y reglas adaptativas de presentación según N.
REGLA D25: Prohibido calcular o mostrar ahorro potencial.
"""

import numpy as np
import pandas as pd
from database import get_connection

def obtener_precios_vigentes_df(categoria=None, principio_activo=None, farmacia_id=None, medicamento_id=None):
    """
    Recupera el último precio aprobado por medicamento y farmacia usando Pandas.
    """
    conn = get_connection()
    query = """
        SELECT 
            o.id as observacion_id,
            m.id as medicamento_id,
            m.nombre as medicamento_nombre,
            m.principio_activo,
            m.marca,
            m.concentracion,
            m.forma_farmaceutica,
            m.cantidad,
            m.categoria,
            f.id as farmacia_id,
            f.nombre as farmacia_nombre,
            f.cadena,
            f.departamento,
            f.provincia,
            f.distrito,
            o.precio,
            o.precio_unitario,
            o.disponibilidad,
            o.url_origen,
            o.fecha_observacion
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
    if categoria:
        query += " AND m.categoria = ?"
        params.append(categoria)
    if principio_activo:
        query += " AND m.principio_activo = ?"
        params.append(principio_activo)
    if farmacia_id:
        query += " AND f.id = ?"
        params.append(farmacia_id)
    if medicamento_id:
        query += " AND m.id = ?"
        params.append(medicamento_id)

    query += " ORDER BY m.nombre, o.precio ASC"

    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

def calcular_estadisticas_numpy(precios_array):
    """
    Calcula indicadores estadísticos vectoriales mediante NumPy.
    Aplica las reglas de presentación adaptativa según N (D32).
    """
    if isinstance(precios_array, (list, pd.Series)):
        precios = np.array(precios_array, dtype=float)
    else:
        precios = precios_array.astype(float)

    # Filtrar valores positivos y válidos
    precios = precios[~np.isnan(precios) & (precios > 0)]
    n = len(precios)

    if n == 0:
        return {
            "n": 0,
            "mensaje": "Sin observaciones disponibles para calcular estadísticas."
        }

    resultado = {
        "n": int(n),
        "precio_minimo": float(np.min(precios)),
        "precio_maximo": float(np.max(precios)),
        "moneda": "PEN"
    }

    if n == 1:
        resultado["mensaje"] = "Oferta única registrada. Sin suficientes precios para comparar."
        resultado["precio_unico"] = float(precios[0])
        return resultado

    # N >= 2: mínimo, máximo, promedio y diferencia
    p_min = resultado["precio_minimo"]
    p_max = resultado["precio_maximo"]
    resultado["promedio"] = float(np.mean(precios))
    resultado["diferencia"] = float(p_max - p_min)

    # N >= 3: mediana y dispersión (desviación estándar)
    if n >= 3:
        resultado["mediana"] = float(np.median(precios))
        resultado["desviacion_estandar"] = float(np.std(precios, ddof=1 if n > 1 else 0))

    # N >= 5: percentiles
    if n >= 5:
        resultado["percentil_25"] = float(np.percentile(precios, 25))
        resultado["percentil_75"] = float(np.percentile(precios, 75))
        resultado["rango_intercuartil"] = float(resultado["percentil_75"] - resultado["percentil_25"])

    return resultado

def resumen_general_catalogo():
    """Genera métricas consolidadas del catálogo para la página de estadísticas y dashboard."""
    df = obtener_precios_vigentes_df()
    if df.empty:
        return {"total_medicamentos": 0, "total_ofertas": 0, "estadisticas": {}}

    precios_np = df["precio"].to_numpy()
    stats = calcular_estadisticas_numpy(precios_np)

    # Agrupación por categoría
    por_categoria = {}
    for cat, group in df.groupby("categoria"):
        cat_precios = group["precio"].to_numpy()
        por_categoria[cat] = {
            "cantidad_ofertas": len(cat_precios),
            "promedio": float(np.mean(cat_precios)),
            "minimo": float(np.min(cat_precios)),
            "maximo": float(np.max(cat_precios))
        }

    # Agrupación por farmacia
    por_farmacia = {}
    for farm, group in df.groupby("cadena"):
        farm_precios = group["precio"].to_numpy()
        por_farmacia[farm] = {
            "cantidad_ofertas": len(farm_precios),
            "promedio": float(np.mean(farm_precios)),
            "minimo": float(np.min(farm_precios)),
            "maximo": float(np.max(farm_precios))
        }

    return {
        "total_medicamentos": int(df["medicamento_id"].nunique()),
        "total_ofertas": int(len(df)),
        "estadisticas_globales": stats,
        "por_categoria": por_categoria,
        "por_farmacia": por_farmacia
    }

if __name__ == "__main__":
    res = resumen_general_catalogo()
    print("Resumen estadístico:", res["estadisticas_globales"])
