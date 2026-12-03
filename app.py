"""
FarmaAhorro - Aplicación Web Principal (Flask + Jinja2)
Cumple con todas las especificaciones académicas:
1. Requests + BeautifulSoup (Extracción real sin Selenium ni APIs de terceros)
2. Pandas (Limpieza, normalización y exportación CSV)
3. NumPy (Cálculo vectorial de indicadores según umbrales de N)
4. Matplotlib (3 tipos distintos de gráficos guardados con savefig antes de renderizar)
5. Flask + Jinja2 (Rutas dinámicas, filtros interactivos, plantillas con condicionales y bucles)
"""

import os
import secrets
import io
import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
import pandas as pd
import numpy as np
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_connection, init_db, normalizar_texto
from scraper import (
    ejecutar_extraccion_completa,
    sembrar_datos_historicos_piloto,
    buscar_y_registrar_medicamentos,
    asegurar_imagenes_productos,
)
from analytics import obtener_precios_vigentes_df, calcular_estadisticas_numpy, resumen_general_catalogo
from visualizer import generar_todos_los_graficos, generar_grafico_evolucion_temporal


def _construir_filtro_busqueda(q, alias="m", extra_ids=None, por_tokens=False):
    """Construye filtro SQL insensible a tildes/mayúsculas, por frase o multi-término."""
    prefix = f"{alias}." if alias else ""
    campos = (
        f"NORMALIZE_TEXT({prefix}nombre)",
        f"NORMALIZE_TEXT({prefix}principio_activo)",
        f"NORMALIZE_TEXT({prefix}marca)",
        f"NORMALIZE_TEXT({prefix}concentracion)",
        f"NORMALIZE_TEXT({prefix}forma_farmaceutica)",
        f"NORMALIZE_TEXT({prefix}categoria)",
        f"NORMALIZE_TEXT({prefix}sku)",
    )
    q_norm = normalizar_texto(q)
    if not q_norm:
        return "", []

    params = []
    if por_tokens:
        tokens = [t for t in q_norm.split() if t]
        clausulas_token = []
        for token in tokens:
            patron = f"%{token}%"
            clausulas_token.append("(" + " OR ".join(f"{campo} LIKE ?" for campo in campos) + ")")
            params.extend([patron] * len(campos))
        condicion = "(" + " AND ".join(clausulas_token) + ")"
    else:
        patron = f"%{q_norm}%"
        condicion = "(" + " OR ".join(f"{campo} LIKE ?" for campo in campos) + ")"
        params.extend([patron] * len(campos))

    if extra_ids:
        placeholders = ", ".join("?" for _ in extra_ids)
        condicion = f"({condicion} OR {prefix}id IN ({placeholders}))"
        params.extend(extra_ids)

    return f" AND {condicion}", params

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

# Asegurar inicialización de base de datos y datos históricos
init_db()
sembrar_datos_historicos_piloto()
# Generar gráficos iniciales
try:
    generar_todos_los_graficos()
except Exception as e:
    print("Aviso al generar gráficos iniciales:", e)


# ==========================================
# RUTAS PÚBLICAS (Sin autenticación)
# ==========================================

@app.route("/")
def index():
    """Página de inicio con resumen general y categorías."""
    stats = resumen_general_catalogo()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM observaciones WHERE estado = 'Aprobado'")
    total_obs = cursor.fetchone()["cnt"]
    cursor.execute("SELECT COUNT(DISTINCT cadena) as cnt FROM farmacias")
    total_farm = cursor.fetchone()["cnt"]
    conn.close()

    return render_template(
        "index.html",
        stats=stats,
        total_observaciones=total_obs,
        total_farmacias=total_farm
    )


