"""
FarmaAhorro - Módulo de Base de Datos SQLite (Módulo 07 & Módulo 08)
Maneja persistencia relacional, trazabilidad de ejecuciones,
observaciones históricas, control de anomalías y administración.
"""

import sqlite3
import os
import datetime
import unicodedata
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), "farma_ahorro.db")


def normalizar_texto(texto):
    """Normaliza texto eliminando tildes/diacríticos y convirtiendo a minúsculas."""
    if texto is None:
        return ""
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return sin_tildes.lower().strip()


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.create_function("NORMALIZE_TEXT", 1, normalizar_texto)
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Tabla de Fuentes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fuentes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        url_base TEXT NOT NULL,
        tipo TEXT DEFAULT 'farmacia_cadena',
        habilitada INTEGER DEFAULT 1,
        ultimo_estado TEXT DEFAULT 'No verificada',
        ultima_extraccion DATETIME
    );
    """)

    # 2. Tabla de Farmacias (Establecimientos / Cadenas)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS farmacias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        cadena TEXT NOT NULL,
        departamento TEXT DEFAULT 'Lima',
        provincia TEXT DEFAULT 'Lima',
        distrito TEXT DEFAULT 'Miraflores',
        cobertura TEXT DEFAULT 'Nacional',
        UNIQUE(nombre, cadena, departamento, provincia, distrito)
    );
    """)

    # 3. Tabla de Medicamentos (Catálogo base)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS medicamentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT UNIQUE,
        slug TEXT UNIQUE,
        nombre TEXT NOT NULL,
        principio_activo TEXT NOT NULL,
        marca TEXT NOT NULL,
        concentracion TEXT NOT NULL,
        forma_farmaceutica TEXT NOT NULL,
        via_administracion TEXT DEFAULT 'Oral',
        cantidad TEXT NOT NULL,
        categoria TEXT NOT NULL,
        es_generico INTEGER DEFAULT 0,
        fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 4. Tabla de Ejecuciones de Extracción (Trazabilidad)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ejecuciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        inicio DATETIME NOT NULL,
        fin DATETIME,
        estado TEXT NOT NULL, -- 'En progreso', 'Completado', 'Parcial', 'Fallido'
        total_extraidos INTEGER DEFAULT 0,
        total_validos INTEGER DEFAULT 0,
        total_rechazados INTEGER DEFAULT 0,
        total_sospechosos INTEGER DEFAULT 0,
        observaciones_detalle TEXT
    );
    """)

    # 5. Tabla de Observaciones Históricas de Precios (Precios observados)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS observaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ejecucion_id INTEGER,
        fuente_id INTEGER NOT NULL,
        farmacia_id INTEGER NOT NULL,
        medicamento_id INTEGER NOT NULL,
        precio REAL NOT NULL,
        moneda TEXT DEFAULT 'PEN',
        precio_unitario REAL,
        disponibilidad TEXT DEFAULT 'En stock',
        url_origen TEXT NOT NULL,
        fecha_observacion DATETIME NOT NULL,
        estado TEXT DEFAULT 'Aprobado', -- 'Aprobado', 'Pendiente de revisión', 'Rechazado'
        motivo_estado TEXT,
        FOREIGN KEY (ejecucion_id) REFERENCES ejecuciones(id) ON DELETE SET NULL,
        FOREIGN KEY (fuente_id) REFERENCES fuentes(id),
        FOREIGN KEY (farmacia_id) REFERENCES farmacias(id),
        FOREIGN KEY (medicamento_id) REFERENCES medicamentos(id)
    );
    """)

    # 6. Tabla de Errores de Extracción
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS errores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ejecucion_id INTEGER,
        fuente_id INTEGER,
        url TEXT,
        tipo_error TEXT NOT NULL,
        detalle TEXT,
        fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (ejecucion_id) REFERENCES ejecuciones(id) ON DELETE CASCADE,
        FOREIGN KEY (fuente_id) REFERENCES fuentes(id) ON DELETE CASCADE
    );
    """)

    # 7. Tabla de Revisiones de Anomalías (Decisión administrativa)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS revisiones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        observacion_id INTEGER NOT NULL,
        decision TEXT NOT NULL, -- 'Aprobado', 'Rechazado'
        motivo TEXT NOT NULL,
        revisor TEXT NOT NULL,
        fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (observacion_id) REFERENCES observaciones(id) ON DELETE CASCADE
    );
    """)

    # 8. Tabla de Administrador Único
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS administrador (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        nombre_completo TEXT,
        fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Índices para búsquedas y comparaciones rápidas
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_obs_med ON observaciones(medicamento_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_obs_farm ON observaciones(farmacia_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_obs_fecha ON observaciones(fecha_observacion);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_med_cat ON medicamentos(categoria);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_med_pa ON medicamentos(principio_activo);")

    conn.commit()

    # Sembrar fuentes y administrador inicial si no existen
    seed_initial_data(cursor)
    conn.commit()
    conn.close()

def seed_initial_data(cursor):
    # La contraseña inicial se configura fuera del código.
    cursor.execute("SELECT id FROM administrador WHERE usuario = 'admin'")
    if not cursor.fetchone():
        initial_password = os.environ.get("ADMIN_PASSWORD")
        if not initial_password:
            raise RuntimeError("Define ADMIN_PASSWORD antes de iniciar una base de datos nueva.")
        pwd_hash = generate_password_hash(initial_password)
        cursor.execute("""
            INSERT INTO administrador (usuario, password_hash, nombre_completo)
            VALUES (?, ?, ?)
        """, ("admin", pwd_hash, "Administrador FarmaAhorro"))

    # Fuentes candidatas reales
    fuentes_data = [
        ("Inkafarma", "https://inkafarma.pe/producto/", "farmacia_cadena", 1, "Verificada"),
        ("Mifarma", "https://www.mifarma.com.pe/producto/", "farmacia_cadena", 1, "Verificada"),
        ("DIGEMID Observatorio", "https://opm-digemid.minsa.gob.pe/#/consulta-producto", "oficial", 0, "No compatible HTML (HTTP 403 / SPA)")
    ]
    for nom, url, tipo, hab, est in fuentes_data:
        cursor.execute("SELECT id FROM fuentes WHERE nombre = ?", (nom,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO fuentes (nombre, url_base, tipo, habilitada, ultimo_estado)
                VALUES (?, ?, ?, ?, ?)
            """, (nom, url, tipo, hab, est))

    # Establecimientos / farmacias
    farmacias_data = [
        ("Inkafarma - Lima", "Inkafarma", "Lima", "Lima", "Miraflores", "Nacional"),
        ("Mifarma - Lima", "Mifarma", "Lima", "Lima", "San Isidro", "Nacional"),
        ("Inkafarma - Arequipa", "Inkafarma", "Arequipa", "Arequipa", "Cercado", "Regional"),
        ("Mifarma - Trujillo", "Mifarma", "La Libertad", "Trujillo", "Víctor Larco", "Regional")
    ]
    for nom, cad, dep, prov, dist, cob in farmacias_data:
        cursor.execute("SELECT id FROM farmacias WHERE nombre = ? AND cadena = ?", (nom, cad))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO farmacias (nombre, cadena, departamento, provincia, distrito, cobertura)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (nom, cad, dep, prov, dist, cob))

    # Medicamentos base verificados en fuentes
    meds_data = [
        ("072410", "panadol-forte-65mg-500mg-tableta/072410", "Panadol Forte 65mg + 500mg Tableta", "Paracetamol + Cafeína", "HALEON", "500mg + 65mg", "Tableta", "Oral", "Caja x 100 tabletas", "Analgésicos y Antigripales", 0),
        ("109005", "aspirina-100mg-tabletas/109005", "Aspirina 100mg Tableta", "Ácido Acetilsalicílico", "BAYER", "100mg", "Tableta", "Oral", "Caja x 100 tabletas", "Cardiovascular / Analgésicos", 0),
        ("025764", "apronax-275mg-tabletas-recubiertas/025764", "Apronax 275mg Tableta Recubierta", "Naproxeno Sódico", "BAYER", "275mg", "Tableta Recubierta", "Oral", "Caja x 20 tabletas", "Antiinflamatorios", 0),
        ("085254", "naproxeno-sodico-550mg-tableta-recubierta/085254", "Naproxeno Sódico 550mg Tableta Recubierta", "Naproxeno Sódico", "GENFAR", "550mg", "Tableta Recubierta", "Oral", "Caja x 100 tabletas", "Antiinflamatorios", 1),
        ("036723", "panadol-500mg-tableta/036723", "Panadol 500mg Tableta", "Paracetamol", "GSK", "500mg", "Tableta", "Oral", "Caja x 100 tabletas", "Analgésicos y Antipiréticos", 0),
        ("093090", "panadol-ninos-160mg-5ml-jarabe/093090", "Panadol Niños 160mg/5ml Jarabe", "Paracetamol", "GSK", "160mg/5ml", "Jarabe", "Oral", "Frasco x 60 ml", "Pediatría / Antipiréticos", 0),
        ("072692", "cafiaspirina-forte-650mg-65mg-tableta/072692", "Cafiaspirina Forte 650mg + 65mg Tableta", "Ácido Acetilsalicílico + Cafeína", "BAYER", "650mg + 65mg", "Tableta", "Oral", "Caja x 80 tabletas", "Analgésicos y Antigripales", 0),
        ("074238", "apronax-pro-660mg-comprimido-de-liberacion-modificada/074238", "Apronax Pro 660mg Comprimido Liberación Modificada", "Naproxeno Sódico", "BAYER", "660mg", "Comprimido", "Oral", "Caja x 10 comprimidos", "Antiinflamatorios", 0),
        ("085255", "paracetamol-120mg-5ml-solucion-oral/085255", "Paracetamol 120mg/5ml Solución Oral", "Paracetamol", "PORTUGAL", "120mg/5ml", "Solución Oral", "Oral", "Frasco x 60 ml", "Pediatría / Analgésicos", 1),
        ("085251", "ibuprofeno-100mg-5ml-suspension-oral/085251", "Ibuprofeno 100mg/5ml Suspensión Oral", "Ibuprofeno", "PORTUGAL", "100mg/5ml", "Suspensión Oral", "Oral", "Frasco x 60 ml", "Antiinflamatorios / Pediatría", 1),
        ("085252", "loratadina-5mg-5ml-solucion-oral/085252", "Loratadina 5mg/5ml Solución Oral", "Loratadina", "PORTUGAL", "5mg/5ml", "Solución Oral", "Oral", "Frasco x 60 ml", "Antialérgicos", 1),
        ("093127", "omeprazol-20mg-capsulas/093127", "Omeprazol 20mg Cápsula", "Omeprazol", "PORTUGAL", "20mg", "Cápsula", "Oral", "Caja x 30 cápsulas", "Gastroenterología", 1)
    ]
    for sku, slug, nom, pa, marca, conc, forma, via, cant, cat, gen in meds_data:
        cursor.execute("SELECT id FROM medicamentos WHERE sku = ? OR slug = ?", (sku, slug))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO medicamentos (sku, slug, nombre, principio_activo, marca, concentracion, forma_farmaceutica, via_administracion, cantidad, categoria, es_generico)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (sku, slug, nom, pa, marca, conc, forma, via, cant, cat, gen))

if __name__ == "__main__":
    init_db()
    print("Base de datos SQLite inicializada exitosamente en:", DB_PATH)