@app.route("/catalogo")
def catalogo():
    """Catálogo de medicamentos con filtros avanzados y vista dual tarjetas/tabla."""
    q = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "").strip()
    cadena = request.args.get("cadena", "").strip()
    orden = request.args.get("orden", "nombre_asc").strip()
    marca = request.args.get("marca", "").strip()
    forma = request.args.get("forma", "").strip()
    precio_minimo = request.args.get("precio_min", type=float)
    precio_maximo = request.args.get("precio_max", type=float)

    def _consultar_catalogo(extra_ids=None, por_tokens=False):
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT categoria FROM medicamentos ORDER BY categoria")
            cats = [r["categoria"] for r in cursor.fetchall()]
            marcs = [r[0] for r in cursor.execute("SELECT DISTINCT marca FROM medicamentos WHERE marca IS NOT NULL ORDER BY marca")]
            forms = [r[0] for r in cursor.execute("SELECT DISTINCT forma_farmaceutica FROM medicamentos WHERE forma_farmaceutica IS NOT NULL ORDER BY forma_farmaceutica")]

            query = """
                SELECT 
                    m.id,
                    m.sku,
                    m.slug,
                    m.nombre,
                    m.principio_activo,
                    m.marca,
                    m.concentracion,
                    m.forma_farmaceutica,
                    m.cantidad,
                    m.categoria,
                    m.es_generico,
                    MIN(o.precio) as precio_min,
                    MAX(o.precio) as precio_max,
                    COUNT(DISTINCT o.farmacia_id) as num_ofertas
                FROM medicamentos m
                LEFT JOIN observaciones o ON m.id = o.medicamento_id AND o.estado = 'Aprobado'
                  AND o.id = (
                      SELECT o2.id FROM observaciones o2
                      WHERE o2.medicamento_id = o.medicamento_id
                        AND o2.farmacia_id = o.farmacia_id
                        AND o2.estado = 'Aprobado'
                      ORDER BY o2.fecha_observacion DESC, o2.id DESC
                      LIMIT 1
                  )
                LEFT JOIN farmacias f ON o.farmacia_id = f.id
                WHERE 1=1
            """
            params = []

            if q:
                filtro_sql, filtro_params = _construir_filtro_busqueda(
                    q, alias="m", extra_ids=extra_ids, por_tokens=por_tokens
                )
                query += filtro_sql
                params.extend(filtro_params)

            if categoria:
                query += " AND m.categoria = ?"
                params.append(categoria)

            if cadena:
                query += " AND f.cadena = ?"
                params.append(cadena)

            if marca:
                query += " AND m.marca = ?"
                params.append(marca)
            if forma:
                query += " AND m.forma_farmaceutica = ?"
                params.append(forma)

            query += " GROUP BY m.id"
            price_conditions = []
            if precio_minimo is not None and np.isfinite(precio_minimo) and precio_minimo >= 0:
                price_conditions.append("MIN(o.precio) >= ?")
                params.append(precio_minimo)
            if precio_maximo is not None and np.isfinite(precio_maximo) and precio_maximo >= 0:
                price_conditions.append("MIN(o.precio) <= ?")
                params.append(precio_maximo)
            if price_conditions:
                query += " HAVING " + " AND ".join(price_conditions)

            if orden == "precio_asc":
                query += " ORDER BY precio_min ASC NULLS LAST, m.nombre ASC"
            elif orden == "precio_desc":
                query += " ORDER BY precio_max DESC NULLS LAST, m.nombre ASC"
            else:
                query += " ORDER BY m.nombre ASC"

            cursor.execute(query, params)
            meds = cursor.fetchall()
            return meds, cats, marcs, forms
        finally:
            conn.close()

    medicamentos, categorias, marcas, formas = _consultar_catalogo(por_tokens=False)
    if q and not medicamentos and len(normalizar_texto(q).split()) > 1:
        medicamentos, categorias, marcas, formas = _consultar_catalogo(por_tokens=True)

    # Si la búsqueda textual no tuvo coincidencias locales y no hay filtros restrictivos,
    # consultar las farmacias monitoreadas en vivo (Requests + BeautifulSoup, regla D37).
    sin_filtros_extra = (
        not any([categoria, cadena, marca, forma])
        and precio_minimo is None
        and precio_maximo is None
    )
    if q and len(q) >= 2 and not medicamentos and sin_filtros_extra and not app.config.get("TESTING"):
        nuevos_ids = buscar_y_registrar_medicamentos(q, limite=5)
        if nuevos_ids:
            medicamentos, categorias, marcas, formas = _consultar_catalogo(extra_ids=nuevos_ids, por_tokens=True)
            flash(
                f"Se consultaron las farmacias monitoreadas en vivo y se registraron {len(nuevos_ids)} resultado(s) para '{q}'.",
                "success",
            )

    if medicamentos and not app.config.get("TESTING"):
        asegurar_imagenes_productos(medicamentos, limite=5)

    return render_template(
        "catalogo.html",
        medicamentos=medicamentos,
        categorias=categorias,
        marcas=marcas,
        formas=formas,
        imagenes_productos={med['sku'] for med in medicamentos if med['sku'] and os.path.isfile(os.path.join(app.static_folder, 'images', 'productos', med['sku'] + '.webp'))}
    )


@app.route("/comparador")
def comparador():
    """
    Comparador de ofertas en dos modalidades:
    - 'mismo': coincidencia exacta de producto, marca y presentación.
    - 'comparable': coincidencia de principio activo, concentración y forma farmacéutica.
    Destaca empates en el mínimo (D27) y advierte sobre oferta única (D26).
    """
    q = request.args.get("q", "").strip()
    modo = request.args.get("modo", "mismo").strip()

    grupos_comparacion = []

    if q:
        def _buscar_base(ids_adicionales=None, por_tokens=False):
            fsql, fparams = _construir_filtro_busqueda(
                q, alias="m", extra_ids=ids_adicionales, por_tokens=por_tokens
            )
            conn = get_connection()
            try:
                cursor = conn.cursor()
                if modo == "comparable":
                    cursor.execute(f"""
                        SELECT DISTINCT m.principio_activo, m.concentracion, m.forma_farmaceutica, m.categoria
                        FROM medicamentos m
                        WHERE 1=1 {fsql}
                    """, fparams)
                else:
                    cursor.execute(f"""
                        SELECT m.id, m.nombre, m.principio_activo, m.marca, m.concentracion, m.forma_farmaceutica, m.cantidad, m.categoria
                        FROM medicamentos m
                        WHERE 1=1 {fsql}
                    """, fparams)
                return cursor.fetchall()
            finally:
                conn.close()

        coincidencias = _buscar_base(por_tokens=False)
        if not coincidencias and len(normalizar_texto(q).split()) > 1:
            coincidencias = _buscar_base(por_tokens=True)
        if not coincidencias and len(q) >= 2 and not app.config.get("TESTING"):
            extra_ids = buscar_y_registrar_medicamentos(q, limite=5)
            if extra_ids:
                coincidencias = _buscar_base(ids_adicionales=extra_ids, por_tokens=True)
                flash(
                    f"Se consultaron las farmacias monitoreadas en vivo y se registraron {len(extra_ids)} resultado(s) para '{q}'.",
                    "success",
                )

        if modo == "comparable":
            for c in coincidencias:
                df = obtener_precios_vigentes_df(principio_activo=c["principio_activo"])
                if df.empty:
                    continue
                # Filtrar misma concentración y forma farmacéutica
                df_sub = df[
                    (df["concentracion"] == c["concentracion"])
                    & (df["forma_farmaceutica"] == c["forma_farmaceutica"])
                ]
                if df_sub.empty:
                    continue

                precios = df_sub["precio"].to_numpy()
                p_min = float(np.min(precios))
                p_max = float(np.max(precios))
                p_mean = float(np.mean(precios))
                p_diff = float(p_max - p_min)

                ofertas = []
                for _, row in df_sub.iterrows():
                    ofertas.append({
                        "farmacia": row["cadena"],
                        "ubicacion": f"{row['departamento']} - {row['distrito']}",
                        "nombre_publicado": row["medicamento_nombre"],
                        "marca": row["marca"],
                        "cantidad": row["cantidad"],
                        "precio": row["precio"],
                        "fecha": row["fecha_observacion"],
                        "url_origen": row["url_origen"],
                        "es_minimo": (row["precio"] == p_min)
                    })

                ofertas.sort(key=lambda x: (x["precio"], x["farmacia"]))

                grupos_comparacion.append({
                    "titulo": f"{c['principio_activo']} ({c['concentracion']})",
                    "principio_activo": c["principio_activo"],
                    "concentracion": c["concentracion"],
                    "forma": c["forma_farmaceutica"],
                    "categoria": c["categoria"],
                    "medicamento_id": int(df_sub["medicamento_id"].iloc[0]),
                    "num_ofertas": len(ofertas),
                    "precio_min": p_min,
                    "precio_max": p_max,
                    "promedio": p_mean,
                    "diferencia": p_diff,
                    "ofertas": ofertas
                })
        else:
            for m in coincidencias:
                df = obtener_precios_vigentes_df(medicamento_id=m["id"])
                if df.empty and not app.config.get("TESTING"):
                    ejecutar_extraccion_completa(med_id_especifico=m["id"])
                    df = obtener_precios_vigentes_df(medicamento_id=m["id"])

                if df.empty:
                    grupos_comparacion.append({
                        "titulo": m["nombre"],
                        "principio_activo": m["principio_activo"],
                        "concentracion": m["concentracion"],
                        "forma": m["forma_farmaceutica"],
                        "categoria": m["categoria"],
                        "medicamento_id": m["id"],
                        "num_ofertas": 0,
                        "precio_min": None,
                        "precio_max": None,
                        "promedio": None,
                        "diferencia": None,
                        "ofertas": []
                    })
                    continue

                precios = df["precio"].to_numpy()
                p_min = float(np.min(precios))
                p_max = float(np.max(precios))
                p_mean = float(np.mean(precios))
                p_diff = float(p_max - p_min)

                ofertas = []
                for _, row in df.iterrows():
                    ofertas.append({
                        "farmacia": row["cadena"],
                        "ubicacion": f"{row['departamento']} - {row['distrito']}",
                        "nombre_publicado": row["medicamento_nombre"],
                        "marca": row["marca"],
                        "cantidad": row["cantidad"],
                        "precio": row["precio"],
                        "fecha": row["fecha_observacion"],
                        "url_origen": row["url_origen"],
                        "es_minimo": (row["precio"] == p_min)
                    })

                ofertas.sort(key=lambda x: (x["precio"], x["farmacia"]))

                grupos_comparacion.append({
                    "titulo": m["nombre"],
                    "principio_activo": m["principio_activo"],
                    "concentracion": m["concentracion"],
                    "forma": m["forma_farmaceutica"],
                    "categoria": m["categoria"],
                    "medicamento_id": m["id"],
                    "num_ofertas": len(ofertas),
                    "precio_min": p_min,
                    "precio_max": p_max,
                    "promedio": p_mean,
                    "diferencia": p_diff,
                    "ofertas": ofertas
                })

    return render_template(
        "comparador.html",
        q=q,
        modo=modo,
        grupos_comparacion=grupos_comparacion
    )


@app.route("/medicamento/<int:medicamento_id>")
def ficha(medicamento_id):
    """Ficha técnica detallada, ofertas vigentes, historial y gráfico Matplotlib PNG."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM medicamentos WHERE id = ?", (medicamento_id,))
        med = cursor.fetchone()
        if not med:
            flash("El medicamento solicitado no existe.", "error")
            return redirect(url_for("catalogo"))

        # Ofertas vigentes
        df_vigentes = obtener_precios_vigentes_df(medicamento_id=medicamento_id)
        if df_vigentes.empty and not app.config.get("TESTING"):
            ejecutar_extraccion_completa(med_id_especifico=medicamento_id)
            df_vigentes = obtener_precios_vigentes_df(medicamento_id=medicamento_id)

        ofertas_vigentes = df_vigentes.to_dict(orient="records") if not df_vigentes.empty else []

        # Estadísticas NumPy para este producto
        precios_np = df_vigentes["precio"].to_numpy() if not df_vigentes.empty else np.array([])
        stats = calcular_estadisticas_numpy(precios_np)

        # Historial de observaciones
        cursor.execute("""
            SELECT o.*, f.nombre as farmacia_nombre, f.cadena
            FROM observaciones o
            JOIN farmacias f ON o.farmacia_id = f.id
            WHERE o.medicamento_id = ?
            ORDER BY o.fecha_observacion DESC, o.id DESC
        """, (medicamento_id,))
        historial = cursor.fetchall()
    finally:
        conn.close()

    # Generar gráfico de líneas específico para este medicamento
    chart_lineas = generar_grafico_evolucion_temporal(medicamento_id=medicamento_id, filename=f"lineas_med_{medicamento_id}.png")

    if not app.config.get("TESTING"):
        asegurar_imagenes_productos([med], limite=1)
    tiene_imagen = bool(
        med["sku"]
        and os.path.isfile(os.path.join(app.static_folder, "images", "productos", med["sku"] + ".webp"))
    )

    return render_template(
        "ficha.html",
        med=med,
        ofertas_vigentes=ofertas_vigentes,
        stats=stats,
        historial=historial,
        chart_lineas=chart_lineas,
        tiene_imagen=tiene_imagen
    )


@app.route("/estadisticas")
def estadisticas():
    """Panel estadístico global y por categoría con los 3 gráficos Matplotlib."""
    categoria = request.args.get("categoria", "").strip()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT categoria FROM medicamentos ORDER BY categoria")
    categorias = [r["categoria"] for r in cursor.fetchall()]
    conn.close()

    df = obtener_precios_vigentes_df(categoria=categoria if categoria else None)
    precios_np = df["precio"].to_numpy() if not df.empty else np.array([])
    stats = calcular_estadisticas_numpy(precios_np)

    # Regenerar gráficos según el filtro
    charts = generar_todos_los_graficos()

    return render_template(
        "estadisticas.html",
        categorias=categorias,
        cat_seleccionada=categoria,
        stats=stats,
        charts=charts
    )


@app.route("/fuentes")
def fuentes():
    """Transparencia metodológica y estado de fuentes monitoreadas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM fuentes ORDER BY id")
    fuentes_lista = cursor.fetchall()
    conn.close()
    return render_template("fuentes.html", fuentes=fuentes_lista)


# ==========================================
# RUTAS DE EXPORTACIÓN (Pandas)
# ==========================================

@app.route("/exportar/csv")
def exportar_csv():
    """Exporta el dataset de precios vigentes limpios a un archivo CSV (Pandas)."""
    df = obtener_precios_vigentes_df()
    if df.empty:
        flash("No hay observaciones disponibles para exportar.", "error")
        return redirect(url_for("catalogo"))

    # Columnas claras para exportación
    cols_export = [
        "medicamento_nombre", "principio_activo", "marca", "concentracion",
        "forma_farmaceutica", "cantidad", "categoria", "farmacia_nombre",
        "cadena", "departamento", "precio", "disponibilidad", "fecha_observacion", "url_origen"
    ]
    df_export = df[[c for c in cols_export if c in df.columns]]

    output = io.StringIO()
    df_export.to_csv(output, index=False, encoding="utf-8-sig")
    output.seek(0)

    filename = f"farmaahorro_precios_{datetime.date.today().strftime('%Y%m%d')}.csv"
    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=filename
    )


# ==========================================
# RUTAS DE ADMINISTRACIÓN (Seguridad y Control)
# ==========================================

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Inicio de sesión administrativo con hash de contraseña."""
    if session.get("admin_logged"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        password = request.form.get("password", "")

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM administrador WHERE usuario = ?", (usuario,))
        admin = cursor.fetchone()
        conn.close()

        if admin and check_password_hash(admin["password_hash"], password):
            session["admin_logged"] = True
            session["admin_user"] = admin["usuario"]
            session["admin_id"] = admin["id"]
            flash(f"Bienvenido de nuevo, {admin['nombre_completo'] or usuario}.", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Credenciales incorrectas. Verifique usuario y contraseña.", "error")

    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    """Cierre de sesión de administrador."""
    session.clear()
    flash("Has cerrado sesión exitosamente.", "info")
    return redirect(url_for("index"))


@app.route("/admin/dashboard")
def admin_dashboard():
    """Panel de control de administración, fuentes, historial y ejecuciones."""
    if not session.get("admin_logged"):
        flash("Acceso restringido. Por favor inicia sesión.", "error")
        return redirect(url_for("admin_login"))

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as cnt FROM observaciones")
    total_obs = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM fuentes WHERE habilitada = 1")
    fuentes_activas = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM ejecuciones")
    total_ejec = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM observaciones WHERE estado = 'Pendiente de revisión'")
    total_anomalias = cursor.fetchone()["cnt"]

    cursor.execute("SELECT * FROM fuentes ORDER BY id")
    fuentes = cursor.fetchall()

    cursor.execute("SELECT * FROM ejecuciones ORDER BY id DESC LIMIT 10")
    ejecuciones = cursor.fetchall()

    cursor.execute("""
        SELECT e.*, f.nombre as fuente_nombre 
        FROM errores e 
        LEFT JOIN fuentes f ON e.fuente_id = f.id 
        ORDER BY e.fecha DESC LIMIT 10
    """)
    errores = cursor.fetchall()
    conn.close()

    return render_template(
        "admin/dashboard.html",
        total_obs=total_obs,
        fuentes_activas=fuentes_activas,
        total_ejecuciones=total_ejec,
        total_anomalias=total_anomalias,
        fuentes=fuentes,
        ejecuciones=ejecuciones,
        errores=errores
    )


@app.route("/admin/actualizar", methods=["POST"])
def admin_actualizar_precios():
    """Disparador manual de scraping con Requests + BeautifulSoup."""
    if not session.get("admin_logged"):
        flash("Acceso denegado.", "error")
        return redirect(url_for("admin_login"))

    resultado = ejecutar_extraccion_completa()
    # Regenerar gráficos tras la actualización
    try:
        generar_todos_los_graficos()
    except Exception as e:
        print("Error actualizando gráficos:", e)

    flash(f"Actualización finalizada ({resultado['estado']}): {resultado['resumen']}", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/anomalias")
def admin_anomalias():
    """Auditoría de observaciones marcadas como atípicas o sospechosas (D31)."""
    if not session.get("admin_logged"):
        flash("Acceso denegado.", "error")
        return redirect(url_for("admin_login"))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT o.*, m.nombre as medicamento_nombre, m.categoria, f.nombre as farmacia_nombre
        FROM observaciones o
        JOIN medicamentos m ON o.medicamento_id = m.id
        JOIN farmacias f ON o.farmacia_id = f.id
        WHERE o.estado = 'Pendiente de revisión'
        ORDER BY o.fecha_observacion DESC
    """)
    anomalias = cursor.fetchall()
    conn.close()

    return render_template("admin/anomalias.html", anomalias=anomalias)


@app.route("/admin/anomalias/<int:obs_id>/resolver", methods=["POST"])
def admin_resolver_anomalia(obs_id):
    """Aprueba o rechaza una observación sospechosa sin modificar el precio crudo."""
    if not session.get("admin_logged"):
        return redirect(url_for("admin_login"))

    decision = request.form.get("decision", "Aprobado")
    motivo = request.form.get("motivo", "").strip()
    revisor = session.get("admin_user", "admin")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE observaciones 
        SET estado = ?, motivo_estado = ?
        WHERE id = ?
    """, (decision, f"Revisado por {revisor}: {motivo}", obs_id))

    cursor.execute("""
        INSERT INTO revisiones (observacion_id, decision, motivo, revisor)
        VALUES (?, ?, ?, ?)
    """, (obs_id, decision, motivo, revisor))

    conn.commit()
    conn.close()

    # Regenerar gráficos para reflejar cambios
    try:
        generar_todos_los_graficos()
    except Exception:
        pass

    flash(f"Observación #{obs_id} resuelta como '{decision}'.", "success")
    return redirect(url_for("admin_anomalias"))


@app.route("/admin/fuentes/<int:fuente_id>/toggle", methods=["POST"])
def admin_toggle_fuente(fuente_id):
    """Habilita o deshabilita una fuente para el ciclo de extracción."""
    if not session.get("admin_logged"):
        return redirect(url_for("admin_login"))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE fuentes SET habilitada = CASE WHEN habilitada = 1 THEN 0 ELSE 1 END WHERE id = ?", (fuente_id,))
    conn.commit()
    conn.close()

    flash("Estado de la fuente actualizado.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/cambiar-password", methods=["POST"])
def admin_cambiar_password():
    """Actualización de la contraseña del administrador con hash robusto (D35)."""
    if not session.get("admin_logged"):
        return redirect(url_for("admin_login"))

    nueva_pwd = request.form.get("nueva_password", "").strip()
    if len(nueva_pwd) < 6:
        flash("La contraseña debe tener al menos 6 caracteres.", "error")
        return redirect(url_for("admin_dashboard"))

    pwd_hash = generate_password_hash(nueva_pwd)
    admin_id = session.get("admin_id")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE administrador SET password_hash = ? WHERE id = ?", (pwd_hash, admin_id))
    conn.commit()
    conn.close()

    flash("Contraseña actualizada exitosamente.", "success")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
