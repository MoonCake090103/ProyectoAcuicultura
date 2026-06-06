import customtkinter as ctk
from PIL import Image
import sqlite3
from tkinter import messagebox
import os
import sys
from datetime import datetime
import textwrap

# ============================================
# CONFIGURACIÓN
# ============================================
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# --- PALETA CORPORATIVA NAVY ---
COLOR_NAVY_OSCURO      = "#0A1628"
COLOR_NAVY_MEDIO       = "#1B3A6B"
COLOR_NAVY_CLARO       = "#2D5AA0"
COLOR_ACENTO_DORADO    = "#C9A84C"
COLOR_ACENTO_CIAN      = "#4FC3F7"
COLOR_BG_PRINCIPAL     = "#F0F4F8"
COLOR_BG_TARJETA       = "#FFFFFF"
COLOR_BG_HEADER        = "#0A1628"
COLOR_TEXTO_PRIMARIO   = "#0A1628"
COLOR_TEXTO_SECUNDARIO = "#5A6A7A"
COLOR_BORDE            = "#D1DCE8"
COLOR_DISPONIBLE       = "#1A7A4A"
COLOR_DISPONIBLE_BG    = "#E8F5EE"
COLOR_OCUPADO          = "#C07A00"
COLOR_OCUPADO_BG       = "#FFF4DC"
COLOR_MANTENIMIENTO    = "#B02020"
COLOR_MANTENIMIENTO_BG = "#FDE8E8"
COLOR_SEPARADOR        = "#C9A84C"
COLOR_ALERTA           = "#B02020"
COLOR_ALERTA_BG        = "#FDE8E8"

# ============================================
# FUENTES
# ============================================
# ── Escala global de fuentes ──────────────────────────────────────────────────
# Sube este valor para agrandar TODA la tipografía del programa de golpe.
# 1.0 = tamaño original  |  1.3 = 30% más grande  |  1.5 = 50% más grande
ESCALA_FUENTE = 1.35

def cargar_fuente(nombre_fuente, tamano, peso="normal"):
    tamano_escalado = max(9, round(tamano * ESCALA_FUENTE))
    try:
        return ctk.CTkFont(family=nombre_fuente, size=tamano_escalado, weight=peso)
    except Exception:
        fallback = "Arial" if "Montserrat" in nombre_fuente else ("Georgia" if "Playfair" in nombre_fuente else "Arial")
        return ctk.CTkFont(family=fallback, size=tamano_escalado, weight=peso)

# ============================================
# RUTAS
# ============================================
def get_db_path():
    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), 'granja_acuicola.db')
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'granja_acuicola.db')

def get_assets_path(filename):
    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), 'assets', filename)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', filename)

# ============================================
# CONEXIÓN COMPARTIDA A BASE DE DATOS
# ============================================
_db_conn = None
_cache = {}
_cache_timestamp = 0

def get_connection():
    global _db_conn
    if _db_conn is None:
        _db_conn = sqlite3.connect(get_db_path(), check_same_thread=False)
        _db_conn.execute("PRAGMA foreign_keys = ON")
        _db_conn.execute("PRAGMA journal_mode = WAL")
    return _db_conn

def close_connection():
    global _db_conn
    if _db_conn is not None:
        try: _db_conn.close()
        except: pass
        _db_conn = None

def invalidar_cache():
    """Llamar después de INSERT/UPDATE/DELETE para limpiar caché."""
    global _cache
    _cache = {}

# ============================================
# BASE DE DATOS
# ============================================
def init_db_completo():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""CREATE TABLE IF NOT EXISTS tanques_fisicos (
        id_tanque INTEGER PRIMARY KEY AUTOINCREMENT, nombre_identificador TEXT NOT NULL,
        capacidad_m3 REAL NOT NULL, estado_actual TEXT DEFAULT 'Disponible', ubicacion TEXT,
        fecha_fin_mantenimiento DATETIME)""")
    # Migración segura: agregar columnas si no existen (para BDs existentes)
    try:
        cursor.execute("ALTER TABLE tanques_fisicos ADD COLUMN fecha_fin_mantenimiento DATETIME")
    except Exception:
        pass  # ya existe
    try:
        cursor.execute("ALTER TABLE tanques_fisicos ADD COLUMN fecha_ultimo_reset DATETIME")
    except Exception:
        pass  # ya existe
    try:
        cursor.execute("ALTER TABLE tanques_fisicos ADD COLUMN fecha_programada_mantenimiento DATETIME")
    except Exception:
        pass  # ya existe
    cursor.execute("""CREATE TABLE IF NOT EXISTS proveedores (
        id_proveedor INTEGER PRIMARY KEY AUTOINCREMENT, nombre_empresa TEXT NOT NULL,
        contacto TEXT, telefono TEXT, email TEXT, fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP)""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS orden_compra_inicial (
        id_orden INTEGER PRIMARY KEY AUTOINCREMENT, id_proveedor INTEGER NOT NULL,
        no_factura TEXT NOT NULL, no_lote_proveedor TEXT NOT NULL, fecha_compra DATE NOT NULL,
        cantidad_total_inicial INTEGER NOT NULL, costo_total REAL, estado TEXT DEFAULT 'Activo',
        FOREIGN KEY (id_proveedor) REFERENCES proveedores(id_proveedor))""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS lotes_produccion (
        id_lote INTEGER PRIMARY KEY AUTOINCREMENT, id_orden_origen INTEGER NOT NULL,
        id_lote_padre INTEGER, cantidad_actual INTEGER NOT NULL, etapa_actual TEXT,
        fecha_inicio_lote DATETIME DEFAULT CURRENT_TIMESTAMP, status TEXT DEFAULT 'Activo',
        FOREIGN KEY (id_orden_origen) REFERENCES orden_compra_inicial(id_orden),
        FOREIGN KEY (id_lote_padre) REFERENCES lotes_produccion(id_lote))""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS historial_movimientos (
        id_movimiento INTEGER PRIMARY KEY AUTOINCREMENT, id_lote INTEGER NOT NULL,
        id_tanque_origen INTEGER, id_tanque_destino INTEGER NOT NULL, subdivision_destino TEXT,
        fecha_movimiento DATETIME DEFAULT CURRENT_TIMESTAMP, cantidad_asignada INTEGER NOT NULL,
        gramaje_inicial REAL, gramaje_final REAL, observaciones TEXT,
        FOREIGN KEY (id_lote) REFERENCES lotes_produccion(id_lote),
        FOREIGN KEY (id_tanque_origen) REFERENCES tanques_fisicos(id_tanque),
        FOREIGN KEY (id_tanque_destino) REFERENCES tanques_fisicos(id_tanque))""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS cosechas (
        id_cosecha INTEGER PRIMARY KEY AUTOINCREMENT, id_lote INTEGER NOT NULL,
        id_tanque INTEGER NOT NULL, fecha_cosecha DATE NOT NULL, cantidad_cosechada INTEGER NOT NULL,
        gramaje_final REAL NOT NULL, peso_total REAL NOT NULL, destino TEXT, cliente TEXT,
        observaciones TEXT, inocuidad_realizada BOOLEAN DEFAULT 0, no_control_inocuidad TEXT,
        FOREIGN KEY (id_lote) REFERENCES lotes_produccion(id_lote),
        FOREIGN KEY (id_tanque) REFERENCES tanques_fisicos(id_tanque))""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS pruebas_inocuidad (
        id_prueba INTEGER PRIMARY KEY AUTOINCREMENT,
        id_lote INTEGER NOT NULL,
        no_control TEXT,
        fecha_evaluacion DATE NOT NULL,
        medida_preventiva TEXT,
        resultado TEXT,
        realizada_por TEXT,
        dictamen TEXT,
        FOREIGN KEY (id_lote) REFERENCES lotes_produccion(id_lote))""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS incidencias (
        id_incidencia INTEGER PRIMARY KEY AUTOINCREMENT,
        id_lote INTEGER, id_orden_compra INTEGER,
        fecha_reporte DATETIME DEFAULT CURRENT_TIMESTAMP,
        fecha_compra_referencia DATE, accion_a_realizar TEXT,
        status TEXT DEFAULT 'Abierto', tipo TEXT, descripcion TEXT,
        responsable TEXT, cantidad_bajas INTEGER DEFAULT 0,
        medicamento TEXT, dosis TEXT, duracion TEXT,
        nivel_alerta TEXT DEFAULT 'Normal',
        FOREIGN KEY (id_lote) REFERENCES lotes_produccion(id_lote))""")
    # Migración segura de columnas tanques_fisicos
    for col_mig, tipo_mig in [("color_lote", "TEXT"), ("tipo_estanque", "TEXT DEFAULT 'Normal'")]:
        try:
            cursor.execute(f"ALTER TABLE tanques_fisicos ADD COLUMN {col_mig} {tipo_mig}")
        except Exception:
            pass
    conn.commit()

    # Migración segura de columnas incidencias
    cols_inc = ["tipo","descripcion","responsable","cantidad_bajas",
                "medicamento","dosis","duracion","nivel_alerta"]
    for col in cols_inc:
        try:
            if col in ["cantidad_bajas"]:
                cursor.execute(f"ALTER TABLE incidencias ADD COLUMN {col} INTEGER DEFAULT 0")
            else:
                cursor.execute(f"ALTER TABLE incidencias ADD COLUMN {col} TEXT")
        except Exception:
            pass
    conn.commit()

def obtener_proveedores():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id_proveedor, nombre_empresa FROM proveedores ORDER BY nombre_empresa")
    proveedores = cursor.fetchall()

    return proveedores

def obtener_estanques_disponibles(excluir_ids=None):
    """Retorna lista de (id_tanque, nombre, capacidad_m3) de estanques realmente disponibles.
    Excluye: Mantenimiento activo, y programados con fecha futura.
    Auto-expira programaciones con fecha pasada."""
    conn = get_connection()
    cursor = conn.cursor()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # Auto-expirar: limpiar programaciones cuya fecha ya pasó
    cursor.execute("""UPDATE tanques_fisicos
        SET estado_actual='Disponible', fecha_programada_mantenimiento=NULL
        WHERE fecha_programada_mantenimiento IS NOT NULL
        AND fecha_programada_mantenimiento <= ?
        AND estado_actual='Mantenimiento'""", (ahora,))
    if cursor.rowcount > 0:
        conn.commit()
    # Ahora sí, obtener los disponibles
    cursor.execute("""SELECT id_tanque, nombre_identificador, capacidad_m3 FROM tanques_fisicos
        WHERE estado_actual = 'Disponible'
        AND (fecha_programada_mantenimiento IS NULL
             OR fecha_programada_mantenimiento <= ?)
        ORDER BY id_tanque""", (ahora,))
    todos = cursor.fetchall()

    if excluir_ids:
        todos = [e for e in todos if e[0] not in excluir_ids]
    return todos


# ── Densidad de siembra ──────────────────────────────────────────────────────
# Fórmula: Densidad = Número de organismos / Volumen del estanque (m³)
# Límites (ajustables con el ingeniero acuícola):
DENSIDAD_LIMITE_PELIGRO      = 100  # > 100 peces/m³ → PELIGRO  (bloquea)
DENSIDAD_LIMITE_ADVERTENCIA  =  70  # 70-100 peces/m³ → ADVERTENCIA (permite con aviso)
# < 70 peces/m³ → ÓPTIMO

def calcular_densidad(cantidad_peces, capacidad_m3):
    """Calcula la densidad de siembra y retorna (nivel, titulo, mensaje, color_hex, puede_asignar).
    nivel: 'peligro' | 'advertencia' | 'ok'
    """
    if not capacidad_m3 or capacidad_m3 <= 0:
        return "ok", "", "", "#27AE60", True
    densidad = cantidad_peces / capacidad_m3
    max_optimo     = int(capacidad_m3 * DENSIDAD_LIMITE_ADVERTENCIA)
    max_advertencia = int(capacidad_m3 * DENSIDAD_LIMITE_PELIGRO)
    if densidad > DENSIDAD_LIMITE_PELIGRO:
        titulo = "⛔  PELIGRO — Densidad Crítica"
        msg = (f"Densidad calculada: {densidad:.1f} peces/m³  (límite: {DENSIDAD_LIMITE_PELIGRO} peces/m³)\n\n"
               f"El estanque de {capacidad_m3} m³ NO puede contener {cantidad_peces:,} alevines.\n"
               f"Capacidad máxima segura: {max_advertencia:,} alevines.\n\n"
               f"No se permite la asignación con esta cantidad.")
        return "peligro", titulo, msg, "#C0392B", False
    elif densidad > DENSIDAD_LIMITE_ADVERTENCIA:
        # Calcular el gramaje aproximado al que la densidad se volverá crítica
        # Usando relación biomasa: al crecer los peces aumenta la carga
        # Estimación: densidad_critica / densidad_actual * gramaje_actual (referencia 1 g)
        gramaje_critico = round((DENSIDAD_LIMITE_PELIGRO / densidad) * 1, 2)
        titulo = "⚠  ADVERTENCIA — Densidad Elevada"
        msg = (f"Densidad calculada: {densidad:.1f} peces/m³  (recomendado: < {DENSIDAD_LIMITE_ADVERTENCIA} peces/m³)\n\n"
               f"El estanque puede contener esta cantidad actualmente,\n"
               f"pero la densidad se volverá crítica aproximadamente\n"
               f"al llegar a {gramaje_critico} g/pez.\n\n"
               f"Capacidad óptima: {max_optimo:,} alevines  |  "
               f"Máxima permitida: {max_advertencia:,} alevines.\n\n"
               f"No es recomendable a largo plazo. ¿Deseas continuar?")
        return "advertencia", titulo, msg, "#E67E22", True
    else:
        titulo = "✅  ÓPTIMO — Densidad Adecuada"
        msg = (f"Densidad calculada: {densidad:.1f} peces/m³  (óptimo: < {DENSIDAD_LIMITE_ADVERTENCIA} peces/m³)\n\n"
               f"El estanque de {capacidad_m3} m³ puede contener {cantidad_peces:,} alevines sin problemas.")
        return "ok", titulo, msg, "#27AE60", True

def agregar_proveedor_db(nombre_empresa, contacto=None, telefono=None, email=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO proveedores (nombre_empresa, contacto, telefono, email) VALUES (?, ?, ?, ?)",
                   (nombre_empresa, contacto, telefono, email))
    conn.commit()
    invalidar_cache()
    id_proveedor = cursor.lastrowid

    return id_proveedor

def agregar_orden_compra_db(id_proveedor, no_factura, no_lote_proveedor, fecha_compra, cantidad_total_inicial, costo_total=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO orden_compra_inicial
        (id_proveedor, no_factura, no_lote_proveedor, fecha_compra, cantidad_total_inicial, costo_total, estado)
        VALUES (?, ?, ?, ?, ?, ?, 'Activo')""",
        (id_proveedor, no_factura, no_lote_proveedor, fecha_compra, cantidad_total_inicial, costo_total))
    conn.commit()
    invalidar_cache()
    id_orden = cursor.lastrowid

    return id_orden

def agregar_lote_produccion_db(id_orden_origen, cantidad_actual, etapa_actual, id_lote_padre=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO lotes_produccion
        (id_orden_origen, id_lote_padre, cantidad_actual, etapa_actual, status) VALUES (?, ?, ?, ?, 'Activo')""",
        (id_orden_origen, id_lote_padre, cantidad_actual, etapa_actual))
    conn.commit()
    invalidar_cache()
    id_lote = cursor.lastrowid

    return id_lote

def agregar_movimiento_db(id_lote, id_tanque_destino, cantidad_asignada, gramaje_inicial, subdivision_destino=None, observaciones=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""INSERT INTO historial_movimientos
        (id_lote, id_tanque_origen, id_tanque_destino, subdivision_destino, cantidad_asignada, gramaje_inicial, observaciones)
        VALUES (?, NULL, ?, ?, ?, ?, ?)""",
        (id_lote, id_tanque_destino, subdivision_destino, cantidad_asignada, gramaje_inicial, observaciones))
    conn.commit()
    invalidar_cache()
    id_movimiento = cursor.lastrowid

    return id_movimiento

def contar_estanques():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM tanques_fisicos")
    count = cursor.fetchone()[0]

    return count

def obtener_estanques():
    conn = get_connection()
    cursor = conn.cursor()
    # Orden: Normal agrupado por color_lote (NULL al final del grupo Normal),
    #        luego Cosecha, luego CosechaMaxima
    cursor.execute("""SELECT id_tanque, nombre_identificador, capacidad_m3,
        estado_actual, ubicacion, fecha_programada_mantenimiento,
        COALESCE(color_lote, ''), COALESCE(tipo_estanque, 'Normal')
        FROM tanques_fisicos
        ORDER BY
            CASE COALESCE(tipo_estanque,'Normal')
                WHEN 'Normal'        THEN 0
                WHEN 'Cosecha'       THEN 1
                WHEN 'CosechaMaxima' THEN 2
                ELSE 3 END,
            COALESCE(color_lote, 'zzzzzz'),
            id_tanque""")
    estanques = cursor.fetchall()
    return estanques


# Paleta de colores rotativa para identificar cosechas
PALETA_COSECHAS = [
    "#3B82F6",  # azul
    "#8B5CF6",  # violeta
    "#EC4899",  # rosa
    "#F59E0B",  # ámbar
    "#10B981",  # esmeralda
    "#EF4444",  # rojo
    "#06B6D4",  # cian
    "#F97316",  # naranja
    "#84CC16",  # lima
    "#6366F1",  # índigo
]

def obtener_color_orden(id_orden):
    """Retorna el color ya asignado a esta orden, o asigna uno nuevo de la paleta."""
    conn = get_connection()
    cursor = conn.cursor()
    # Buscar si algún estanque ya tiene color asignado para esta orden
    cursor.execute("""
        SELECT DISTINCT tf.color_lote FROM tanques_fisicos tf
        JOIN historial_movimientos hm ON hm.id_tanque_destino = tf.id_tanque
        JOIN lotes_produccion lp ON lp.id_lote = hm.id_lote
        WHERE lp.id_orden_origen = ? AND tf.color_lote IS NOT NULL
        LIMIT 1
    """, (id_orden,))
    row = cursor.fetchone()
    if row and row[0]:
        return row[0]
    # Asignar el siguiente color disponible de la paleta (rotativo por id_orden)
    return PALETA_COSECHAS[(id_orden - 1) % len(PALETA_COSECHAS)]


def pintar_estanque(id_tanque, color_hex):
    """Asigna un color de lote al estanque."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE tanques_fisicos SET color_lote=? WHERE id_tanque=?",
                   (color_hex, id_tanque))
    conn.commit()
    invalidar_cache()


def despintar_estanque(id_tanque):
    """Quita el color de lote del estanque (solo si tipo=Normal y ya no tiene lotes activos)."""
    conn = get_connection()
    cursor = conn.cursor()
    # Solo despintar si no tiene lotes activos
    cursor.execute("""
        SELECT COUNT(*) FROM lotes_produccion lp
        JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
        WHERE hm.id_tanque_destino = ? AND lp.status = 'Activo'
    """, (id_tanque,))
    activos = cursor.fetchone()[0]
    if activos == 0:
        cursor.execute("UPDATE tanques_fisicos SET color_lote=NULL WHERE id_tanque=?",
                       (id_tanque,))
        conn.commit()
        invalidar_cache()

def agregar_estanque_db(nombre, capacidad, estado, ubicacion, tipo_estanque="Normal"):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO tanques_fisicos (nombre_identificador, capacidad_m3, estado_actual, ubicacion, tipo_estanque) VALUES (?, ?, ?, ?, ?)",
            (nombre, float(capacidad), estado, ubicacion, tipo_estanque))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo agregar el estanque: {e}")
        return False

def actualizar_estado_tanque_db(id_tanque, estado):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE tanques_fisicos SET estado_actual = ? WHERE id_tanque = ?", (estado, id_tanque))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo actualizar el estanque: {e}")
        return False

def finalizar_mantenimiento_db(id_tanque):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1. Marcar lotes activos en este tanque como 'Finalizado' (ciclo anterior)
        cursor.execute("""
            UPDATE lotes_produccion SET status = 'Finalizado'
            WHERE id_lote IN (
                SELECT DISTINCT hm.id_lote
                FROM historial_movimientos hm
                WHERE hm.id_tanque_destino = ?
            )
            AND status = 'Activo'
        """, (id_tanque,))

        # 2. Liberar el tanque
        cursor.execute("""UPDATE tanques_fisicos
            SET estado_actual = 'Disponible',
                fecha_fin_mantenimiento = NULL,
                fecha_ultimo_reset = ?
            WHERE id_tanque = ?""", (ahora, id_tanque))

        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo finalizar el mantenimiento: {e}")
        return False

def obtener_ordenes_con_pendientes():

    """
    Retorna lista de dicts con órdenes que tienen alevines sin asignar.
    Pendiente = cantidad_total_inicial - total_en_estanques - cosechados - pérdidas
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                oci.id_orden,
                oci.no_factura,
                oci.no_lote_proveedor,
                oci.fecha_compra,
                oci.cantidad_total_inicial,

                /* Solo lotes ACTIVOS (en estanques) */
                COALESCE((
                    SELECT SUM(lp2.cantidad_actual)
                    FROM lotes_produccion lp2
                    WHERE lp2.id_orden_origen = oci.id_orden
                      AND lp2.status = 'Activo'
                ), 0) AS total_en_estanques,

                /* Cosechados: cantidad original */
                COALESCE((
                    SELECT SUM(c.cantidad_cosechada)
                    FROM cosechas c
                    JOIN lotes_produccion lp3 ON lp3.id_lote = c.id_lote
                    WHERE lp3.id_orden_origen = oci.id_orden
                ), 0) AS total_cosechado,

                /* Pérdidas registradas */
                COALESCE((
                    SELECT SUM(i.cantidad_bajas)
                    FROM incidencias i
                    JOIN lotes_produccion lp4 ON lp4.id_lote = i.id_lote
                    WHERE lp4.id_orden_origen = oci.id_orden
                      AND i.tipo = 'Mortalidad'
                ), 0) AS total_perdidas,

                p.nombre_empresa,
                oci.id_proveedor
            FROM orden_compra_inicial oci
            JOIN proveedores p ON oci.id_proveedor = p.id_proveedor
            WHERE oci.estado = 'Activo'
            ORDER BY oci.fecha_compra DESC
        """)
        filas = cursor.fetchall()
    
        resultado = []
        for f in filas:
            total_comprado = f[4]
            en_estanques   = f[5]
            cosechados     = f[6]
            perdidas        = f[7]
            # Pendiente = comprado - lo que está en estanques - cosechados - pérdidas
            pendiente = total_comprado - en_estanques - cosechados - perdidas
            if pendiente < 0:
                pendiente = 0
            if pendiente > 0:
                resultado.append({
                    "id_orden":       f[0],
                    "no_factura":     f[1],
                    "no_lote":        f[2],
                    "fecha_compra":   f[3],
                    "total_comprado": f[4],
                    "total_asignado": en_estanques,
                    "total_perdidas": perdidas,
                    "pendiente":      pendiente,
                    "proveedor":      f[8],
                    "id_proveedor":   f[9],
                })
        return resultado
    except Exception as e:
        print(f"Error obteniendo pendientes: {e}")
        return []


def obtener_detalle_lote_por_tanque(id_tanque):
    """
    Dado un tanque ocupado, devuelve:
      - datos de la orden de compra y proveedor (compartidos)
      - lista de TODOS los estanques/lotes ligados a esa misma orden
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 1. Obtener el id_orden del lote activo en este tanque
        cursor.execute("""
            SELECT lp.id_orden_origen
            FROM lotes_produccion lp
            JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
            WHERE hm.id_tanque_destino = ?
            ORDER BY hm.fecha_movimiento DESC LIMIT 1
        """, (id_tanque,))
        row = cursor.fetchone()
        if not row:
        
            return None
        id_orden = row[0]

        # 2. Datos generales de la orden + proveedor
        cursor.execute("""
            SELECT oci.id_orden, oci.no_factura, oci.no_lote_proveedor,
                   oci.fecha_compra, oci.cantidad_total_inicial, oci.costo_total,
                   p.nombre_empresa, p.contacto, p.telefono, p.email
            FROM orden_compra_inicial oci
            JOIN proveedores p ON p.id_proveedor = oci.id_proveedor
            WHERE oci.id_orden = ?
        """, (id_orden,))
        orden = cursor.fetchone()

        # 3. Lotes a mostrar:
        #    a) Lotes-HOJA normales: Activo/Cosechado sin hijos Activo/Cosechado
        #    b) Lotes con traslado PARCIAL a cosecha: siguen Activo con cantidad > 0
        #       aunque tengan hijos Activo (los sublotes de cosecha).
        cursor.execute("""
            SELECT
                tf.nombre_identificador,
                tf.ubicacion,
                lp.cantidad_actual,
                lp.etapa_actual,
                lp.fecha_inicio_lote,
                lp.status,
                hm.gramaje_inicial,
                hm.observaciones,
                hm.fecha_movimiento,
                tf.id_tanque,
                lp.id_lote,
                tf.tipo_estanque,
                tf.capacidad_m3
            FROM lotes_produccion lp
            JOIN (
                SELECT id_lote, gramaje_inicial, observaciones,
                       id_tanque_destino, fecha_movimiento,
                       ROW_NUMBER() OVER (
                           PARTITION BY id_lote ORDER BY fecha_movimiento DESC
                       ) AS rn
                FROM historial_movimientos
            ) hm ON hm.id_lote = lp.id_lote AND hm.rn = 1
            JOIN tanques_fisicos tf ON tf.id_tanque = hm.id_tanque_destino
            WHERE lp.id_orden_origen = ?
              AND (
                  -- Caso A: lote hoja sin hijos activos (comportamiento original)
                  (
                      lp.status IN ('Activo', 'Cosechado')
                      AND NOT EXISTS (
                          SELECT 1 FROM lotes_produccion hijo
                          WHERE hijo.id_lote_padre = lp.id_lote
                            AND hijo.status IN ('Activo', 'Cosechado')
                      )
                  )
                  OR
                  -- Caso B: traslado parcial a cosecha — origen sigue Activo con
                  -- cantidad > 0 aunque tenga hijos sublotes en estanque cosecha
                  (
                      lp.status = 'Activo'
                      AND lp.cantidad_actual > 0
                      AND EXISTS (
                          SELECT 1 FROM lotes_produccion hijo
                          JOIN historial_movimientos hm2 ON hm2.id_lote = hijo.id_lote
                          JOIN tanques_fisicos tf2 ON tf2.id_tanque = hm2.id_tanque_destino
                          WHERE hijo.id_lote_padre = lp.id_lote
                            AND hijo.status = 'Activo'
                            AND tf2.tipo_estanque IN ('Cosecha', 'CosechaMaxima')
                      )
                  )
              )
            ORDER BY hm.fecha_movimiento ASC
        """, (id_orden,))
        lotes_raw = cursor.fetchall()
    

        # Deduplicar: una fila por (id_tanque, id_lote) — la última fila gana
        lotes_dict = {}
        for l in lotes_raw:
            key = (l[9], l[10])  # (id_tanque, id_lote)
            lotes_dict[key] = l

        # Para estanques de cosecha: calcular total real y desglose de orígenes
        # (pueden tener sublotes de múltiples órdenes/estanques distintos)
        def _desglose_cosecha(id_tanque_cosecha):
            """Retorna (total, [(nombre_origen, cantidad), ...]) para un estanque cosecha."""
            cursor.execute("""
                SELECT
                    COALESCE(
                        (SELECT tf2.nombre_identificador
                         FROM historial_movimientos hm2
                         JOIN tanques_fisicos tf2 ON tf2.id_tanque = hm2.id_tanque_origen
                         WHERE hm2.id_lote = lp.id_lote
                         ORDER BY hm2.fecha_movimiento ASC LIMIT 1),
                        'Origen desconocido'
                    ) AS nombre_origen,
                    lp.cantidad_actual
                FROM lotes_produccion lp
                JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
                WHERE hm.id_tanque_destino = ?
                  AND lp.status = 'Activo'
                GROUP BY lp.id_lote
                ORDER BY hm.fecha_movimiento ASC
            """, (id_tanque_cosecha,))
            rows = cursor.fetchall()
            total = sum(r[1] for r in rows)
            desglose = [(r[0], r[1]) for r in rows]
            return total, desglose

        no_lote_str = orden[2]

        lotes_lista = []
        for l in lotes_dict.values():
            tipo_est = l[11]
            es_cosecha = tipo_est in ("Cosecha", "CosechaMaxima")
            if es_cosecha:
                total_real, desglose = _desglose_cosecha(l[9])
            else:
                total_real = l[2]
                desglose = []
            lotes_lista.append({
                "nombre_tanque": l[0],
                "ubicacion":     l[1] or "—",
                "cantidad":      total_real,
                "etapa":         l[3],
                "fecha_inicio":  l[4].split(" ")[0] if l[4] else "—",
                "status":        l[5],
                "gramaje":       l[6],
                "observaciones": l[7] or "—",
                "fecha_mov":     l[8].split(" ")[0] if l[8] else "—",
                "id_tanque":     l[9],
                "id_lote_real":  l[10],
                "no_lote":       no_lote_str,
                "tipo_estanque": tipo_est,
                "capacidad_m3":  l[12] or 0,
                "desglose":      desglose,   # [(nombre_origen, cant), ...]
            })

        return {
            "id_orden":         orden[0],
            "no_factura":       orden[1],
            "no_lote":          no_lote_str,
            "fecha_compra":     orden[3],
            "total_comprado":   orden[4],
            "costo_total":      orden[5],
            "proveedor":        orden[6],
            "contacto":         orden[7] or "—",
            "telefono":         orden[8] or "—",
            "email":            orden[9] or "—",
            "lotes":            lotes_lista,
        }
    except Exception as e:
        print(f"Error detalle lote: {e}")
        return None


def obtener_historial_tanque(id_tanque):
    """Retorna el historial completo de movimientos e información de lotes para un tanque."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                hm.id_movimiento,
                hm.id_lote,
                COALESCE(tor.nombre_identificador, 'Ingreso inicial') AS origen,
                td.nombre_identificador AS destino,
                lp.etapa_actual,
                lp.status,
                oci.no_lote_proveedor,
                oci.no_factura,
                oci.fecha_compra,
                p.nombre_empresa,
                hm.cantidad_asignada,
                hm.gramaje_inicial,
                hm.gramaje_final,
                hm.observaciones,
                hm.fecha_movimiento
            FROM historial_movimientos hm
            LEFT JOIN tanques_fisicos tor ON tor.id_tanque = hm.id_tanque_origen
            LEFT JOIN tanques_fisicos td ON td.id_tanque = hm.id_tanque_destino
            LEFT JOIN lotes_produccion lp ON lp.id_lote = hm.id_lote
            LEFT JOIN orden_compra_inicial oci ON oci.id_orden = lp.id_orden_origen
            LEFT JOIN proveedores p ON p.id_proveedor = oci.id_proveedor
            WHERE hm.id_tanque_destino = ? OR hm.id_tanque_origen = ?
            ORDER BY hm.fecha_movimiento DESC, hm.id_movimiento DESC
        """, (id_tanque, id_tanque))
        rows = cursor.fetchall()
    

        if not rows:
            return None

        movimientos = []
        lotes_dict = {}
        for r in rows:
            movimientos.append({
                "id_movimiento": r[0],
                "id_lote": r[1],
                "origen": r[2],
                "destino": r[3] or "—",
                "etapa": r[4] or "—",
                "status": r[5] or "—",
                "no_lote": r[6] or "—",
                "factura": r[7] or "—",
                "fecha_compra": r[8] or "—",
                "proveedor": r[9] or "—",
                "cantidad_asignada": r[10] if r[10] is not None else 0,
                "gramaje_inicial": r[11] if r[11] is not None else 0,
                "gramaje_final": r[12] if r[12] is not None else 0,
                "observaciones": r[13] or "—",
                "fecha_movimiento": r[14] or "—",
            })
            if r[1] not in lotes_dict:
                lotes_dict[r[1]] = {
                    "id_lote": r[1],
                    "no_lote": r[6] or "—",
                    "factura": r[7] or "—",
                    "proveedor": r[9] or "—",
                    "etapa": r[4] or "—",
                    "status": r[5] or "—",
                }

        return {
            "id_tanque": id_tanque,
            "movimientos": movimientos,
            "lotes": list(lotes_dict.values()),
        }
    except Exception as e:
        print(f"Error historial tanque: {e}")
        return None


def registrar_prueba_inocuidad_db(id_lote, no_control, fecha_evaluacion,
                                   medida_preventiva, resultado, realizada_por, dictamen):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""INSERT INTO pruebas_inocuidad
            (id_lote, no_control, fecha_evaluacion, medida_preventiva,
             resultado, realizada_por, dictamen)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (id_lote, no_control, fecha_evaluacion, medida_preventiva,
             resultado, realizada_por, dictamen))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        import traceback; traceback.print_exc()
        return False

def obtener_pruebas_inocuidad(id_lote):
    """Retorna lista de pruebas de inocuidad para un lote, más reciente primero."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""SELECT id_prueba, no_control, fecha_evaluacion,
            medida_preventiva, resultado, realizada_por, dictamen
            FROM pruebas_inocuidad WHERE id_lote = ?
            ORDER BY fecha_evaluacion DESC""", (id_lote,))
        rows = cursor.fetchall()
    
        return [{"id_prueba": r[0], "no_control": r[1] or "—",
                 "fecha": r[2], "medida_preventiva": r[3] or "—",
                 "resultado": r[4] or "—", "realizada_por": r[5] or "—",
                 "dictamen": r[6] or "—"} for r in rows]
    except Exception as e:
        print(f"Error obteniendo pruebas: {e}")
        return []


def verificar_mantenimientos_vencidos():
    """Revisa tanques en Mantenimiento cuyo timer ya venció y los pone Disponible."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""UPDATE tanques_fisicos
            SET estado_actual='Disponible', fecha_fin_mantenimiento=NULL
            WHERE estado_actual='Mantenimiento'
            AND fecha_fin_mantenimiento IS NOT NULL
            AND fecha_fin_mantenimiento <= ?""", (ahora,))
        conn.commit()
    
    except Exception as e:
        print(f"Error verificando mantenimientos: {e}")

def poner_en_mantenimiento_db(id_tanque, horas):
    """Marca un tanque en Mantenimiento con fecha_fin calculada."""
    try:
        from datetime import timedelta
        fin = (datetime.now() + timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""UPDATE tanques_fisicos
            SET estado_actual='Mantenimiento', fecha_fin_mantenimiento=?
            WHERE id_tanque=?""", (fin, id_tanque))
        conn.commit()
        invalidar_cache()
        # Despintar el estanque origen si ya no tiene lotes activos
        if modo in ("traslado", "division"):
            despintar_estanque(id_tanque_origen)
        return True
    except Exception as e:
        print(f"Error mantenimiento: {e}")
        return False

def programar_mantenimiento_db(id_tanque, fecha_hora):
    """Programa mantenimiento para un tanque en fecha/hora específica."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""UPDATE tanques_fisicos
            SET fecha_programada_mantenimiento=?
            WHERE id_tanque=?""", (fecha_hora, id_tanque))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        print(f"Error programando mantenimiento: {e}")
        return False

def cancelar_programacion_db(id_tanque):
    """Cancela la programación de mantenimiento de un tanque."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""UPDATE tanques_fisicos
            SET fecha_programada_mantenimiento=NULL
            WHERE id_tanque=?""", (id_tanque,))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        print(f"Error cancelando programación: {e}")
        return False

def verificar_programaciones_pendientes():
    """Revisa tanques con mantenimiento programado y los pone en Mantenimiento si ya es hora."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Activar mantenimientos programados cuya hora ya llegó
        cursor.execute("""UPDATE tanques_fisicos
            SET estado_actual='Mantenimiento',
                fecha_fin_mantenimiento = datetime(fecha_programada_mantenimiento, '+48 hours'),
                fecha_programada_mantenimiento=NULL
            WHERE fecha_programada_mantenimiento IS NOT NULL
            AND fecha_programada_mantenimiento <= ?
            AND estado_actual='Disponible'""", (ahora,))
        if cursor.rowcount > 0:
            conn.commit()
            invalidar_cache()
            return cursor.rowcount  # cantidad de tanques activados
        return 0
    except Exception as e:
        print(f"Error verificando programaciones: {e}")
        return 0

def obtener_tanques_programados():
    """Retorna tanques con mantenimiento programado que aún no se activa."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""SELECT id_tanque, nombre_identificador,
            fecha_programada_mantenimiento
            FROM tanques_fisicos
            WHERE fecha_programada_mantenimiento IS NOT NULL
            AND estado_actual='Disponible'""")
        return cursor.fetchall()
    except Exception as e:
        print(f"Error obteniendo programados: {e}")
        return []

def validar_estanque_disponible(id_tanque, mostrar_mensaje=True):
    """Retorna True si el estanque puede recibir alevines/movimientos.
    Auto-expira mantenimientos programados cuya fecha ya pasó."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""SELECT estado_actual, fecha_programada_mantenimiento,
            nombre_identificador
            FROM tanques_fisicos WHERE id_tanque=?""", (id_tanque,))
        row = cursor.fetchone()
        if not row:
            return False
        estado, fecha_prog, nombre = row

        # Auto-expirar: si tiene fecha programada pero ya pasó, limpiar
        if fecha_prog is not None:
            try:
                fecha_prog_dt = datetime.strptime(fecha_prog, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                fecha_prog_dt = None
            if fecha_prog_dt and fecha_prog_dt <= datetime.now():
                cursor.execute("""UPDATE tanques_fisicos
                    SET estado_actual='Disponible',
                        fecha_programada_mantenimiento=NULL
                    WHERE id_tanque=?""", (id_tanque,))
                conn.commit()
                invalidar_cache()
                return True  # Ya se limpió, está libre

        # Bloquear si está en mantenimiento activo
        if estado == "Mantenimiento":
            if mostrar_mensaje:
                messagebox.showerror("Estanque no disponible",
                    f"'{nombre}' está en proceso de mantenimiento.\n"
                    f"No se pueden asignar alevines ni realizar movimientos.")
            return False

        # Bloquear si tiene fecha futura
        if fecha_prog is not None:
            try:
                fecha_prog_dt = datetime.strptime(fecha_prog, "%Y-%m-%d %H:%M:%S")
                if fecha_prog_dt > datetime.now():
                    if mostrar_mensaje:
                        messagebox.showerror("Estanque no disponible",
                            f"'{nombre}' tiene mantenimiento programado para:\n"
                            f"{fecha_prog[:16]}\n\n"
                            f"No se pueden asignar alevines ni realizar movimientos.\n"
                            f"Intente con otro estanque.")
                    return False
            except ValueError:
                pass

        return True
    except Exception as e:
        print(f"Error validando estanque: {e}")
        if mostrar_mensaje:
            messagebox.showerror("Error de validación",
                f"No se pudo validar el estado del estanque.\n\n{e}")
        return False

def validar_lista_estanques_disponibles(ids_estanques):
    """Valida que TODOS los estanques de la lista estén disponibles.
    Auto-expira fechas pasadas. Retorna (True, "") o (False, mensaje)."""
    for id_t in ids_estanques:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""SELECT estado_actual, fecha_programada_mantenimiento,
            nombre_identificador
            FROM tanques_fisicos WHERE id_tanque=?""", (id_t,))
        row = cursor.fetchone()
        if not row:
            return False, f"Estanque ID {id_t} no encontrado"
        estado, fecha_prog, nombre = row

        # Auto-expirar fecha pasada
        if fecha_prog is not None:
            try:
                fecha_prog_dt = datetime.strptime(fecha_prog, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                fecha_prog_dt = None
            if fecha_prog_dt and fecha_prog_dt <= datetime.now():
                cursor.execute("""UPDATE tanques_fisicos
                    SET estado_actual='Disponible',
                        fecha_programada_mantenimiento=NULL
                    WHERE id_tanque=?""", (id_t,))
                conn.commit()
                continue  # Ya se limpió, pasar al siguiente

        if estado == "Mantenimiento":
            return False, f"'{nombre}' está en mantenimiento"
        if fecha_prog is not None:
            try:
                fecha_prog_dt = datetime.strptime(fecha_prog, "%Y-%m-%d %H:%M:%S")
                if fecha_prog_dt > datetime.now():
                    return False, f"'{nombre}' tiene mantenimiento programado para {fecha_prog[:16]}"
            except ValueError:
                pass
    return True, ""

def puede_eliminar_estanque_db(id_tanque):
    """Verifica si el estanque puede eliminarse.
    Solo se puede eliminar si:
      - estado_actual = 'Disponible'
      - No tiene lotes Activos o Cosechados asociados
      - No tiene movimientos pendientes
    Retorna (puede: bool, motivo: str)
    """
    conn = get_connection()
    cursor = conn.cursor()
    # Verificar estado
    cursor.execute("SELECT estado_actual, nombre_identificador FROM tanques_fisicos WHERE id_tanque=?",
                   (id_tanque,))
    row = cursor.fetchone()
    if not row:
        return False, "Estanque no encontrado."
    estado, nombre = row
    if estado != "Disponible":
        return False, (f"El estanque '{nombre}' está en estado '{estado}'.\n"
                       f"Solo se pueden eliminar estanques DISPONIBLES.")
    # Verificar lotes activos o cosechados relacionados
    cursor.execute("""
        SELECT COUNT(*) FROM lotes_produccion lp
        JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
        WHERE hm.id_tanque_destino = ?
          AND lp.status IN ('Activo', 'Cosechado')
    """, (id_tanque,))
    lotes_con_datos = cursor.fetchone()[0]
    if lotes_con_datos > 0:
        return False, (f"El estanque '{nombre}' tiene {lotes_con_datos} lote(s) con datos registrados.\n"
                       f"No se puede eliminar un estanque con historial de producción.")
    return True, nombre


def eliminar_estanque_db(id_tanque):
    """Elimina el estanque físico. Solo llamar tras verificar puede_eliminar_estanque_db."""
    conn = get_connection()
    cursor = conn.cursor()
    # Borrar movimientos huérfanos (sin lote real) si los hubiera
    cursor.execute("DELETE FROM historial_movimientos WHERE id_tanque_destino=? OR id_tanque_origen=?",
                   (id_tanque, id_tanque))
    cursor.execute("DELETE FROM tanques_fisicos WHERE id_tanque=?", (id_tanque,))
    conn.commit()
    invalidar_cache()
    return cursor.rowcount > 0


def diagnosticar_estanques():
    """Muestra en consola el estado real de todos los estanques (para diagnóstico)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""SELECT id_tanque, nombre_identificador, estado_actual,
        fecha_programada_mantenimiento, fecha_fin_mantenimiento
        FROM tanques_fisicos ORDER BY id_tanque""")
    print("\n=== DIAGNÓSTICO DE ESTANQUES ===")
    print(f"{'ID':<4} {'Nombre':<20} {'Estado':<15} {'Prog. Mant.':<20} {'Fin Mant.'}")
    print("-" * 80)
    for row in cursor.fetchall():
        id_t, nombre, estado, f_prog, f_fin = row
        f_prog_str = f_prog[:16] if f_prog else "—"
        f_fin_str = f_fin[:16] if f_fin else "—"
        print(f"{id_t:<4} {nombre:<20} {estado:<15} {f_prog_str:<20} {f_fin_str}")
    print("=" * 80)

def liberar_estanque_atascado(id_tanque):
    """Fuerza la liberación de un estanque atascado en mantenimiento programado."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""UPDATE tanques_fisicos
        SET estado_actual='Disponible',
            fecha_programada_mantenimiento=NULL,
            fecha_fin_mantenimiento=NULL
        WHERE id_tanque=?""", (id_tanque,))
    conn.commit()
    invalidar_cache()
    return cursor.rowcount > 0

def liberar_todos_estanques_atascados():
    """Libera todos los estanques que estén en un estado inconsistente."""
    conn = get_connection()
    cursor = conn.cursor()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # Limpiar programaciones con fecha pasada
    cursor.execute("""UPDATE tanques_fisicos
        SET estado_actual='Disponible', fecha_programada_mantenimiento=NULL
        WHERE fecha_programada_mantenimiento IS NOT NULL
        AND fecha_programada_mantenimiento <= ?
        AND estado_actual='Mantenimiento'""", (ahora,))
    liberados = cursor.rowcount
    if liberados > 0:
        conn.commit()
        invalidar_cache()
    return liberados

def obtener_datos_lote_por_tanque(id_tanque):
    """Retorna datos completos del lote activo de un tanque."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT lp.id_lote, lp.cantidad_actual, lp.etapa_actual,
                   oci.no_lote_proveedor, hm.gramaje_inicial, lp.fecha_inicio_lote,
                   lp.id_orden_origen, lp.id_lote_padre, lp.status
            FROM lotes_produccion lp
            JOIN orden_compra_inicial oci ON lp.id_orden_origen = oci.id_orden
            JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
            WHERE hm.id_tanque_destino = ? AND lp.status = 'Activo'
            ORDER BY hm.fecha_movimiento DESC LIMIT 1
        """, (id_tanque,))
        r = cursor.fetchone()
    
        if r:
            return {"id_lote": r[0], "cantidad_actual": r[1], "etapa_actual": r[2],
                    "no_lote": r[3], "no_lote_proveedor": r[3],  # alias for compatibility
                    "gramaje": r[4], "gramaje_inicial": r[4], "gramaje_actual": r[4],
                    "etapa": r[2],   # alias for compatibility
                    "fecha_inicio": r[5].split(" ")[0] if r[5] else "—",
                    "id_orden": r[6], "id_lote_padre": r[7], "status": r[8]}
        return None
    except Exception as e:
        print(f"Error obteniendo lote: {e}")
        return None

def registrar_movimiento_completo_db(id_lote_origen, id_tanque_origen,
                                      sublotes, modo, horas_mant, observaciones=""):
    """
    Registra un movimiento completo (traslado/división/cambio etapa).
    sublotes = lista de dicts: {id_tanque_destino, cantidad, gramaje, etapa, observaciones}
    modo = 'etapa' | 'traslado' | 'division'
    Retorna True/error string.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Obtener datos del lote origen
        cursor.execute("SELECT id_orden_origen, cantidad_actual FROM lotes_produccion WHERE id_lote=?",
                       (id_lote_origen,))
        lote_row = cursor.fetchone()
        id_orden = lote_row[0]
        cant_origen = lote_row[1]

        total_sublotes = sum(s["cantidad"] for s in sublotes)
        mortalidad = cant_origen - total_sublotes

        if modo == "etapa":
            # Solo actualiza el lote en el mismo estanque
            s = sublotes[0]
            cursor.execute("""UPDATE lotes_produccion
                SET etapa_actual=?, cantidad_actual=?, status='Activo'
                WHERE id_lote=?""", (s["etapa"], s["cantidad"], id_lote_origen))
            cursor.execute("""INSERT INTO historial_movimientos
                (id_lote, id_tanque_origen, id_tanque_destino, cantidad_asignada,
                 gramaje_inicial, gramaje_final, observaciones)
                VALUES (?,?,?,?,?,?,?)""",
                (id_lote_origen, id_tanque_origen, id_tanque_origen,
                 s["cantidad"], s["gramaje"], s["gramaje"],
                 f"Cambio etapa → {s['etapa']}. {observaciones}"))

        elif modo == "traslado":
            s = sublotes[0]
            # Cerrar lote origen
            cursor.execute("UPDATE lotes_produccion SET status='Movido' WHERE id_lote=?",
                           (id_lote_origen,))
            # Crear nuevo lote en destino
            cursor.execute("""INSERT INTO lotes_produccion
                (id_orden_origen, id_lote_padre, cantidad_actual, etapa_actual, status)
                VALUES (?,?,?,?,'Activo')""",
                (id_orden, id_lote_origen, s["cantidad"], s["etapa"]))
            nuevo_lote = cursor.lastrowid
            cursor.execute("""INSERT INTO historial_movimientos
                (id_lote, id_tanque_origen, id_tanque_destino, cantidad_asignada,
                 gramaje_inicial, gramaje_final, observaciones)
                VALUES (?,?,?,?,?,?,?)""",
                (nuevo_lote, id_tanque_origen, s["id_tanque_destino"],
                 s["cantidad"], s["gramaje"], s["gramaje"],
                 f"Traslado completo. {observaciones}"))
            # Actualizar estanques
            cursor.execute("UPDATE tanques_fisicos SET estado_actual='Ocupado' WHERE id_tanque=?",
                           (s["id_tanque_destino"],))

        elif modo == "division":
            # Cerrar lote origen
            cursor.execute("UPDATE lotes_produccion SET status='Dividido' WHERE id_lote=?",
                           (id_lote_origen,))
            for s in sublotes:
                cursor.execute("""INSERT INTO lotes_produccion
                    (id_orden_origen, id_lote_padre, cantidad_actual, etapa_actual, status)
                    VALUES (?,?,?,?,'Activo')""",
                    (id_orden, id_lote_origen, s["cantidad"], s["etapa"]))
                nuevo_lote = cursor.lastrowid
                cursor.execute("""INSERT INTO historial_movimientos
                    (id_lote, id_tanque_origen, id_tanque_destino, cantidad_asignada,
                     gramaje_inicial, gramaje_final, observaciones)
                    VALUES (?,?,?,?,?,?,?)""",
                    (nuevo_lote, id_tanque_origen, s["id_tanque_destino"],
                     s["cantidad"], s["gramaje"], s["gramaje"],
                     s.get("observaciones", "") or observaciones))
                cursor.execute("UPDATE tanques_fisicos SET estado_actual='Ocupado' WHERE id_tanque=?",
                               (s["id_tanque_destino"],))

        # Poner estanque origen en Mantenimiento (traslado y división)
        if modo in ("traslado", "division"):
            from datetime import timedelta
            fin = (datetime.now() + timedelta(hours=horas_mant)).strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""UPDATE tanques_fisicos
                SET estado_actual='Mantenimiento', fecha_fin_mantenimiento=?
                WHERE id_tanque=?""", (fin, id_tanque_origen))
            # ── Pintar estanques destino con el color de la cosecha ──────
            _color_mov = obtener_color_orden(id_orden)
            for s in sublotes:
                cursor.execute(
                    "UPDATE tanques_fisicos SET color_lote=? WHERE id_tanque=? AND COALESCE(tipo_estanque,'Normal')='Normal'",
                    (_color_mov, s["id_tanque_destino"]))
            # Quitar color del origen si ya no tiene lotes activos (lo hará despintar_estanque después del commit)

        # Registrar mortalidad como incidencia si hubo bajas
        if mortalidad > 0:
            cursor.execute("""INSERT INTO incidencias
                (id_lote, fecha_reporte, tipo, descripcion,
                 cantidad_bajas, accion_a_realizar, status, nivel_alerta)
                VALUES (?,?,?,?,?,?,?,?)""",
                (id_lote_origen, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "Mortalidad",
                 f"Mortalidad por manejo durante {modo}. Bajas: {mortalidad} peces.",
                 mortalidad, "Registrada automáticamente", "Resuelta", "Normal"))
            # Descuenta del lote origen si es cambio de etapa
            if modo == "etapa":
                cursor.execute("UPDATE lotes_produccion SET cantidad_actual=? WHERE id_lote=?",
                               (total_sublotes, id_lote_origen))

        conn.commit()
        invalidar_cache()
    
        return True
    except Exception as e:
        import traceback
        traceback.print_exc()
        return str(e)

def registrar_incidencia_db(id_lote, tipo, descripcion, accion, responsable="",
                             cantidad_bajas=0, medicamento="", dosis="",
                             duracion="", nivel_alerta="Normal"):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""INSERT INTO incidencias
            (id_lote, tipo, descripcion, accion_a_realizar, responsable,
             cantidad_bajas, medicamento, dosis, duracion, nivel_alerta, status)
            VALUES (?,?,?,?,?,?,?,?,?,?,'Abierto')""",
            (id_lote, tipo, descripcion, accion, responsable,
             cantidad_bajas, medicamento, dosis, duracion, nivel_alerta))
        if cantidad_bajas > 0:
            cursor.execute("""UPDATE lotes_produccion
                SET cantidad_actual = MAX(0, cantidad_actual - ?)
                WHERE id_lote=?""", (cantidad_bajas, id_lote))
        conn.commit()
        invalidar_cache()
        return True
    except Exception as e:
        import traceback; traceback.print_exc()
        return False

def obtener_incidencias_lote(id_lote):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""SELECT id_incidencia, tipo, descripcion, accion_a_realizar,
            responsable, cantidad_bajas, medicamento, dosis, duracion,
            nivel_alerta, status, fecha_reporte
            FROM incidencias WHERE id_lote=?
            ORDER BY fecha_reporte DESC""", (id_lote,))
        rows = cursor.fetchall()
    
        return [{"id": r[0], "tipo": r[1] or "—", "descripcion": r[2] or "—",
                 "accion": r[3] or "—", "responsable": r[4] or "—",
                 "bajas": r[5] or 0, "medicamento": r[6] or "—",
                 "dosis": r[7] or "—", "duracion": r[8] or "—",
                 "nivel": r[9] or "Normal", "status": r[10] or "Abierto",
                 "fecha": r[11].split(" ")[0] if r[11] else "—"} for r in rows]
    except Exception as e:
        print(f"Error incidencias: {e}")
        return []

def obtener_arbol_lote(id_lote_raiz):
    """
    Construye el árbol de sublotes a partir de un lote raíz.
    FIX: trae TODOS los datos en una sola query y construye el árbol
    en Python, evitando el crash por cursor compartido en recursión.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 1. Traer todos los lotes del árbol en una sola query
        cursor.execute("""
            WITH RECURSIVE arbol(id_lote) AS (
                SELECT ? 
                UNION ALL
                SELECT lp.id_lote FROM lotes_produccion lp
                JOIN arbol a ON lp.id_lote_padre = a.id_lote
            )
            SELECT lp.id_lote, lp.cantidad_actual, lp.etapa_actual,
                   lp.status, lp.fecha_inicio_lote, lp.id_lote_padre,
                   hm.gramaje_inicial, hm.gramaje_final,
                   tf.nombre_identificador, tf.id_tanque, tf.estado_actual
            FROM arbol a
            JOIN lotes_produccion lp ON lp.id_lote = a.id_lote
            LEFT JOIN (
                SELECT id_lote, gramaje_inicial, gramaje_final, id_tanque_destino,
                       ROW_NUMBER() OVER (PARTITION BY id_lote ORDER BY fecha_movimiento DESC) rn
                FROM historial_movimientos
            ) hm ON hm.id_lote = lp.id_lote AND hm.rn = 1
            LEFT JOIN tanques_fisicos tf ON tf.id_tanque = hm.id_tanque_destino
        """, (id_lote_raiz,))
        rows = cursor.fetchall()

        # 2. Fallback si SQLite no soporta CTE recursivo (versión antigua)
        if not rows:
            cursor.execute("""
                SELECT lp.id_lote, lp.cantidad_actual, lp.etapa_actual,
                       lp.status, lp.fecha_inicio_lote, lp.id_lote_padre,
                       hm.gramaje_inicial, hm.gramaje_final,
                       tf.nombre_identificador, tf.id_tanque, tf.estado_actual
                FROM lotes_produccion lp
                LEFT JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
                LEFT JOIN tanques_fisicos tf ON tf.id_tanque = hm.id_tanque_destino
                WHERE lp.id_lote = ?
                ORDER BY hm.fecha_movimiento DESC LIMIT 1
            """, (id_lote_raiz,))
            rows = cursor.fetchall()

    

        if not rows:
            return None

        # 3. Construir árbol en Python (sin más llamadas a BD)
        nodos = {}
        for r in rows:
            id_lote = r[0]
            if id_lote not in nodos:
                nodos[id_lote] = {
                    "id_lote": r[0], "cantidad": r[1] or 0,
                    "etapa": r[2] or "—", "status": r[3] or "—",
                    "fecha": r[4].split(" ")[0] if r[4] else "—",
                    "id_padre": r[5],
                    "gramaje": r[6] or r[7] or 0,
                    "nombre_tanque": r[8] or "—",
                    "id_tanque": r[9],
                    "estado_tanque": r[10] or "—",
                    "hijos": []
                }

        # Enlazar padres e hijos
        raiz = None
        for id_lote, nodo in nodos.items():
            padre_id = nodo["id_padre"]
            if padre_id and padre_id in nodos:
                nodos[padre_id]["hijos"].append(nodo)
            else:
                raiz = nodo

        return raiz or nodos.get(id_lote_raiz)

    except Exception as e:
        print(f"Error árbol: {e}")
        import traceback; traceback.print_exc()
        return None

def obtener_lote_raiz(id_lote):
    """Sube por la cadena de padres hasta encontrar el lote raíz."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        actual = id_lote
        while True:
            cursor.execute("SELECT id_lote_padre FROM lotes_produccion WHERE id_lote=?", (actual,))
            r = cursor.fetchone()
            if not r or r[0] is None:
                break
            actual = r[0]
    
        return actual
    except Exception:
        return id_lote


def obtener_estanques_cosecha_disponibles():
    """
    Retorna lista de (id_tanque, nombre, capacidad_m3, tipo_estanque, cantidad_actual)
    para estanques de tipo Cosecha o CosechaMaxima que NO estén en Mantenimiento.
    """
    conn = get_connection()
    cursor = conn.cursor()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""UPDATE tanques_fisicos
        SET estado_actual='Disponible', fecha_programada_mantenimiento=NULL
        WHERE fecha_programada_mantenimiento IS NOT NULL
        AND fecha_programada_mantenimiento <= ?
        AND estado_actual='Mantenimiento'""", (ahora,))
    if cursor.rowcount > 0:
        conn.commit()
    cursor.execute("""
        SELECT
            tf.id_tanque,
            tf.nombre_identificador,
            tf.capacidad_m3,
            tf.tipo_estanque,
            COALESCE((
                SELECT SUM(lp.cantidad_actual)
                FROM lotes_produccion lp
                JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
                WHERE hm.id_tanque_destino = tf.id_tanque
                  AND lp.status = 'Activo'
            ), 0) AS cantidad_actual
        FROM tanques_fisicos tf
        WHERE tf.tipo_estanque IN ('Cosecha', 'CosechaMaxima')
          AND tf.estado_actual != 'Mantenimiento'
          AND (tf.fecha_programada_mantenimiento IS NULL
               OR tf.fecha_programada_mantenimiento <= ?)
        ORDER BY
            CASE tf.tipo_estanque
                WHEN 'Cosecha'       THEN 0
                WHEN 'CosechaMaxima' THEN 1
                ELSE 2 END,
            tf.nombre_identificador
    """, (ahora,))
    return cursor.fetchall()


def registrar_traslado_parcial_cosecha_db(id_lote_origen, id_tanque_origen,
                                           id_tanque_destino, cantidad,
                                           gramaje, observaciones=""):
    """
    Traslado PARCIAL desde un estanque normal a uno de cosecha.
    - Origen: sigue Activo/Ocupado, cantidad reducida.
    - Destino: recibe la cantidad (suma a lote existente o crea uno nuevo).
    - NO genera mortalidad ni mantenimiento en origen.
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""SELECT id_orden_origen, cantidad_actual, etapa_actual
            FROM lotes_produccion WHERE id_lote=?""", (id_lote_origen,))
        row = cursor.fetchone()
        if not row:
            return "Lote origen no encontrado."
        id_orden, cant_origen, etapa_origen = row

        if cantidad <= 0 or cantidad > cant_origen:
            return f"Cantidad inválida: debe ser entre 1 y {cant_origen}."

        # Descontar del lote origen
        nueva_cant_origen = cant_origen - cantidad
        cursor.execute("""UPDATE lotes_produccion
            SET cantidad_actual = ?
            WHERE id_lote = ?""", (nueva_cant_origen, id_lote_origen))

        if nueva_cant_origen == 0:
            cursor.execute("UPDATE lotes_produccion SET status='Movido' WHERE id_lote=?",
                           (id_lote_origen,))
            cursor.execute("""
                SELECT COUNT(*) FROM lotes_produccion lp
                JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
                WHERE hm.id_tanque_destino = ? AND lp.status = 'Activo'
            """, (id_tanque_origen,))
            otros_activos = cursor.fetchone()[0]
            if otros_activos == 0:
                cursor.execute("UPDATE tanques_fisicos SET estado_actual='Disponible' WHERE id_tanque=?",
                               (id_tanque_origen,))

        # ¿Ya existe un lote activo de la misma orden en el destino?
        cursor.execute("""
            SELECT lp.id_lote FROM lotes_produccion lp
            JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
            WHERE hm.id_tanque_destino = ?
              AND lp.id_orden_origen = ?
              AND lp.status = 'Activo'
            ORDER BY lp.fecha_inicio_lote DESC LIMIT 1
        """, (id_tanque_destino, id_orden))
        lote_dest_row = cursor.fetchone()

        if lote_dest_row:
            id_lote_destino = lote_dest_row[0]
            cursor.execute("""UPDATE lotes_produccion
                SET cantidad_actual = cantidad_actual + ?
                WHERE id_lote = ?""", (cantidad, id_lote_destino))
        else:
            cursor.execute("""INSERT INTO lotes_produccion
                (id_orden_origen, id_lote_padre, cantidad_actual, etapa_actual, status)
                VALUES (?, ?, ?, ?, 'Activo')""",
                (id_orden, id_lote_origen, cantidad, etapa_origen))
            id_lote_destino = cursor.lastrowid

        obs_final = f"Traslado parcial a cosecha. {observaciones}".strip()
        cursor.execute("""INSERT INTO historial_movimientos
            (id_lote, id_tanque_origen, id_tanque_destino, cantidad_asignada,
             gramaje_inicial, gramaje_final, observaciones)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (id_lote_destino, id_tanque_origen, id_tanque_destino,
             cantidad, gramaje, gramaje, obs_final))

        cursor.execute("UPDATE tanques_fisicos SET estado_actual='Ocupado' WHERE id_tanque=?",
                       (id_tanque_destino,))

        conn.commit()
        invalidar_cache()
        return True

    except Exception as e:
        import traceback
        traceback.print_exc()
        return str(e)


def obtener_cantidad_actual_tanque_cosecha(id_tanque):
    """Retorna la cantidad total de alevines activos en un estanque de cosecha."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COALESCE(SUM(lp.cantidad_actual), 0)
            FROM lotes_produccion lp
            JOIN historial_movimientos hm ON hm.id_lote = lp.id_lote
            WHERE hm.id_tanque_destino = ? AND lp.status = 'Activo'
        """, (id_tanque,))
        row = cursor.fetchone()
        return row[0] if row else 0
    except Exception:
        return 0


# ============================================
# HELPERS DE UI CORPORATIVA
# ============================================
def crear_separador_dorado(parent, width=None):
    kwargs = {"master": parent, "fg_color": COLOR_ACENTO_DORADO, "height": 2, "corner_radius": 0}
    if width:
        kwargs["width"] = width
    return ctk.CTkFrame(**kwargs)

def crear_label_seccion(parent, texto):
    return ctk.CTkLabel(
        parent,
        text=texto.upper(),
        font=cargar_fuente("Montserrat", 9, "bold"),
        text_color=COLOR_ACENTO_DORADO,
    )

def crear_entry_corporativo(parent, placeholder, width=340, show=None):
    kwargs = dict(
        master=parent,
        placeholder_text=placeholder,
        width=width,
        height=40,
        border_width=1,
        border_color=COLOR_BORDE,
        fg_color="#F8FAFC",
        text_color=COLOR_TEXTO_PRIMARIO,
        placeholder_text_color="#A0AEC0",
        corner_radius=6,
        font=cargar_fuente("Montserrat", 11),
    )
    if show:
        kwargs["show"] = show
    return ctk.CTkEntry(**kwargs)

def crear_boton_primario(parent, texto, comando, width=160, height=42):
    return ctk.CTkButton(
        parent, text=texto, command=comando,
        width=width, height=height,
        fg_color=COLOR_NAVY_MEDIO,
        hover_color=COLOR_NAVY_CLARO,
        text_color="white",
        font=cargar_fuente("Montserrat", 12, "bold"),
        corner_radius=6,
        border_width=0,
    )

def crear_boton_secundario(parent, texto, comando, width=130, height=42):
    return ctk.CTkButton(
        parent, text=texto, command=comando,
        width=width, height=height,
        fg_color="#E8EEF5",
        hover_color="#D0DCE8",
        text_color=COLOR_NAVY_MEDIO,
        font=cargar_fuente("Montserrat", 12),
        corner_radius=6,
        border_width=1,
        border_color=COLOR_BORDE,
    )

def _construir_header_modal(ventana, titulo):
    """Header navy + línea dorada reutilizable para todos los modales."""
    header = ctk.CTkFrame(ventana, fg_color=COLOR_BG_HEADER, height=56, corner_radius=0)
    header.pack(fill="x")
    header.pack_propagate(False)
    ctk.CTkLabel(
        header, text=titulo,
        font=cargar_fuente("Montserrat", 13, "bold"),
        text_color="white",
    ).pack(side="left", padx=20, pady=16)
    ctk.CTkFrame(ventana, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

def _divisor(parent):
    ctk.CTkFrame(parent, fg_color=COLOR_BORDE, height=1, corner_radius=0).pack(fill="x", pady=14)

def _seccion(parent, texto):
    ctk.CTkLabel(
        parent, text=texto,
        font=cargar_fuente("Montserrat", 13, "bold"),
        text_color=COLOR_NAVY_MEDIO,
    ).pack(anchor="w", pady=(4, 2))

# ============================================
# VENTANA PRINCIPAL
# ============================================
class VentanaPrincipal(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Gestión Acuícola")
        self.geometry("1360x800")
        self.minsize(1280, 720)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        self.fondo_image = None
        self.icono_image = None
        self.cargar_imagenes()
        init_db_completo()
        self.mostrar_pantalla_inicial()

    def cargar_imagenes(self):
        try:
            fondo_img = Image.open(get_assets_path("fondo.jpg"))
            self.fondo_image = ctk.CTkImage(light_image=fondo_img, dark_image=fondo_img, size=(1280, 750))
        except Exception as e:
            print(f"Error cargando fondo: {e}")
        try:
            icono_img = Image.open(get_assets_path("alevin.png"))
            self.icono_image = ctk.CTkImage(light_image=icono_img, dark_image=icono_img, size=(36, 36))
        except Exception as e:
            print(f"Error cargando ícono: {e}")

    def mostrar_pantalla_inicial(self):
        verificar_mantenimientos_vencidos()
        liberados = liberar_todos_estanques_atascados()
        activados = verificar_programaciones_pendientes()
        if activados > 0:
            messagebox.showinfo("Mantenimiento activado",
                f"{activados} estanque(s) entraron en mantenimiento automáticamente.")
        cantidad = contar_estanques()
        # Limpiar con after para no bloquear el hilo de UI
        self.after(0, lambda: self._refrescar_pantalla(cantidad))
        # Programar chequeo periódico cada 60 segundos
        self._programar_chequeo_periodico()

    def _programar_chequeo_periodico(self):
        """Revisa cada 60 segundos si hay programaciones que activar."""
        def _chequear():
            activados = verificar_programaciones_pendientes()
            if activados > 0:
                messagebox.showinfo("Mantenimiento activado",
                    f"{activados} estanque(s) entraron en mantenimiento automáticamente.")
                self.mostrar_pantalla_inicial()
            else:
                self.after(60000, _chequear)
        self.after(60000, _chequear)

    def _refrescar_pantalla(self, cantidad):
        for widget in self.winfo_children():
            widget.destroy()
        if cantidad == 0:
            self.title("Gestión Acuícola — Sin estanques")
            self.crear_pantalla_sin_estanques()
        else:
            self.title(f"Gestión Acuícola — {cantidad} estanque(s)")
            self.crear_pantalla_con_tarjetas()

    def _construir_header(self, parent):
        header = ctk.CTkFrame(parent, fg_color=COLOR_BG_HEADER, height=64, corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        left_frame = ctk.CTkFrame(header, fg_color="transparent")
        left_frame.pack(side="left", padx=20, fill="y")
        if self.icono_image:
            ctk.CTkLabel(left_frame, image=self.icono_image, text="", fg_color="transparent").pack(side="left", padx=(0, 10), pady=14)
        ctk.CTkLabel(left_frame, text="ACUÍCOLA", font=cargar_fuente("Montserrat", 18, "bold"), text_color="white").pack(side="left", pady=14)
        ctk.CTkLabel(left_frame, text="  |  GESTIÓN DE ESTANQUES", font=cargar_fuente("Montserrat", 11), text_color=COLOR_ACENTO_DORADO).pack(side="left", pady=14)

        right_frame = ctk.CTkFrame(header, fg_color="transparent")
        right_frame.pack(side="right", padx=24, fill="y")
        ctk.CTkButton(
            right_frame, text="+ Agregar Estanque",
            command=self.abrir_formulario_agregar,
            height=36, width=180,
            font=cargar_fuente("Montserrat", 11, "bold"),
            fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
            border_width=1, border_color=COLOR_ACENTO_DORADO,
            corner_radius=6, text_color="white",
        ).pack(side="right", pady=14)

        ctk.CTkFrame(parent, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

    def crear_pantalla_sin_estanques(self):
        outer = ctk.CTkFrame(self, fg_color=COLOR_BG_PRINCIPAL, corner_radius=0)
        outer.place(x=0, y=0, relwidth=1, relheight=1)
        self._construir_header(outer)

        centro = ctk.CTkFrame(outer, fg_color="transparent")
        centro.pack(expand=True, fill="both")

        card = ctk.CTkFrame(centro, fg_color=COLOR_BG_TARJETA, corner_radius=12,
                            border_width=1, border_color=COLOR_BORDE, width=460, height=260)
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        ctk.CTkLabel(card, text="⬡", font=cargar_fuente("Montserrat", 52), text_color=COLOR_BORDE).pack(pady=(36, 0))
        ctk.CTkLabel(card, text="No hay estanques registrados", font=cargar_fuente("Montserrat", 16, "bold"), text_color=COLOR_TEXTO_PRIMARIO).pack(pady=(12, 4))
        ctk.CTkLabel(card, text="Agrega tu primer estanque para comenzar", font=cargar_fuente("Montserrat", 11), text_color=COLOR_TEXTO_SECUNDARIO).pack()
        crear_boton_primario(card, "+ Agregar Estanque", self.abrir_formulario_agregar, width=200, height=38).pack(pady=24)

    def crear_pantalla_con_tarjetas(self):
        import tkinter as tk
        outer = ctk.CTkFrame(self, fg_color=COLOR_BG_PRINCIPAL, corner_radius=0)
        outer.place(x=0, y=0, relwidth=1, relheight=1)
        self._construir_header(outer)

        # Obtener estanques UNA sola vez
        estanques = obtener_estanques()
        self._construir_barra_resumen(outer, estanques)

        # ── Canvas + Scrollbar manual (evita bugs de CTkScrollableFrame con place()) ──
        contenedor = ctk.CTkFrame(outer, fg_color=COLOR_BG_PRINCIPAL)
        contenedor.pack(fill="both", expand=True, padx=0, pady=0)

        canvas = tk.Canvas(contenedor, bg="#F0F4F8", highlightthickness=0, bd=0)
        scrollbar = ctk.CTkScrollbar(contenedor, orientation="vertical",
                                     command=canvas.yview,
                                     button_color=COLOR_BORDE,
                                     button_hover_color=COLOR_NAVY_MEDIO)
        scrollbar.pack(side="right", fill="y", padx=(0,4), pady=8)
        canvas.pack(side="left", fill="both", expand=True, padx=(32,0), pady=16)
        canvas.configure(yscrollcommand=scrollbar.set)

        # Frame interno donde van las tarjetas
        grid_frame = ctk.CTkFrame(canvas, fg_color=COLOR_BG_PRINCIPAL)
        canvas_window = canvas.create_window((0, 0), window=grid_frame, anchor="nw")

        # Ajustar el scroll region cuando cambia el tamaño del grid
        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)

        def cerrar_popups_abiertos():
            """Cierra cualquier menú popup abierto en las tarjetas."""
            for widget in grid_frame.winfo_children():
                if hasattr(widget, '_popup_menu') and widget._popup_menu:
                    try:
                        widget._popup_menu.destroy()
                    except Exception:
                        pass
                    widget._popup_menu = None
                    widget.menu_abierto = False

        grid_frame.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", on_canvas_configure)
        # Cerrar menús al scrollear con cualquier método
        canvas.bind("<MouseWheel>", lambda e: cerrar_popups_abiertos())
        canvas.bind("<Button-4>",   lambda e: cerrar_popups_abiertos())
        canvas.bind("<Button-5>",   lambda e: cerrar_popups_abiertos())

        # Scroll con rueda del mouse — solo en el canvas principal
        # IMPORTANTE: usamos bind() local en lugar de bind_all()
        # para que las ventanas emergentes (Toplevel) no hereden el evento
        def on_mousewheel(event):
            cerrar_popups_abiertos()
            if event.delta:                      # Windows / Mac
                canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            elif event.num == 4:                 # Linux scroll up
                canvas.yview_scroll(-1, "units")
            elif event.num == 5:                 # Linux scroll down
                canvas.yview_scroll(1, "units")

        def _bind_scroll(widget):
            """Aplica el binding de scroll a un widget y todos sus hijos."""
            widget.bind("<MouseWheel>", on_mousewheel, add="+")
            widget.bind("<Button-4>",   on_mousewheel, add="+")
            widget.bind("<Button-5>",   on_mousewheel, add="+")

        # Bindear canvas y grid_frame
        _bind_scroll(canvas)
        _bind_scroll(grid_frame)

        # Bindear también cada tarjeta cuando se agregue al grid
        # usando un observer sobre grid_frame
        def _on_child_added(event):
            try:
                _bind_scroll(event.widget)
                # Bindear hijos del hijo (labels, botones dentro de la tarjeta)
                for child in event.widget.winfo_children():
                    _bind_scroll(child)
                    for grandchild in child.winfo_children():
                        _bind_scroll(grandchild)
            except Exception:
                pass

        grid_frame.bind("<Map>", _on_child_added, add="+")

        # Fijar 4 columnas con ancho uniforme
        for col in range(4):
            grid_frame.columnconfigure(col, weight=1, minsize=268)

        # ── Tarjetas de alevines pendientes (primero en el grid) ──────────
        pendientes = obtener_ordenes_con_pendientes()
        hay_disponibles = len(obtener_estanques_disponibles()) > 0
        slot = 0
        for orden in pendientes:
            tarjeta = TarjetaPendiente(
                grid_frame,
                orden=orden,
                hay_disponibles=hay_disponibles,
                ventana_principal=self,
            )
            tarjeta.grid(row=slot // 4, column=slot % 4, padx=12, pady=12, sticky="n")
            _bind_scroll(tarjeta)
            for w in tarjeta.winfo_children():
                _bind_scroll(w)
                for ww in w.winfo_children():
                    _bind_scroll(ww)
            slot += 1

        # ── Tarjetas normales de estanques ────────────────────────────────
        for estanque in estanques:
            id_tanque, nombre, capacidad, estado, ubicacion, fecha_prog, color_lote, tipo_est = estanque
            tarjeta = TarjetaEstanque(
                grid_frame,
                id_tanque=id_tanque, nombre=nombre, capacidad=capacidad,
                estado=estado, ubicacion=ubicacion,
                icono=self.icono_image, ventana_principal=self,
                fecha_programada=fecha_prog,
                color_lote=color_lote or None,
                tipo_estanque=tipo_est or "Normal",
            )
            tarjeta.grid(row=slot // 4, column=slot % 4, padx=12, pady=12, sticky="n")
            # Propagar scroll a la tarjeta y todos sus hijos
            _bind_scroll(tarjeta)
            for w in tarjeta.winfo_children():
                _bind_scroll(w)
                for ww in w.winfo_children():
                    _bind_scroll(ww)
            slot += 1

    def _construir_barra_resumen(self, parent, estanques):
        total        = len(estanques)
        disponibles  = sum(1 for e in estanques if e[3] == "Disponible")
        ocupados     = sum(1 for e in estanques if e[3] == "Ocupado")
        mantenimiento = total - disponibles - ocupados

        banda = ctk.CTkFrame(parent, fg_color="#E8EEF5", height=52, corner_radius=0)
        banda.pack(fill="x")
        banda.pack_propagate(False)

        inner = ctk.CTkFrame(banda, fg_color="transparent")
        inner.pack(side="left", padx=32, fill="y")

        for label, valor, color in [
            ("Total estanques", str(total),        COLOR_NAVY_MEDIO),
            ("Disponibles",     str(disponibles),  COLOR_DISPONIBLE),
            ("Ocupados",        str(ocupados),     COLOR_OCUPADO),
            ("Mantenimiento",   str(mantenimiento),COLOR_MANTENIMIENTO),
        ]:
            bloque = ctk.CTkFrame(inner, fg_color="transparent")
            bloque.pack(side="left", padx=18, pady=6, fill="y")
            ctk.CTkLabel(bloque, text=valor, font=cargar_fuente("Montserrat", 18, "bold"), text_color=color).pack()
            ctk.CTkLabel(bloque, text=label, font=cargar_fuente("Montserrat", 9), text_color=COLOR_TEXTO_SECUNDARIO).pack()

    def abrir_formulario_agregar(self):
        self._pausar_scroll_global()
        self.formulario = FormularioAgregarEstanque(self)
        self.wait_window(self.formulario)
        self._reanudar_scroll_global()
        self.mostrar_pantalla_inicial()

    def abrir_modal_asignar_alevines(self, id_tanque, nombre_tanque):
        self._pausar_scroll_global()
        modal = ModalAsignarAlevines(self, id_tanque, nombre_tanque)
        self.wait_window(modal)
        self._reanudar_scroll_global()
        if modal.exitosa:
            self.mostrar_pantalla_inicial()

    def _pausar_scroll_global(self):
        """Desactiva el scroll del canvas mientras hay un modal abierto."""
        try:
            if hasattr(self, '_canvas_scroll'):
                c = self._canvas_scroll
                c.unbind("<MouseWheel>")
                c.unbind("<Button-4>")
                c.unbind("<Button-5>")
        except Exception:
            pass

    def _reanudar_scroll_global(self):
        """Reactiva el scroll en el canvas principal después de cerrar un modal."""
        try:
            if hasattr(self, '_canvas_scroll') and hasattr(self, '_global_wheel_fn'):
                c = self._canvas_scroll
                fn = self._global_wheel_fn
                c.bind("<MouseWheel>", fn)
                c.bind("<Button-4>",   fn)
                c.bind("<Button-5>",   fn)
        except Exception:
            pass

    def abrir_distribucion_pendiente(self, orden):
        """Retoma la distribución de una orden con alevines pendientes."""
        disponibles = obtener_estanques_disponibles()
        if not disponibles:
            self.abrir_formulario_agregar()
            return
        self._pausar_scroll_global()
        modal = ModalDistribuirRestantes(
            self,
            restantes=orden["pendiente"],
            id_orden=orden["id_orden"],
            no_lote_proveedor=orden["no_lote"],
            nombre_proveedor=orden["proveedor"],
            gramaje=self._obtener_gramaje_orden(orden["id_orden"]),
            etapa=self._obtener_etapa_orden(orden["id_orden"]),
            tanques_ya_usados=[],
            tanques_asignados=[],
        )
        self.wait_window(modal)
        self._reanudar_scroll_global()
        if getattr(modal, "_hubo_cambios", False):
            self.mostrar_pantalla_inicial()

    def _obtener_gramaje_orden(self, id_orden):
        """Obtiene el gramaje inicial del primer movimiento de la orden."""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT hm.gramaje_inicial
                FROM historial_movimientos hm
                JOIN lotes_produccion lp ON hm.id_lote = lp.id_lote
                WHERE lp.id_orden_origen = ?
                ORDER BY hm.fecha_movimiento ASC LIMIT 1
            """, (id_orden,))
            row = cursor.fetchone()
        
            return row[0] if row else 0.0
        except Exception:
            return 0.0

    def _obtener_etapa_orden(self, id_orden):
        """Obtiene la etapa del primer lote de la orden."""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT etapa_actual FROM lotes_produccion
                WHERE id_orden_origen = ?
                ORDER BY fecha_inicio_lote ASC LIMIT 1
            """, (id_orden,))
            row = cursor.fetchone()
        
            return row[0] if row else "Alevinaje"
        except Exception:
            return "Alevinaje"


# ============================================
# MODAL ASIGNAR ALEVINES — PASO 1
# ============================================
class ModalAsignarAlevines(ctk.CTkToplevel):
    """
    Captura la compra completa + la primera asignación.
    Tras guardar, si quedan alevines lanza ModalDistribuirRestantes.
    """
    def __init__(self, parent, id_tanque, nombre_tanque):
        super().__init__(parent)
        self.id_tanque     = id_tanque
        self.nombre_tanque = nombre_tanque
        self.parent        = parent
        self.exitosa       = False
        self.title(f"Asignar Alevines — {nombre_tanque}")
        self.geometry("560x720")
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        self.transient(parent)
        self.grab_set()
        self.crear_interfaz()
        self.cargar_proveedores()

    # ------------------------------------------------------------------
    def crear_interfaz(self):
        _construir_header_modal(self, f"Asignar Alevines  —  {self.nombre_tanque}")

        self.frame_principal = ctk.CTkScrollableFrame(
            self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO,
        )
        self.frame_principal.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(self.frame_principal, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # ── PROVEEDOR ──────────────────────────────────────────────────
        _seccion(inner, "Datos del Proveedor")

        self.combo_proveedor = ctk.CTkComboBox(
            inner, values=["— Seleccionar —"],
            command=self.verificar_nuevo_proveedor,
            width=340, height=36,
            border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO,
            button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
            dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
            font=cargar_fuente("Montserrat", 11), corner_radius=6,
        )
        self.combo_proveedor.pack(anchor="w", pady=(4, 0))

        crear_label_seccion(inner, "Nombre nuevo proveedor").pack(anchor="w", pady=(12, 2))
        self.entry_nuevo_proveedor = crear_entry_corporativo(inner, "Nombre del nuevo proveedor")
        self.entry_nuevo_proveedor.pack(anchor="w")
        self.entry_nuevo_proveedor.configure(state="disabled")

        for attr, placeholder, label in [
            ("entry_contacto", "Nombre de contacto",   "Contacto"),
            ("entry_telefono", "Teléfono",             "Teléfono"),
            ("entry_email",    "correo@empresa.com",   "Email"),
        ]:
            crear_label_seccion(inner, label).pack(anchor="w", pady=(10, 2))
            e = crear_entry_corporativo(inner, placeholder)
            e.pack(anchor="w")
            e.configure(state="disabled")
            setattr(self, attr, e)

        _divisor(inner)

        # ── COMPRA ─────────────────────────────────────────────────────
        _seccion(inner, "Datos de la Compra")

        for attr, placeholder, label in [
            ("entry_factura",         "Ej. FAC-2024-001",  "No. Factura"),
            ("entry_lote_proveedor",  "Ej. CERT-2024-001", "Certificado de Sanidad"),
            ("entry_fecha_compra",    "YYYY-MM-DD",         "Fecha de Compra"),
            ("entry_cantidad_total",  "Ej. 5000",           "Cantidad Total Comprada"),
            ("entry_costo",           "Ej. 12500.00",       "Costo Total (opcional)"),
        ]:
            crear_label_seccion(inner, label).pack(anchor="w", pady=(10, 2))
            e = crear_entry_corporativo(inner, placeholder)
            e.pack(anchor="w")
            setattr(self, attr, e)

        self.entry_fecha_compra.insert(0, datetime.now().strftime("%Y-%m-%d"))

        _divisor(inner)

        # ── ASIGNACIÓN PRIMER ESTANQUE ──────────────────────────────────
        _seccion(inner, f"Asignación al Estanque — {self.nombre_tanque}")

        for attr, placeholder, label in [
            ("entry_cantidad_estanque", "Ej. 2000",  "Cantidad para este estanque"),
            ("entry_gramaje",           "Ej. 2.50",  "Gramaje Inicial (g)"),
        ]:
            crear_label_seccion(inner, label).pack(anchor="w", pady=(10, 2))
            e = crear_entry_corporativo(inner, placeholder)
            e.pack(anchor="w")
            setattr(self, attr, e)

        crear_label_seccion(inner, "Etapa de Producción").pack(anchor="w", pady=(10, 2))
        self.combo_etapa = ctk.CTkComboBox(
            inner, values=["Alevinaje", "Preengorda", "Engorda", "Cosecha"],
            width=340, height=36,
            border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO,
            button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
            dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
            font=cargar_fuente("Montserrat", 11), corner_radius=6,
        )
        self.combo_etapa.set("Alevinaje")
        self.combo_etapa.pack(anchor="w", pady=(4, 0))

        crear_label_seccion(inner, "Observaciones").pack(anchor="w", pady=(10, 2))
        self.entry_observaciones = crear_entry_corporativo(inner, "Observaciones adicionales")
        self.entry_observaciones.pack(anchor="w")

        # Botones
        frame_botones = ctk.CTkFrame(inner, fg_color="transparent")
        frame_botones.pack(fill="x", pady=24)
        crear_boton_secundario(frame_botones, "Cancelar", self.destroy, width=120).pack(side="right", padx=(8, 0))
        crear_boton_primario(frame_botones, "Asignar Alevines", self.asignar_alevines, width=190).pack(side="right")

    # ------------------------------------------------------------------
    def cargar_proveedores(self):
        proveedores = obtener_proveedores()
        valores = ["— Seleccionar —", "— ➕ Nuevo Proveedor —"]
        valores.extend([p[1] for p in proveedores])
        self.combo_proveedor.configure(values=valores)
        self.combo_proveedor.set("— Seleccionar —")

    def verificar_nuevo_proveedor(self, seleccion):
        es_nuevo = seleccion == "— ➕ Nuevo Proveedor —"
        estado = "normal" if es_nuevo else "disabled"
        for e in [self.entry_nuevo_proveedor, self.entry_contacto, self.entry_telefono, self.entry_email]:
            e.configure(state=estado)
        if not es_nuevo:
            self.entry_nuevo_proveedor.delete(0, "end")

    def validar_campos(self):
        errores = []
        prov = self.combo_proveedor.get()
        if prov == "— Seleccionar —":
            errores.append("Debe seleccionar un proveedor")
        if prov == "— ➕ Nuevo Proveedor —" and not self.entry_nuevo_proveedor.get().strip():
            errores.append("Debe ingresar el nombre del nuevo proveedor")
        if not self.entry_factura.get().strip():
            errores.append("Debe ingresar el número de factura")
        if not self.entry_lote_proveedor.get().strip():
            errores.append("Debe ingresar el Certificado de Sanidad")
        if not self.entry_cantidad_total.get().strip():
            errores.append("Debe ingresar la cantidad total comprada")
        elif not self.entry_cantidad_total.get().isdigit():
            errores.append("La cantidad total debe ser un número")
        if not self.entry_cantidad_estanque.get().strip():
            errores.append("Debe ingresar la cantidad para este estanque")
        elif not self.entry_cantidad_estanque.get().isdigit():
            errores.append("La cantidad debe ser un número")
        else:
            if int(self.entry_cantidad_estanque.get()) > int(self.entry_cantidad_total.get() or 0):
                errores.append("La cantidad del estanque no puede superar el total comprado")
        if not self.entry_gramaje.get().strip():
            errores.append("Debe ingresar el gramaje inicial")
        else:
            try:
                float(self.entry_gramaje.get().replace(",", "."))
            except ValueError:
                errores.append("El gramaje debe ser un número válido")
        return errores

    def asignar_alevines(self):
        errores = self.validar_campos()
        if errores:
            messagebox.showwarning("Campos incompletos",
                "Los siguientes campos tienen errores:\n\n" + "\n".join(f"• {e}" for e in errores))
            return
        # Validar que el estanque no tenga mantenimiento programado
        if not validar_estanque_disponible(self.id_tanque):
            return
        # ── Validar densidad de siembra ──────────────────────────────────
        try:
            _cant_est = int(self.entry_cantidad_estanque.get())
        except ValueError:
            _cant_est = 0
        if _cant_est > 0:
            conn_d = get_connection()
            cur_d  = conn_d.cursor()
            cur_d.execute("SELECT capacidad_m3 FROM tanques_fisicos WHERE id_tanque=?", (self.id_tanque,))
            _row_d = cur_d.fetchone()
            _cap   = _row_d[0] if _row_d else 0
            _nivel, _titulo, _msg, _color, _puede = calcular_densidad(_cant_est, _cap)
            if _nivel == "peligro":
                messagebox.showerror(_titulo, _msg)
                return
            elif _nivel == "advertencia":
                if not messagebox.askyesno(_titulo, _msg):
                    return
        try:
            prov_sel = self.combo_proveedor.get()
            if prov_sel == "— ➕ Nuevo Proveedor —":
                id_proveedor = agregar_proveedor_db(
                    nombre_empresa=self.entry_nuevo_proveedor.get().strip(),
                    contacto=self.entry_contacto.get().strip() or None,
                    telefono=self.entry_telefono.get().strip() or None,
                    email=self.entry_email.get().strip() or None,
                )
            else:
                proveedores = obtener_proveedores()
                match = [p[0] for p in proveedores if p[1] == prov_sel]
                if not match:
                    messagebox.showerror("Error",
                        f"No se encontró el proveedor '{prov_sel}'.\n"
                        f"Verifique que no haya sido eliminado.")
                    return
                id_proveedor = match[0]

            costo = None
            if self.entry_costo.get().strip():
                try:
                    costo = float(self.entry_costo.get().replace(",", "."))
                except Exception:
                    pass

            cantidad_total   = int(self.entry_cantidad_total.get())
            cantidad_estanque = int(self.entry_cantidad_estanque.get())
            gramaje          = float(self.entry_gramaje.get().replace(",", "."))
            no_lote_proveedor = self.entry_lote_proveedor.get().strip()
            nombre_proveedor  = (self.entry_nuevo_proveedor.get().strip()
                                 if prov_sel == "— ➕ Nuevo Proveedor —" else prov_sel)

            id_orden = agregar_orden_compra_db(
                id_proveedor=id_proveedor,
                no_factura=self.entry_factura.get().strip(),
                no_lote_proveedor=no_lote_proveedor,
                fecha_compra=self.entry_fecha_compra.get().strip(),
                cantidad_total_inicial=cantidad_total,
                costo_total=costo,
            )
            id_lote = agregar_lote_produccion_db(
                id_orden_origen=id_orden,
                cantidad_actual=cantidad_estanque,
                etapa_actual=self.combo_etapa.get(),
            )
            agregar_movimiento_db(
                id_lote=id_lote,
                id_tanque_destino=self.id_tanque,
                cantidad_asignada=cantidad_estanque,
                gramaje_inicial=gramaje,
                observaciones=self.entry_observaciones.get().strip() or None,
            )
            actualizar_estado_tanque_db(self.id_tanque, "Ocupado")
            pintar_estanque(self.id_tanque, obtener_color_orden(id_orden))
            

            restantes = cantidad_total - cantidad_estanque
            self.exitosa = True

            if restantes <= 0:
                # Todo asignado — cierre normal
                # Usamos after() para que tkinter termine de procesar
                # cualquier evento pendiente (ej. el ComboBox) antes de destruir
                def _cerrar_ok():
                    messagebox.showinfo("Asignación Exitosa",
                        f"Alevines asignados correctamente al {self.nombre_tanque}\n"
                        f"Cantidad: {cantidad_estanque} peces\n"
                        f"Gramaje inicial: {gramaje} g\n"
                        f"Etapa: {self.combo_etapa.get()}\n"
                        "Todos los alevines han sido distribuidos.")
                    self.destroy()
                self.after(10, _cerrar_ok)
            else:
                # Quedan alevines — capturar los datos necesarios ANTES de destruir
                # y diferir la secuencia destroy → lanzar para evitar el error
                # "invalid command name" que ocurre cuando tkinter intenta devolver
                # el foco a un widget ya destruido (especialmente CTkComboBox).
                _restantes         = restantes
                _id_orden          = id_orden
                _no_lote_proveedor = no_lote_proveedor
                _nombre_proveedor  = nombre_proveedor
                _gramaje           = gramaje
                _etapa             = self.combo_etapa.get()
                _tanques_usados    = [self.id_tanque]
                _tanques_asignados = [(self.nombre_tanque, cantidad_estanque)]

                def _destruir_y_lanzar():
                    try:
                        if self.winfo_exists():
                            self.destroy()
                    except Exception:
                        pass
                    self._lanzar_distribucion_restantes(
                        restantes=_restantes,
                        id_orden=_id_orden,
                        no_lote_proveedor=_no_lote_proveedor,
                        nombre_proveedor=_nombre_proveedor,
                        gramaje=_gramaje,
                        etapa=_etapa,
                        tanques_ya_usados=_tanques_usados,
                        tanques_asignados=_tanques_asignados,
                    )
                self.after(10, _destruir_y_lanzar)

        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error", f"Ocurrió un error al asignar alevines:\n\n{str(e)}")

    def _lanzar_distribucion_restantes(self, restantes, id_orden, no_lote_proveedor,
                                       nombre_proveedor, gramaje, etapa,
                                       tanques_ya_usados, tanques_asignados):
        """Abre el modal de distribución de sobrantes sobre la ventana padre."""
        modal = ModalDistribuirRestantes(
            self.parent,
            restantes=restantes,
            id_orden=id_orden,
            no_lote_proveedor=no_lote_proveedor,
            nombre_proveedor=nombre_proveedor,
            gramaje=gramaje,
            etapa=etapa,
            tanques_ya_usados=tanques_ya_usados,
            tanques_asignados=tanques_asignados,
        )
        self.parent.wait_window(modal)
        # ventana principal ya se actualiza desde VentanaPrincipal.abrir_modal_asignar_alevines


# ============================================
# MODAL DISTRIBUIR RESTANTES  (loop hasta 0)
# ============================================
class ModalDistribuirRestantes(ctk.CTkToplevel):
    """
    Se lanza cuando quedan alevines sin asignar.
    Pregunta cuántos estanques adicionales se necesitan y
    permite asignar cantidades a cada estanque disponible.
    Se repite hasta que restantes == 0 o no haya estanques disponibles.
    """
    def __init__(self, parent, restantes, id_orden, no_lote_proveedor,
                 nombre_proveedor, gramaje, etapa,
                 tanques_ya_usados, tanques_asignados):
        super().__init__(parent)
        self.parent            = parent
        self.restantes         = restantes
        self.id_orden          = id_orden
        self.no_lote_proveedor = no_lote_proveedor
        self.nombre_proveedor  = nombre_proveedor
        self.gramaje           = gramaje
        self.etapa             = etapa
        self.tanques_ya_usados = list(tanques_ya_usados)   # ids a excluir
        self.tanques_asignados = list(tanques_asignados)   # [(nombre, cantidad), …] para resumen

        # Estanques disponibles (excluyendo los ya ocupados en esta sesión)
        self.disponibles = obtener_estanques_disponibles(excluir_ids=self.tanques_ya_usados)

        self.title("Distribuir Alevines Restantes")
        self.geometry("580x640")
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"+{(sw-580)//2}+{(sh-640)//2}")

        self.transient(parent)
        self.grab_set()

        if not self.disponibles:
            self._sin_estanques_disponibles()
        else:
            self.crear_interfaz()

    # ------------------------------------------------------------------
    def _sin_estanques_disponibles(self):
        """Alerta cuando no hay estanques disponibles; guarda lo ya asignado."""
        _construir_header_modal(self, "Distribución de Alevines")

        card = ctk.CTkFrame(self, fg_color=COLOR_ALERTA_BG, corner_radius=10,
                            border_width=1, border_color=COLOR_ALERTA)
        card.pack(fill="x", padx=28, pady=28)

        ctk.CTkLabel(card, text="⚠", font=cargar_fuente("Montserrat", 36, "bold"),
                     text_color=COLOR_ALERTA).pack(pady=(20, 4))
        ctk.CTkLabel(card, text="NO HAY ESTANQUES DISPONIBLES",
                     font=cargar_fuente("Montserrat", 14, "bold"),
                     text_color=COLOR_ALERTA).pack()
        ctk.CTkLabel(card,
                     text="Favor de registrar nuevos estanques o liberar alguno.\n"
                          "Los alevines ya asignados han sido guardados correctamente.",
                     font=cargar_fuente("Montserrat", 11),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     wraplength=460, justify="center").pack(pady=(8, 4))
        ctk.CTkLabel(card, text=f"Alevines pendientes de asignar: {self.restantes}",
                     font=cargar_fuente("Montserrat", 12, "bold"),
                     text_color=COLOR_ALERTA).pack(pady=(4, 20))

        # Resumen de lo ya asignado
        if self.tanques_asignados:
            _divisor(self)
            resumen = ctk.CTkFrame(self, fg_color="transparent")
            resumen.pack(fill="x", padx=28)
            ctk.CTkLabel(resumen, text="LO YA ASIGNADO EN ESTA SESIÓN",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(0, 6))
            for nombre, cant in self.tanques_asignados:
                ctk.CTkLabel(resumen,
                             text=f"  •  {nombre}  →  {cant} peces",
                             font=cargar_fuente("Montserrat", 11),
                             text_color=COLOR_TEXTO_PRIMARIO).pack(anchor="w")

        crear_boton_primario(self, "Entendido", self.destroy, width=150, height=38).pack(pady=28)

    # ------------------------------------------------------------------
    def crear_interfaz(self):
        _construir_header_modal(self, "Distribuir Alevines Restantes")

        scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO,
        )
        scroll.pack(fill="both", expand=True)
        self.inner = ctk.CTkFrame(scroll, fg_color="transparent")
        self.inner.pack(fill="x", padx=24, pady=20)

        # ── Banda informativa de restantes ──────────────────────────────
        info_band = ctk.CTkFrame(self.inner, fg_color=COLOR_DISPONIBLE_BG,
                                 corner_radius=8, border_width=1, border_color=COLOR_DISPONIBLE)
        info_band.pack(fill="x", pady=(0, 16))

        row_info = ctk.CTkFrame(info_band, fg_color="transparent")
        row_info.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(row_info, text="Alevines pendientes de asignar",
                     font=cargar_fuente("Montserrat", 11),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(side="left")
        self.label_restantes_banda = ctk.CTkLabel(
            row_info,
            text=str(self.restantes),
            font=cargar_fuente("Montserrat", 20, "bold"),
            text_color=COLOR_DISPONIBLE,
        )
        self.label_restantes_banda.pack(side="right")

        # Datos heredados (solo lectura)
        _seccion(self.inner, "Datos Heredados de la Compra")
        for lbl, val in [
            ("Proveedor",         self.nombre_proveedor),
            ("Cert. Sanidad",     self.no_lote_proveedor),
            ("Gramaje inicial",   f"{self.gramaje} g  (heredado)"),
            ("Etapa",             self.etapa),
        ]:
            row = ctk.CTkFrame(self.inner, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=lbl, font=cargar_fuente("Montserrat", 10),
                         text_color=COLOR_TEXTO_SECUNDARIO, width=130, anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=val, font=cargar_fuente("Montserrat", 11, "bold"),
                         text_color=COLOR_TEXTO_PRIMARIO, anchor="w").pack(side="left")

        _divisor(self.inner)

        # ── Pregunta: cuántos estanques adicionales ─────────────────────
        _seccion(self.inner, "¿Cuántos estanques adicionales necesitas?")

        disp_count = len(self.disponibles)
        ctk.CTkLabel(self.inner,
                     text=f"Estanques disponibles: {disp_count}",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(anchor="w", pady=(2, 6))

        selector_frame = ctk.CTkFrame(self.inner, fg_color="transparent")
        selector_frame.pack(anchor="w")

        valores_num = [str(i) for i in range(1, disp_count + 1)]
        self.combo_num_estanques = ctk.CTkComboBox(
            selector_frame,
            values=valores_num,
            command=self._actualizar_formularios_asignacion,
            width=120, height=36,
            border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO,
            button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
            dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
            font=cargar_fuente("Montserrat", 13, "bold"), corner_radius=6,
        )
        self.combo_num_estanques.set("1")
        self.combo_num_estanques.pack(side="left", padx=(0, 12))
        ctk.CTkLabel(selector_frame, text="estanque(s)",
                     font=cargar_fuente("Montserrat", 11),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(side="left", pady=6)

        _divisor(self.inner)

        # Contenedor dinámico de formularios por estanque
        self.frame_asignaciones = ctk.CTkFrame(self.inner, fg_color="transparent")
        self.frame_asignaciones.pack(fill="x")

        # Lista de widgets por formulario dinámico: [(combo_estanque, entry_cantidad), …]
        self.filas_asignacion = []
        self._actualizar_formularios_asignacion("1")

        _divisor(self.inner)

        # Botones
        btns = ctk.CTkFrame(self.inner, fg_color="transparent")
        btns.pack(fill="x", pady=(0, 20))
        crear_boton_secundario(btns, "Cancelar distribución", self._cancelar, width=180).pack(side="right", padx=(8, 0))
        crear_boton_primario(btns, "Confirmar asignación", self._confirmar, width=190).pack(side="right")

    # ------------------------------------------------------------------
    def _actualizar_formularios_asignacion(self, valor):
        """Reconstruye los formularios dinámicos según el número elegido."""
        for w in self.frame_asignaciones.winfo_children():
            w.destroy()
        self.filas_asignacion = []

        n = int(valor)
        nombres_disponibles = [e[1] for e in self.disponibles]

        for i in range(n):
            fila_frame = ctk.CTkFrame(
                self.frame_asignaciones,
                fg_color=COLOR_BG_TARJETA,
                corner_radius=8, border_width=1, border_color=COLOR_BORDE,
            )
            fila_frame.pack(fill="x", pady=6)

            encabezado = ctk.CTkFrame(fila_frame, fg_color=COLOR_NAVY_MEDIO, corner_radius=0, height=28)
            encabezado.pack(fill="x")
            ctk.CTkLabel(encabezado, text=f"  Estanque adicional #{i+1}",
                         font=cargar_fuente("Montserrat", 10, "bold"),
                         text_color="white").pack(side="left", pady=4)

            body = ctk.CTkFrame(fila_frame, fg_color="transparent")
            body.pack(fill="x", padx=14, pady=10)

            # Selección de estanque
            crear_label_seccion(body, "Estanque destino").pack(anchor="w", pady=(0, 3))
            combo = ctk.CTkComboBox(
                body, values=nombres_disponibles,
                width=340, height=34,
                border_color=COLOR_BORDE, fg_color="#F8FAFC",
                text_color=COLOR_TEXTO_PRIMARIO,
                button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
                dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
                font=cargar_fuente("Montserrat", 11), corner_radius=6,
            )
            combo.set(nombres_disponibles[min(i, len(nombres_disponibles)-1)])
            combo.pack(anchor="w")

            # Cantidad
            crear_label_seccion(body, f"Cantidad de alevines (restantes: {self.restantes})").pack(anchor="w", pady=(10, 3))
            entry_cant = crear_entry_corporativo(body, f"Máx. {self.restantes}")
            entry_cant.pack(anchor="w")

            self.filas_asignacion.append((combo, entry_cant))

    # ------------------------------------------------------------------
    def _confirmar(self):
        # ── Validación ──────────────────────────────────────────────────
        errores = []
        datos_validos = []
        nombres_seleccionados = []

        for i, (combo, entry) in enumerate(self.filas_asignacion):
            nombre_est = combo.get()
            cant_str   = entry.get().strip()

            if not cant_str:
                errores.append(f"Estanque #{i+1}: debe ingresar la cantidad")
                continue
            if not cant_str.isdigit():
                errores.append(f"Estanque #{i+1}: la cantidad debe ser un número entero")
                continue
            cant = int(cant_str)
            if cant <= 0:
                errores.append(f"Estanque #{i+1}: la cantidad debe ser mayor a 0")
                continue

            # Buscar id del estanque seleccionado
            id_est = next((e[0] for e in self.disponibles if e[1] == nombre_est), None)
            if id_est is None:
                errores.append(f"Estanque #{i+1}: estanque no encontrado")
                continue
            if id_est in self.tanques_ya_usados:
                errores.append(f"Estanque #{i+1}: '{nombre_est}' ya fue usado en esta sesión")
                continue
            if nombre_est in nombres_seleccionados:
                errores.append(f"Estanque #{i+1}: '{nombre_est}' está seleccionado más de una vez")
                continue

            nombres_seleccionados.append(nombre_est)
            datos_validos.append((id_est, nombre_est, cant))

        if errores:
            messagebox.showwarning("Errores en el formulario",
                "\n".join(f"• {e}" for e in errores))
            return

        # Validar que los estanques destino no tengan mantenimiento
        ids_destinos = [d[0] for d in datos_validos]
        ok, msg = validar_lista_estanques_disponibles(ids_destinos)
        if not ok:
            messagebox.showerror("Estanque no disponible", msg)
            return

        # ── Validar densidad por estanque destino ──────────────────────
        conn_d = get_connection()
        cur_d  = conn_d.cursor()
        for id_est, nombre_est, cant_est in datos_validos:
            cur_d.execute("SELECT capacidad_m3 FROM tanques_fisicos WHERE id_tanque=?", (id_est,))
            _row_d = cur_d.fetchone()
            _cap   = _row_d[0] if _row_d else 0
            _nivel, _titulo, _msg_d, _color, _puede = calcular_densidad(cant_est, _cap)
            if _nivel == "peligro":
                messagebox.showerror(_titulo, f"Estanque '{nombre_est}':\n\n{_msg_d}")
                return
            elif _nivel == "advertencia":
                if not messagebox.askyesno(_titulo, f"Estanque '{nombre_est}':\n\n{_msg_d}"):
                    return

        total_asignando = sum(d[2] for d in datos_validos)
        if total_asignando > self.restantes:
            messagebox.showwarning("Cantidad excedida",
                f"La suma de cantidades ({total_asignando}) supera\n"
                f"los alevines restantes ({self.restantes}).")
            return

        # ── Guardar en BD ───────────────────────────────────────────────
        try:
            nuevos_asignados = list(self.tanques_asignados)
            nuevos_usados    = list(self.tanques_ya_usados)

            for id_est, nombre_est, cant in datos_validos:
                id_lote = agregar_lote_produccion_db(
                    id_orden_origen=self.id_orden,
                    cantidad_actual=cant,
                    etapa_actual=self.etapa,
                )
                agregar_movimiento_db(
                    id_lote=id_lote,
                    id_tanque_destino=id_est,
                    cantidad_asignada=cant,
                    gramaje_inicial=self.gramaje,
                )
                actualizar_estado_tanque_db(id_est, "Ocupado")
                pintar_estanque(id_est, obtener_color_orden(self.id_orden))
                nuevos_usados.append(id_est)
                nuevos_asignados.append((nombre_est, cant))

        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error al guardar:\n\n{str(e)}")
            return

        nuevo_restante   = self.restantes - total_asignando
        # Capturar todo ANTES de destroy para no perder referencias
        _parent          = self.parent
        _asignados       = list(nuevos_asignados)
        _usados          = list(nuevos_usados)
        _id_orden        = self.id_orden
        _no_lote         = self.no_lote_proveedor
        _proveedor       = self.nombre_proveedor
        _gramaje         = self.gramaje
        _etapa           = self.etapa


        # Marcar que hubo cambios reales
        self._hubo_cambios = True
        if hasattr(self.parent, "_hubo_cambios"):
            self.parent._hubo_cambios = True
        def _lanzar_siguiente():
            try:
                if nuevo_restante <= 0:
                    ModalResumenDistribucion(_parent, tanques_asignados=_asignados)
                    if hasattr(_parent, "mostrar_pantalla_inicial"):
                        _parent.after(200, _parent.mostrar_pantalla_inicial)
                else:
                    ModalDistribuirRestantes(
                        _parent,
                        restantes=nuevo_restante,
                        id_orden=_id_orden,
                        no_lote_proveedor=_no_lote,
                        nombre_proveedor=_proveedor,
                        gramaje=_gramaje,
                        etapa=_etapa,
                        tanques_ya_usados=_usados,
                        tanques_asignados=_asignados,
                    )
            except Exception as ex:
                import traceback; traceback.print_exc()
                messagebox.showerror("Error", f"Error al continuar distribución:\n{ex}")

        # Destruir primero, luego lanzar el siguiente modal con after()
        # Esto evita el crash "invalid command name" cuando tkinter intenta
        # devolver el foco a widgets del modal que ya fue destruido.
        self.after(10, _lanzar_siguiente)
        self.destroy()

    def _cancelar(self):
        """Cancela la distribución restante; lo ya guardado se conserva."""
        resp = messagebox.askyesno(
            "Cancelar distribución",
            f"Quedan {self.restantes} alevines sin asignar.\n"
            "Lo ya guardado se conservará.\n"
            "¿Deseas cancelar la distribución de los restantes?",
        )
        if resp:
            self.destroy()


# ============================================
# MODAL RESUMEN FINAL DE DISTRIBUCIÓN
# ============================================
class ModalResumenDistribucion(ctk.CTkToplevel):
    """Muestra un resumen de todos los estanques asignados en la sesión."""
    def __init__(self, parent, tanques_asignados):
        super().__init__(parent)
        self.title("Distribución Completada")
        self.geometry("480x460")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        self.transient(parent)
        self.grab_set()

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"+{(sw-480)//2}+{(sh-460)//2}")

        _construir_header_modal(self, "Distribución Completada")

        card = ctk.CTkFrame(self, fg_color=COLOR_BG_TARJETA, corner_radius=10,
                            border_width=1, border_color=COLOR_BORDE)
        card.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(card, text="✓",
                     font=cargar_fuente("Montserrat", 40, "bold"),
                     text_color=COLOR_DISPONIBLE).pack(pady=(20, 4))
        ctk.CTkLabel(card, text="Todos los alevines han sido asignados",
                     font=cargar_fuente("Montserrat", 14, "bold"),
                     text_color=COLOR_TEXTO_PRIMARIO).pack()
        ctk.CTkLabel(card, text="Resumen de la sesión de distribución:",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(pady=(4, 12))

        ctk.CTkFrame(card, fg_color=COLOR_BORDE, height=1).pack(fill="x", padx=16)

        # Tabla de resumen
        tabla = ctk.CTkScrollableFrame(card, fg_color="transparent", height=200)
        tabla.pack(fill="x", padx=16, pady=8)

        total_peces = 0
        for i, (nombre, cant) in enumerate(tanques_asignados):
            bg = "#F0F4F8" if i % 2 == 0 else "white"
            fila = ctk.CTkFrame(tabla, fg_color=bg, corner_radius=4)
            fila.pack(fill="x", pady=1)
            ctk.CTkLabel(fila, text=f"  {nombre}",
                         font=cargar_fuente("Montserrat", 11),
                         text_color=COLOR_TEXTO_PRIMARIO,
                         anchor="w").pack(side="left", padx=8, pady=5)
            ctk.CTkLabel(fila, text=f"{cant} peces  ",
                         font=cargar_fuente("Montserrat", 11, "bold"),
                         text_color=COLOR_NAVY_MEDIO,
                         anchor="e").pack(side="right", padx=8, pady=5)
            total_peces += cant

        ctk.CTkFrame(card, fg_color=COLOR_BORDE, height=1).pack(fill="x", padx=16)

        total_row = ctk.CTkFrame(card, fg_color="transparent")
        total_row.pack(fill="x", padx=24, pady=8)
        ctk.CTkLabel(total_row, text="Total asignado:",
                     font=cargar_fuente("Montserrat", 11),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(side="left")
        ctk.CTkLabel(total_row, text=f"{total_peces} peces",
                     font=cargar_fuente("Montserrat", 13, "bold"),
                     text_color=COLOR_DISPONIBLE).pack(side="right")

        crear_boton_primario(card, "Finalizar", self.destroy, width=150, height=36).pack(pady=16)


# ============================================
# MODAL REGISTRAR COSECHA
# ============================================
class ModalRegistrarCosecha(ctk.CTkToplevel):
    def __init__(self, parent, id_tanque, nombre_tanque, id_lote, datos_lote):
        super().__init__(parent)
        self.id_tanque     = id_tanque
        self.nombre_tanque = nombre_tanque
        self.id_lote       = id_lote
        self.datos_lote    = datos_lote
        self.parent        = parent
        self.exitosa       = False
        self.title(f"Registrar Cosecha — {nombre_tanque}")
        self.geometry("560x740")
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"+{(sw-560)//2}+{(sh-740)//2}")

        self.transient(parent)
        self.grab_set()
        self.crear_interfaz()

    def crear_interfaz(self):
        _construir_header_modal(self, f"Registrar Cosecha  —  {self.nombre_tanque}")

        self.frame_principal = ctk.CTkScrollableFrame(
            self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO,
        )
        self.frame_principal.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(self.frame_principal, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # Resumen del lote
        info_card = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=8,
                                 border_width=1, border_color=COLOR_BORDE)
        info_card.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(info_card, text="RESUMEN DEL LOTE",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=16, pady=(12, 4))
        for clave, valor in [
            ("Cert. Sanidad",   self.datos_lote.get("no_lote_proveedor", "N/A")),
            ("Fecha de ingreso", self.datos_lote.get("fecha_inicio", "N/A")),
            ("Cantidad inicial", f"{self.datos_lote.get('cantidad_actual', 'N/A')} peces"),
            ("Gramaje inicial",  f"{self.datos_lote.get('gramaje_inicial', 'N/A')} g"),
            ("Etapa",           self.datos_lote.get("etapa", "N/A")),
        ]:
            row = ctk.CTkFrame(info_card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=1)
            ctk.CTkLabel(row, text=clave, font=cargar_fuente("Montserrat", 11),
                         text_color=COLOR_TEXTO_SECUNDARIO, width=140, anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=valor, font=cargar_fuente("Montserrat", 11, "bold"),
                         text_color=COLOR_TEXTO_PRIMARIO, anchor="w").pack(side="left")
        ctk.CTkFrame(info_card, fg_color="transparent", height=10).pack()

        _divisor(inner)
        _seccion(inner, "Datos de Cosecha")

        crear_label_seccion(inner, "Fecha de cosecha").pack(anchor="w", pady=(8, 2))
        self.entry_fecha = crear_entry_corporativo(inner, "YYYY-MM-DD")
        self.entry_fecha.pack(anchor="w")
        self.entry_fecha.insert(0, datetime.now().strftime("%Y-%m-%d"))

        crear_label_seccion(inner, f"Cantidad a cosechar (máx. {self.datos_lote.get('cantidad_actual', 0)})").pack(anchor="w", pady=(10, 2))
        self.entry_cantidad = crear_entry_corporativo(inner, "Número de peces")
        self.entry_cantidad.pack(anchor="w")
        self.entry_cantidad.bind("<KeyRelease>", self.calcular_peso_total)

        crear_label_seccion(inner, "Gramaje final (g)").pack(anchor="w", pady=(10, 2))
        self.entry_gramaje_final = crear_entry_corporativo(inner, "Ej. 450.00")
        self.entry_gramaje_final.pack(anchor="w")
        self.entry_gramaje_final.bind("<KeyRelease>", self.calcular_peso_total)

        self.label_peso_total = ctk.CTkLabel(inner, text="Peso total estimado:   0.00 kg",
                                             font=cargar_fuente("Montserrat", 12, "bold"),
                                             text_color=COLOR_NAVY_MEDIO)
        self.label_peso_total.pack(anchor="w", pady=(12, 0))

        _divisor(inner)
        _seccion(inner, "Destino de la Cosecha")

        self.destino_var = ctk.StringVar(value="venta")
        for texto, valor in [("Venta directa","venta"),("Procesadora","procesadora"),
                              ("Autoconsumo","autoconsumo"),("Otro","otro")]:
            ctk.CTkRadioButton(inner, text=texto, variable=self.destino_var, value=valor,
                               font=cargar_fuente("Montserrat", 11),
                               text_color=COLOR_TEXTO_PRIMARIO,
                               fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO).pack(anchor="w", pady=2)

        crear_label_seccion(inner, "Especificar (si seleccionó Otro)").pack(anchor="w", pady=(10, 2))
        self.entry_destino_otro = crear_entry_corporativo(inner, "Especificar destino")
        self.entry_destino_otro.pack(anchor="w")
        self.entry_destino_otro.configure(state="disabled")

        crear_label_seccion(inner, "Cliente (opcional)").pack(anchor="w", pady=(10, 2))
        self.entry_cliente = crear_entry_corporativo(inner, "Nombre del cliente")
        self.entry_cliente.pack(anchor="w")

        _divisor(inner)
        _seccion(inner, "Control de Inocuidad")

        self.check_inocuidad = ctk.CTkCheckBox(inner, text="Prueba de inocuidad realizada",
                                               font=cargar_fuente("Montserrat", 11),
                                               text_color=COLOR_TEXTO_PRIMARIO,
                                               fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                                               command=self.toggle_inocuidad_fields)
        self.check_inocuidad.pack(anchor="w", pady=(8, 4))

        # Cargar pruebas previas de inocuidad del lote
        self._pruebas_previas = obtener_pruebas_inocuidad(self.id_lote)

        if self._pruebas_previas:
            crear_label_seccion(inner, "Seleccionar prueba registrada (opcional)").pack(anchor="w", pady=(8, 2))
            # Construir opciones del combo
            opciones_inoc = []
            for i, p in enumerate(self._pruebas_previas):
                sufijo = "  ← Más reciente" if i == 0 else ""
                opciones_inoc.append(f"{p['no_control']}  |  {p['dictamen']}{sufijo}")
            opciones_inoc.insert(0, "— Escribir manualmente —")

            self.combo_prueba_prev = ctk.CTkComboBox(
                inner, values=opciones_inoc,
                command=self._seleccionar_prueba_previa,
                width=340, height=36,
                border_color=COLOR_BORDE, fg_color="#F8FAFC",
                text_color=COLOR_TEXTO_PRIMARIO,
                button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
                dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
                font=cargar_fuente("Montserrat", 10), corner_radius=6,
            )
            self.combo_prueba_prev.set(opciones_inoc[0])
            self.combo_prueba_prev.pack(anchor="w")
            self.combo_prueba_prev.configure(state="disabled")
        else:
            self.combo_prueba_prev = None

        crear_label_seccion(inner, "No. de control").pack(anchor="w", pady=(10, 2))
        self.entry_no_control = crear_entry_corporativo(inner, "Número de control")
        self.entry_no_control.pack(anchor="w")
        self.entry_no_control.configure(state="disabled")

        _divisor(inner)
        _seccion(inner, "Observaciones")
        self.text_observaciones = ctk.CTkTextbox(inner, height=70, width=340,
                                                  border_width=1, border_color=COLOR_BORDE,
                                                  fg_color="#F8FAFC", text_color=COLOR_TEXTO_PRIMARIO,
                                                  font=cargar_fuente("Montserrat", 11), corner_radius=6)
        self.text_observaciones.pack(anchor="w", pady=(8, 0))
        self.text_observaciones.insert("0.0", "Cosecha en condiciones óptimas...")

        frame_botones = ctk.CTkFrame(inner, fg_color="transparent")
        frame_botones.pack(fill="x", pady=24)
        crear_boton_secundario(frame_botones, "Cancelar", self.destroy, width=120).pack(side="right", padx=(8, 0))
        crear_boton_primario(frame_botones, "Registrar Cosecha", self.registrar_cosecha, width=180).pack(side="right")

    def toggle_inocuidad_fields(self):
        if self.check_inocuidad.get():
            self.entry_no_control.configure(state="normal")
            if self.combo_prueba_prev:
                self.combo_prueba_prev.configure(state="normal")
        else:
            self.entry_no_control.configure(state="disabled")
            self.entry_no_control.delete(0, "end")
            if self.combo_prueba_prev:
                self.combo_prueba_prev.configure(state="disabled")
                self.combo_prueba_prev.set("— Escribir manualmente —")

    def _seleccionar_prueba_previa(self, seleccion):
        """Al elegir una prueba del combo, rellena el No. de control automáticamente."""
        if seleccion == "— Escribir manualmente —":
            self.entry_no_control.configure(state="normal")
            self.entry_no_control.delete(0, "end")
            return
        # Extraer el no_control (primer segmento antes del |)
        no_control = seleccion.split("|")[0].strip().replace("← Más reciente", "").strip()
        # Quitar el sufijo "  ← Más reciente" si quedó
        no_control = no_control.strip()
        self.entry_no_control.configure(state="normal")
        self.entry_no_control.delete(0, "end")
        self.entry_no_control.insert(0, no_control)
        self.entry_no_control.configure(state="readonly")

    def calcular_peso_total(self, event=None):
        try:
            cantidad = int(self.entry_cantidad.get()) if self.entry_cantidad.get() else 0
            gramaje  = float(self.entry_gramaje_final.get().replace(",", ".")) if self.entry_gramaje_final.get() else 0
            self.label_peso_total.configure(text=f"Peso total estimado:   {(cantidad*gramaje)/1000:.2f} kg")
        except ValueError:
            self.label_peso_total.configure(text="Peso total estimado:   0.00 kg")

    def validar_campos(self):
        errores = []
        if not self.entry_fecha.get().strip():
            errores.append("Debe ingresar la fecha de cosecha")
        if not self.entry_cantidad.get().strip():
            errores.append("Debe ingresar la cantidad a cosechar")
        elif not self.entry_cantidad.get().isdigit():
            errores.append("La cantidad debe ser un número entero")
        else:
            cant = int(self.entry_cantidad.get())
            mx   = self.datos_lote.get("cantidad_actual", 0)
            if cant > mx or cant <= 0:
                errores.append(f"La cantidad debe estar entre 1 y {mx}")
        if not self.entry_gramaje_final.get().strip():
            errores.append("Debe ingresar el gramaje final")
        else:
            try:
                if float(self.entry_gramaje_final.get().replace(",", ".")) <= 0:
                    errores.append("El gramaje debe ser mayor a 0")
            except ValueError:
                errores.append("El gramaje debe ser un número válido")
        if self.destino_var.get() == "otro" and not self.entry_destino_otro.get().strip():
            errores.append("Debe especificar el destino cuando selecciona 'Otro'")
        return errores

    def registrar_cosecha(self):
        errores = self.validar_campos()
        if errores:
            messagebox.showwarning("Campos incompletos",
                "\n".join(f"• {e}" for e in errores))
            return
        try:
            fecha         = self.entry_fecha.get().strip()
            cantidad      = int(self.entry_cantidad.get())
            gramaje_final = float(self.entry_gramaje_final.get().replace(",", "."))
            destino       = (self.entry_destino_otro.get().strip()
                             if self.destino_var.get() == "otro" else self.destino_var.get())
            cliente       = self.entry_cliente.get().strip() or None
            inocuidad     = self.check_inocuidad.get()
            no_control    = self.entry_no_control.get().strip() if inocuidad else None
            observaciones = self.text_observaciones.get("1.0", "end").strip() or None

            conn = get_connection()
            cursor = conn.cursor()
            # Al cosechar, TODO el lote sale del sistema (cantidad_actual = 0)
            cursor.execute("UPDATE lotes_produccion SET status='Cosechado', cantidad_actual=0 WHERE id_lote=?",
                           (self.id_lote,))
            cursor.execute("""INSERT INTO historial_movimientos
                (id_lote, id_tanque_origen, id_tanque_destino, cantidad_asignada,
                 gramaje_inicial, gramaje_final, observaciones, fecha_movimiento)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.id_lote, self.id_tanque, self.id_tanque, cantidad,
                 self.datos_lote.get("gramaje_actual"), gramaje_final,
                 f"Cosecha - Destino: {destino}" + (f" - Cliente: {cliente}" if cliente else ""), fecha))
            # Cosecha → estanque entra a Mantenimiento (48 hrs)
            from datetime import timedelta
            fin_mant = (datetime.now() + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""UPDATE tanques_fisicos
                SET estado_actual='Mantenimiento', fecha_fin_mantenimiento=?
                WHERE id_tanque=?""", (fin_mant, self.id_tanque))
            try:
                cursor.execute("""INSERT INTO cosechas
                    (id_lote,id_tanque,fecha_cosecha,cantidad_cosechada,gramaje_final,peso_total,
                     destino,cliente,observaciones,inocuidad_realizada,no_control_inocuidad)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (self.id_lote, self.id_tanque, fecha, cantidad, gramaje_final,
                     (cantidad*gramaje_final)/1000, destino, cliente, observaciones, inocuidad, no_control))
            except sqlite3.OperationalError:
                pass
            conn.commit()
            invalidar_cache()
        
            messagebox.showinfo("Cosecha Registrada",
                f"Cosecha registrada exitosamente\n"
                f"Estanque: {self.nombre_tanque}\n"
                f"Cantidad: {cantidad} peces\n"
                f"Gramaje: {gramaje_final} g\n"
                f"Peso total: {(cantidad*gramaje_final)/1000:.2f} kg\n"
                f"Destino: {destino}\n"
                f"Estado: Mantenimiento (48 hrs)")
            self.exitosa = True
            self.destroy()
        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error", f"Ocurrió un error al registrar cosecha:\n\n{str(e)}")



# ============================================
# MODAL PROGRAMAR MANTENIMIENTO
# ============================================
class ModalProgramarMantenimiento(ctk.CTkToplevel):
    """Diálogo para programar fecha/hora de mantenimiento de un estanque."""
    def __init__(self, parent, id_tanque, nombre_tanque):
        super().__init__(parent)
        self.id_tanque = id_tanque
        self.nombre_tanque = nombre_tanque
        self.ventana_principal = parent
        self.title(f"Programar Mantenimiento — {nombre_tanque}")
        self.geometry("420x380")
        self.resizable(False, False)
        self.configure(fg_color="#0D1B2A")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-420)//2}+{(sh-380)//2}")
        self.transient(parent)
        self.grab_set()
        self._construir()

    def _construir(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color="#0A1628", height=60, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="PROGRAMAR MANTENIMIENTO",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=24, pady=(12, 0))
        ctk.CTkLabel(hdr, text=self.nombre_tanque,
                     font=cargar_fuente("Montserrat", 15, "bold"),
                     text_color="white").pack(anchor="w", padx=24)
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(body, text="Selecciona fecha y hora para el mantenimiento:",
                     font=cargar_fuente("Montserrat", 11),
                     text_color="#A0B8CC").pack(anchor="w", pady=(0, 12))

        # Fecha
        ctk.CTkLabel(body, text="FECHA", font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(0, 4))
        self.entry_fecha = ctk.CTkEntry(body, placeholder_text="AAAA-MM-DD",
                                        width=300, height=36, font=cargar_fuente("Montserrat", 12),
                                        border_color=COLOR_BORDE, fg_color="#F8FAFC",
                                        text_color=COLOR_TEXTO_PRIMARIO)
        self.entry_fecha.pack(anchor="w", pady=(0, 10))
        # Valor por defecto: mañana
        from datetime import timedelta
        manana = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        self.entry_fecha.insert(0, manana)

        # Hora
        ctk.CTkLabel(body, text="HORA", font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(0, 4))
        self.entry_hora = ctk.CTkEntry(body, placeholder_text="HH:MM",
                                       width=300, height=36, font=cargar_fuente("Montserrat", 12),
                                       border_color=COLOR_BORDE, fg_color="#F8FAFC",
                                       text_color=COLOR_TEXTO_PRIMARIO)
        self.entry_hora.pack(anchor="w", pady=(0, 10))
        self.entry_hora.insert(0, "08:00")

        # Info
        ctk.CTkLabel(body,
                     text="El estanque entrará en mantenimiento automático\n"
                          "a la fecha/hora indicada (duración: 48 hrs).",
                     font=cargar_fuente("Montserrat", 9),
                     text_color="#5A7A9A", justify="left").pack(anchor="w", pady=(4, 16))

        # Botones
        btns = ctk.CTkFrame(body, fg_color="transparent")
        btns.pack(fill="x")
        ctk.CTkButton(btns, text="Cancelar", command=self.destroy,
                      width=120, height=36, fg_color="#3A5A7A",
                      hover_color="#4A6A8A", text_color="white",
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      corner_radius=6).pack(side="left")
        ctk.CTkButton(btns, text="✓  Programar", command=self._guardar,
                      width=160, height=36, fg_color=COLOR_NAVY_MEDIO,
                      hover_color=COLOR_NAVY_CLARO, text_color="white",
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      corner_radius=6).pack(side="right")

    def _guardar(self):
        fecha = self.entry_fecha.get().strip()
        hora = self.entry_hora.get().strip()
        if not fecha or not hora:
            messagebox.showwarning("Campos incompletos", "Ingresa fecha y hora.")
            return
        fecha_hora = f"{fecha} {hora}:00"
        # Validar formato
        try:
            datetime.strptime(fecha_hora, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            messagebox.showerror("Formato incorrecto",
                                 "Formato de fecha inválido.\nUsa: AAAA-MM-DD y HH:MM")
            return
        # No permitir fechas en el pasado
        if datetime.strptime(fecha_hora, "%Y-%m-%d %H:%M:%S") <= datetime.now():
            messagebox.showwarning("Fecha inválida", "La fecha debe ser en el futuro.")
            return
        if programar_mantenimiento_db(self.id_tanque, fecha_hora):
            messagebox.showinfo("Programado",
                f"Mantenimiento programado para:\n{fecha} a las {hora}\n\n"
                f"El estanque entrará en mantenimiento automáticamente.")
            self.destroy()
            # Refrescar UI inmediatamente
            if self.ventana_principal:
                self.ventana_principal.mostrar_pantalla_inicial()
        else:
            messagebox.showerror("Error", "No se pudo programar el mantenimiento.")


# ============================================
# TARJETA PENDIENTE DE ALEVINES
# ============================================
class TarjetaPendiente(ctk.CTkFrame):
    """
    Tarjeta que aparece en el grid cuando hay alevines sin asignar
    en una orden de compra. Muestra el conteo y ofrece acción según
    si hay o no estanques disponibles.
    """
    COLOR_BG    = "#FFFBF0"
    COLOR_BORDE_ALERTA = "#C9A84C"

    def __init__(self, parent, orden, hay_disponibles, ventana_principal=None):
        super().__init__(
            parent,
            fg_color=self.COLOR_BG,
            corner_radius=10,
            border_width=2,
            border_color=self.COLOR_BORDE_ALERTA,
            width=268, height=340,
        )
        self.orden             = orden
        self.hay_disponibles   = hay_disponibles
        self.ventana_principal = ventana_principal
        self.pack_propagate(False)   # altura fija para el canvas
        self._construir()

    def _construir(self):
        # Franja superior ámbar
        ctk.CTkFrame(self, fg_color=COLOR_OCUPADO, height=6, corner_radius=0).pack(fill="x")

        # Encabezado ⚠ + título — sin frame intermedio
        ctk.CTkLabel(self,
                     text="⚠  ALEVINES PENDIENTES",
                     font=cargar_fuente("Montserrat", 10, "bold"),
                     text_color=COLOR_OCUPADO,
                     anchor="w").pack(fill="x", padx=16, pady=(10, 4))

        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=1).pack(fill="x", padx=16, pady=(0, 6))

        # Número grande
        ctk.CTkLabel(self,
                     text=f"{self.orden['pendiente']:,}",
                     font=cargar_fuente("Montserrat", 28, "bold"),
                     text_color=COLOR_OCUPADO).pack()
        ctk.CTkLabel(self,
                     text="alevines sin asignar",
                     font=cargar_fuente("Montserrat", 9),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack(pady=(0, 8))

        # Datos — label en bold + valor normal
        for lbl, val in [
            ("Proveedor:", self.orden["proveedor"]),
            ("Cert. Sanidad:", self.orden["no_lote"]),
            ("Factura:",   self.orden["no_factura"]),
            ("Compra:",    self.orden["fecha_compra"]),
        ]:
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=1)
            ctk.CTkLabel(row, text=lbl,
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color=COLOR_TEXTO_SECUNDARIO,
                         anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=val,
                         font=cargar_fuente("Montserrat", 9),
                         text_color=COLOR_TEXTO_SECUNDARIO,
                         anchor="w", wraplength=160
                         ).pack(side="left", padx=(4, 0))

        ctk.CTkFrame(self, fg_color=COLOR_BORDE, height=1).pack(fill="x", padx=16, pady=(8, 6))

        btn_texto = "Asignar ahora  →" if self.hay_disponibles else "+ Agregar estanque"
        btn_color = COLOR_DISPONIBLE if self.hay_disponibles else COLOR_NAVY_MEDIO
        btn_hover = "#155E3A" if self.hay_disponibles else COLOR_NAVY_CLARO
        cmd       = self._asignar if self.hay_disponibles else self._agregar_estanque

        ctk.CTkButton(self,
                      text=btn_texto, command=cmd,
                      height=32, width=218,
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      fg_color=btn_color, hover_color=btn_hover,
                      text_color="white", corner_radius=6,
                      ).pack(padx=16, pady=(0, 12))

    def _asignar(self):
        if self.ventana_principal:
            self.ventana_principal.abrir_distribucion_pendiente(self.orden)

    def _agregar_estanque(self):
        if self.ventana_principal:
            self.ventana_principal.abrir_formulario_agregar()


# ============================================
# TARJETA DE ESTANQUE
# ============================================
# Colores fijos para tipos de estanque especiales
COLOR_TIPO_COSECHA        = "#27AE60"   # verde
COLOR_TIPO_COSECHA_MAX    = "#1A6B8A"   # azul petróleo

class TarjetaEstanque(ctk.CTkFrame):
    def __init__(self, parent, id_tanque, nombre, capacidad, estado, ubicacion, icono=None, ventana_principal=None, fecha_programada=None, color_lote=None, tipo_estanque="Normal"):
        # Determinar borde de acento: color_lote para Normal, fijo para especiales
        if tipo_estanque == "CosechaMaxima":
            _border_color = COLOR_TIPO_COSECHA_MAX
        elif tipo_estanque == "Cosecha":
            _border_color = COLOR_TIPO_COSECHA
        elif color_lote:
            _border_color = color_lote
        else:
            _border_color = COLOR_BORDE
        super().__init__(parent, fg_color=COLOR_BG_TARJETA, corner_radius=10,
                         border_width=2 if (color_lote or tipo_estanque != "Normal") else 1,
                         border_color=_border_color, width=268, height=340)
        self.id_tanque         = id_tanque
        self.nombre            = nombre
        self.capacidad         = capacidad
        self.estado            = estado
        self.ubicacion         = ubicacion
        self.icono             = icono
        self.ventana_principal = ventana_principal
        self.fecha_programada  = fecha_programada
        self.color_lote        = color_lote
        self.tipo_estanque     = tipo_estanque or "Normal"
        self.menu_abierto      = False
        self.pack_propagate(False)
        self.crear_tarjeta()

    def _color_estado(self):
        if self.estado == "Disponible":
            return COLOR_DISPONIBLE, COLOR_DISPONIBLE_BG
        elif self.estado == "Ocupado":
            return COLOR_OCUPADO, COLOR_OCUPADO_BG
        return COLOR_MANTENIMIENTO, COLOR_MANTENIMIENTO_BG

    def _color_acento(self):
        """Color de acento según tipo/lote. Estanques especiales usan color fijo."""
        if self.tipo_estanque == "CosechaMaxima":
            return COLOR_TIPO_COSECHA_MAX
        if self.tipo_estanque == "Cosecha":
            return COLOR_TIPO_COSECHA
        return self.color_lote  # puede ser None

    def crear_tarjeta(self):
        estado_config = {
            "Disponible":  (COLOR_DISPONIBLE,  "DISPONIBLE"),
            "Ocupado":     (COLOR_OCUPADO,     "OCUPADO"),
        }.get(self.estado, (COLOR_MANTENIMIENTO, "MANTENIMIENTO"))
        color_pill, texto_pill = estado_config

        # Franja superior — color de lote si aplica, sino color de estado
        acento = self._color_acento()
        franja_color = acento if acento else color_pill
        ctk.CTkFrame(self, fg_color=franja_color, height=6, corner_radius=0).pack(fill="x")

        # Nombre del estanque
        ctk.CTkLabel(self,
                     text=self.nombre,
                     font=cargar_fuente("Montserrat", 14, "bold"),
                     text_color=COLOR_TEXTO_PRIMARIO,
                     wraplength=220, justify="left", anchor="w"
                     ).pack(fill="x", padx=16, pady=(10, 4))

        # Badge de estado
        ctk.CTkLabel(self,
                     text=f"⬤  {texto_pill}",
                     font=cargar_fuente("Montserrat", 10, "bold"),
                     text_color="white",
                     fg_color=color_pill,
                     corner_radius=14,
                     padx=10, pady=2,
                     ).pack(anchor="w", padx=16, pady=(0, 4))

        # Badge de tipo especial o indicador de lote
        if self.tipo_estanque == "CosechaMaxima":
            ctk.CTkLabel(self,
                         text="🏭  COSECHA MÁXIMA",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white",
                         fg_color=COLOR_TIPO_COSECHA_MAX,
                         corner_radius=14, padx=8, pady=2,
                         ).pack(anchor="w", padx=16, pady=(0, 6))
        elif self.tipo_estanque == "Cosecha":
            ctk.CTkLabel(self,
                         text="🌿  ESTANQUE COSECHA",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white",
                         fg_color=COLOR_TIPO_COSECHA,
                         corner_radius=14, padx=8, pady=2,
                         ).pack(anchor="w", padx=16, pady=(0, 6))
        elif self.color_lote:
            # Pequeño indicador de color de lote para estanques normales con cosecha
            lote_row = ctk.CTkFrame(self, fg_color="transparent")
            lote_row.pack(anchor="w", padx=16, pady=(0, 6))
            ctk.CTkFrame(lote_row, fg_color=self.color_lote,
                         width=12, height=12, corner_radius=6).pack(side="left")
            ctk.CTkLabel(lote_row, text="  Cosecha activa",
                         font=cargar_fuente("Montserrat", 9),
                         text_color=self.color_lote).pack(side="left")
        else:
            ctk.CTkFrame(self, height=6, fg_color="transparent").pack()

        # Aviso si tiene mantenimiento programado
        if self.fecha_programada and self.estado == "Disponible":
            try:
                fecha_prog = self.fecha_programada[:16]
            except Exception:
                fecha_prog = self.fecha_programada
            aviso_frame = ctk.CTkFrame(self, fg_color="#FFF4DC", corner_radius=6,
                                       border_width=1, border_color=COLOR_OCUPADO)
            aviso_frame.pack(fill="x", padx=12, pady=(0, 6))
            ctk.CTkLabel(aviso_frame,
                         text=f"⚠  Mantenimiento programado:\n{fecha_prog}",
                         font=cargar_fuente("Montserrat", 9),
                         text_color=COLOR_OCUPADO,
                         justify="left", wraplength=220).pack(padx=10, pady=6)

        # Separador dorado — 1 solo widget
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=1).pack(fill="x", padx=16, pady=(0, 8))

        # Ícono
        if self.icono:
            ctk.CTkLabel(self, image=self.icono, text="",
                         fg_color="transparent").pack(pady=(0, 6))

        # Info capacidad y ubicación — label en bold + valor normal
        capa_row = ctk.CTkFrame(self, fg_color="transparent")
        capa_row.pack(fill="x", padx=16, pady=1)
        ctk.CTkLabel(capa_row, text="Capacidad:",
                     font=cargar_fuente("Montserrat", 10, "bold"),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     anchor="w").pack(side="left")
        ctk.CTkLabel(capa_row, text=f"{self.capacidad} m³",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     anchor="w").pack(side="left", padx=(4, 0))

        ubi_row = ctk.CTkFrame(self, fg_color="transparent")
        ubi_row.pack(fill="x", padx=16, pady=(1, 8))
        ctk.CTkLabel(ubi_row, text="Ubicación:",
                     font=cargar_fuente("Montserrat", 10, "bold"),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     anchor="w").pack(side="left")
        ctk.CTkLabel(ubi_row, text=self.ubicacion or "—",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     wraplength=170, anchor="w").pack(side="left", padx=(4, 0))

        # Separador
        ctk.CTkFrame(self, fg_color=COLOR_BORDE, height=1).pack(fill="x", padx=16, pady=(0, 8))

        # Botón acciones
        self.btn_estado = ctk.CTkButton(
            self, text="Acciones  ▾", command=self.toggle_menu,
            height=34, width=210,
            font=cargar_fuente("Montserrat", 11, "bold"),
            fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
            text_color="white", corner_radius=8,
        )
        self.btn_estado.pack(padx=16, pady=(0, 12))

        self._popup_menu = None   # referencia al Toplevel del menú

    def _get_opciones_menu(self):
        if self.estado == "Disponible":
            if self.fecha_programada:
                # Programado: solo puede cancelar programación
                return [("Cancelar programación", self._cancelar_programacion)]
            return [("Asignar alevines", self.asignar_alevines),
                    ("Programar mantenimiento", self.programar_mantenimiento),
                    ("🗑  Eliminar estanque", self.eliminar_estanque)]
        elif self.estado == "Ocupado":
            return [("Ver detalles", self.ver_detalles),
                    ("Prueba de inocuidad", self.abrir_inocuidad),
                    ("Registrar incidencia", self.registrar_incidencia_menu),
                    ("Mover peces", self.mover_peces),
                    ("Registrar cosecha", self.registrar_cosecha)]
        else:
            return [("Ver historial", self.ver_historial),
                    ("Finalizar mantenimiento", self.finalizar_mantenimiento)]

    def _cancelar_programacion(self):
        self.toggle_menu()
        if messagebox.askyesno("Cancelar programación",
                               "¿Deseas cancelar el mantenimiento programado para este estanque?"):
            if cancelar_programacion_db(self.id_tanque):
                if self.ventana_principal:
                    self.ventana_principal.mostrar_pantalla_inicial()

    def crear_menu(self):
        pass  # ya no se usa, las opciones se generan en _get_opciones_menu

    def toggle_menu(self):
        import tkinter as tk

        # Cerrar popup si ya está abierto
        if self._popup_menu is not None:
            try:
                self._popup_menu.destroy()
            except Exception:
                pass
            self._popup_menu = None
            self.menu_abierto = False
            return

        # Calcular posición justo en el momento de abrir
        try:
            self.update_idletasks()
            btn_x = self.btn_estado.winfo_rootx()
            btn_y = self.btn_estado.winfo_rooty()
            btn_w = self.btn_estado.winfo_width()
            btn_h = self.btn_estado.winfo_height()
            scr_h = self.winfo_screenheight()
        except Exception:
            return

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.configure(bg=COLOR_BG_TARJETA)
        popup.withdraw()

        frame = ctk.CTkFrame(popup, fg_color=COLOR_BG_TARJETA,
                             corner_radius=8, border_width=1,
                             border_color=COLOR_BORDE)
        frame.pack(padx=1, pady=1)

        fuente_menu = cargar_fuente("Montserrat", 11)
        vp = self.ventana_principal
        _ejecutando = [False]   # flag para evitar doble ejecución

        def _cerrar_popup():
            if self._popup_menu is popup:
                self._popup_menu = None
                self.menu_abierto = False
            try:
                popup.destroy()
            except Exception:
                pass

        for texto, comando in self._get_opciones_menu():
            def _cmd(c=comando, _vp=vp):
                if _ejecutando[0]:
                    return
                _ejecutando[0] = True
                # Cerrar el popup ANTES de ejecutar el comando
                _cerrar_popup()
                if _vp:
                    _vp._pausar_scroll_global()
                # Ejecutar el comando con after(1) para que tkinter
                # termine de procesar el click antes de abrir el modal
                self.after(1, c)
            es_eliminar = "Eliminar" in texto
            ctk.CTkButton(frame, text=texto, command=_cmd,
                          height=36, width=btn_w, font=fuente_menu,
                          fg_color="transparent",
                          hover_color="#FDECEA" if es_eliminar else "#EEF3F9",
                          text_color="#C0392B" if es_eliminar else COLOR_TEXTO_PRIMARIO,
                          anchor="w",
                          corner_radius=4).pack(fill="x", padx=4, pady=2)

        popup.update_idletasks()
        popup_h = popup.winfo_reqheight()

        espacio_abajo = scr_h - (btn_y + btn_h)
        if espacio_abajo >= popup_h or espacio_abajo >= btn_y:
            y_final = btn_y + btn_h
        else:
            y_final = btn_y - popup_h

        popup.wm_geometry(f"+{btn_x}+{y_final}")
        popup.deiconify()

        # Cerrar con click fuera — usar binding en la ventana raíz
        def _click_fuera(event):
            try:
                # Si el click fue dentro del popup, ignorar
                px1, py1 = popup.winfo_rootx(), popup.winfo_rooty()
                px2 = px1 + popup.winfo_width()
                py2 = py1 + popup.winfo_height()
                if px1 <= event.x_root <= px2 and py1 <= event.y_root <= py2:
                    return
                _cerrar_popup()
            except Exception:
                _cerrar_popup()

        # Bind en la ventana principal para detectar clicks fuera
        raiz = self.winfo_toplevel()
        bind_id = raiz.bind("<Button-1>", _click_fuera, add="+")

        def _cleanup():
            try:
                raiz.unbind("<Button-1>", bind_id)
            except Exception:
                pass

        popup.bind("<Destroy>", lambda e: _cleanup())

        self._popup_menu = popup
        self.menu_abierto = True

    def asignar_alevines(self):
        self.toggle_menu()
        if not validar_estanque_disponible(self.id_tanque):
            return
        if self.ventana_principal:
            self.ventana_principal.abrir_modal_asignar_alevines(self.id_tanque, self.nombre)

    def programar_mantenimiento(self):
        self.toggle_menu()
        ModalProgramarMantenimiento(self.ventana_principal, self.id_tanque, self.nombre)

    def ver_detalles(self):
        self.toggle_menu()
        if self.ventana_principal:
            modal = ModalVerDetalles(self.ventana_principal, self.id_tanque, self.nombre)
            self.ventana_principal.wait_window(modal)
            self.ventana_principal._reanudar_scroll_global()

    def abrir_inocuidad(self):
        self.toggle_menu()
        datos_lote = self.obtener_datos_lote()
        if self.ventana_principal and datos_lote:
            modal = ModalInocuidad(
                self.ventana_principal,
                id_lote=datos_lote["id_lote"],
                nombre_tanque=self.nombre,
                no_lote=datos_lote["no_lote"],
            )
            self.ventana_principal.wait_window(modal)
        else:
            messagebox.showwarning("Sin datos", "No se encontraron datos del lote para este estanque")

    def mover_peces(self):
        self.toggle_menu()
        # Validar que el estanque origen no tenga mantenimiento programado o activo
        if not self._validar_origen_para_traslado():
            return
        datos = self.obtener_datos_lote()
        if self.ventana_principal and datos:
            modal = ModalMoverPeces(
                self.ventana_principal,
                id_tanque=self.id_tanque,
                nombre_tanque=self.nombre,
                datos_lote=datos,
            )
            self.ventana_principal.wait_window(modal)
            self.ventana_principal._reanudar_scroll_global()
            if getattr(modal, "exitoso", False):
                self.ventana_principal.mostrar_pantalla_inicial()
        else:
            messagebox.showwarning("Sin datos", "No se encontraron datos del lote para este estanque")

    def _validar_origen_para_traslado(self):
        """Valida que el estanque origen no tenga mantenimiento programado ni activo."""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""SELECT estado_actual, fecha_programada_mantenimiento
                FROM tanques_fisicos WHERE id_tanque=?""", (self.id_tanque,))
            row = cursor.fetchone()
            if not row:
                return True
            estado, fecha_prog = row
            if estado == "Mantenimiento":
                messagebox.showerror("Acción denegada",
                    "Este estanque está en proceso de mantenimiento.\n"
                    "Debe finalizar el mantenimiento antes de realizar traslados.")
                return False
            if fecha_prog is not None:
                from datetime import datetime as dt
                fecha_prog_dt = dt.strptime(fecha_prog, "%Y-%m-%d %H:%M:%S")
                if fecha_prog_dt > dt.now():
                    messagebox.showerror("Acción denegada",
                        f"Este estanque tiene mantenimiento programado para:\n"
                        f"{fecha_prog[:16]}\n\n"
                        f"Debe cancelar la programación antes de realizar traslados.")
                    return False
            return True
        except Exception as e:
            print(f"Error validando origen: {e}")
            return True

    def registrar_incidencia_menu(self):
        self.toggle_menu()
        datos = self.obtener_datos_lote()
        if self.ventana_principal and datos:
            modal = ModalIncidencia(
                self.ventana_principal,
                id_lote=datos["id_lote"],
                nombre_tanque=self.nombre,
                no_lote=datos["no_lote"],
            )
            self.ventana_principal.wait_window(modal)
        else:
            messagebox.showwarning("Sin datos", "No se encontraron datos del lote")

    def registrar_cosecha(self):
        self.toggle_menu()
        datos_lote = self.obtener_datos_lote()
        if self.ventana_principal and datos_lote:
            modal = ModalRegistrarCosecha(self.ventana_principal, self.id_tanque, self.nombre,
                                         datos_lote["id_lote"], datos_lote)
            self.ventana_principal.wait_window(modal)
            self.ventana_principal._reanudar_scroll_global()
            if modal.exitosa:
                self.ventana_principal.mostrar_pantalla_inicial()
        else:
            messagebox.showwarning("Sin datos", "No se encontraron datos del lote para este estanque")

    def obtener_datos_lote(self):
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""SELECT lp.id_lote, lp.cantidad_actual, lp.etapa_actual,
                oci.no_lote_proveedor, hm.gramaje_inicial, hm.gramaje_final, lp.fecha_inicio_lote
                FROM lotes_produccion lp
                JOIN orden_compra_inicial oci ON lp.id_orden_origen = oci.id_orden
                JOIN historial_movimientos hm ON lp.id_lote = hm.id_lote
                WHERE hm.id_tanque_destino = ? AND lp.status = 'Activo'
                ORDER BY hm.fecha_movimiento DESC LIMIT 1""", (self.id_tanque,))
            resultado = cursor.fetchone()
        
            if resultado:
                return {
                    "id_lote":          resultado[0],
                    "cantidad_actual":  resultado[1],
                    "etapa_actual":     resultado[2],   # ModalMoverPeces
                    "etapa":            resultado[2],   # ModalRegistrarCosecha
                    "no_lote_proveedor": resultado[3],  # ModalInocuidad viejo
                    "no_lote":          resultado[3],   # ModalInocuidad nuevo
                    "gramaje_inicial":  resultado[4],
                    "gramaje":          resultado[4],   # ModalMoverPeces
                    "gramaje_actual":   resultado[5],
                    "fecha_inicio":     resultado[6].split(" ")[0] if resultado[6] else "N/A",
                }
            return None
        except Exception as e:
            print(f"Error obteniendo datos del lote: {e}")
            return None

    def ver_historial(self):
        self.toggle_menu()
        if self.ventana_principal:
            modal = ModalHistorialEstanque(self.ventana_principal, self.id_tanque, self.nombre)
            self.ventana_principal.wait_window(modal)
            self.ventana_principal._reanudar_scroll_global()

    def eliminar_estanque(self):
        self.toggle_menu()
        if not self.ventana_principal:
            return
        # Verificar si puede eliminarse
        puede, resultado = puede_eliminar_estanque_db(self.id_tanque)
        if not puede:
            messagebox.showerror("No se puede eliminar", resultado)
            return
        # Doble confirmación — primero aviso general
        confirmado = messagebox.askyesno(
            "¿Eliminar estanque?",
            (f"Estás a punto de eliminar el estanque:\n\n"
             f"  \U0001f4e6  {self.nombre}\n\n"
             f"Esta acción es PERMANENTE e irreversible.\n"
             f"El estanque será borrado del sistema.\n\n"
             f"¿Estás seguro de que deseas eliminarlo?"),
            icon="warning"
        )
        if not confirmado:
            return
        # Segunda confirmación más explícita
        confirmado2 = messagebox.askyesno(
            "Confirmar eliminación definitiva",
            (f"\u26a0  ÚLTIMA CONFIRMACIÓN\n\n"
             f"El estanque '{self.nombre}' será eliminado permanentemente.\n\n"
             f"¿Confirmas la eliminación?"),
            icon="warning"
        )
        if not confirmado2:
            return
        if eliminar_estanque_db(self.id_tanque):
            messagebox.showinfo(
                "Estanque eliminado",
                f"El estanque '{self.nombre}' fue eliminado correctamente."
            )
            self.ventana_principal.mostrar_pantalla_inicial()
        else:
            messagebox.showerror("Error", "No se pudo eliminar el estanque. Intenta de nuevo.")

    def finalizar_mantenimiento(self):
        self.toggle_menu()
        if not self.ventana_principal:
            return

        texto = (
            "Asegúrate de que este contenedor esté totalmente limpio, revisado y listo para volver a operar. "
            "Si confirmas, el estanque cambiará a DISPONIBLE inmediatamente, incluso si todavía no han pasado las 48 horas de mantenimiento.\n\n"
            "¿Estás seguro de que deseas continuar?"
        )
        confirmado = messagebox.askyesno(
            "Finalizar mantenimiento — Confirmar",
            texto,
            icon="warning"
        )
        if not confirmado:
            return

        if finalizar_mantenimiento_db(self.id_tanque):
            messagebox.showinfo(
                "Mantenimiento finalizado",
                f"El estanque {self.nombre} ya está disponible. Verifica físicamente antes de asignar alevines."
            )
            self.ventana_principal.mostrar_pantalla_inicial()




# ============================================
# MODAL VER DETALLES DEL LOTE
# ============================================
class ModalVerDetalles(ctk.CTkToplevel):
    """
    Pantalla de detalle full-screen con diseño tipo 'dashboard report':
    - Header oscuro con datos del lote
    - Sección superior: info general (proveedor + compra)
    - Sección inferior: tarjetas individuales por estanque en scroll horizontal
    - Footer con total y botón Cerrar
    """
    def __init__(self, parent, id_tanque, nombre_tanque):
        super().__init__(parent)
        self.title(f"Detalle del Lote — {nombre_tanque}")
        self.geometry("1100x720")
        self.minsize(900, 600)
        self.resizable(True, True)
        self.configure(fg_color="#0D1B2A")
        self.transient(parent)
        self.grab_set()

        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-1100)//2}+{(sh-720)//2}")

        self._nombre_tanque_origen = nombre_tanque
        # FIX: setear _origen_id ANTES de llamar _construir para que
        # el resaltado dorado (◀ este) funcione desde la primera apertura
        self._origen_id = id_tanque

        datos = obtener_detalle_lote_por_tanque(id_tanque)
        if not datos:
            ctk.CTkLabel(self, text="No se encontraron datos para este estanque.",
                         font=cargar_fuente("Montserrat", 14),
                         text_color="white").pack(expand=True)
            crear_boton_primario(self, "Cerrar", self.destroy, width=120).pack(pady=20)
            return

        self._construir(datos, nombre_tanque)

    # ------------------------------------------------------------------
    def _construir(self, d, nombre_tanque):
        # ── HEADER ───────────────────────────────────────────────────────
        header = ctk.CTkFrame(self, fg_color="#0A1628", height=72, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=28, fill="y")

        ctk.CTkLabel(left,
                     text="DETALLE DEL LOTE DE PRODUCCIÓN",
                     font=cargar_fuente("Montserrat", 11, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(14, 0))
        ctk.CTkLabel(left,
                     text=f"Cert. {d['no_lote']}   ·   Factura {d['no_factura']}   ·   {d['proveedor']}",
                     font=cargar_fuente("Montserrat", 16, "bold"),
                     text_color="white").pack(anchor="w")

        # Botones derecha
        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right", padx=28, fill="y")
        ctk.CTkButton(right, text="✕  Cerrar", command=self.destroy,
                      width=110, height=36,
                      fg_color="#1B3A6B", hover_color="#2D5AA0",
                      text_color="white",
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      corner_radius=6).pack(side="right", pady=18)
        ctk.CTkButton(right, text="🌳  Árbol de producción",
                      command=lambda: self._abrir_arbol(d),
                      width=200, height=36,
                      fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                      border_width=1, border_color=COLOR_ACENTO_DORADO,
                      text_color="white",
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      corner_radius=6).pack(side="right", padx=(0,8), pady=18)

        # Línea dorada
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        # ── CUERPO SCROLLABLE ────────────────────────────────────────────
        body_scroll = ctk.CTkScrollableFrame(
            self, fg_color="#0D1B2A",
            scrollbar_button_color="#1B3A6B",
            scrollbar_button_hover_color="#2D5AA0",
        )
        body_scroll.pack(fill="both", expand=True, padx=0, pady=0)

        body = ctk.CTkFrame(body_scroll, fg_color="transparent")
        body.pack(fill="x", padx=32, pady=24)

        # ── BLOQUE INFORMACIÓN GENERAL ───────────────────────────────────
        ctk.CTkLabel(body,
                     text="INFORMACIÓN GENERAL",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(0, 10))

        # Usamos pack para ambas cards lado a lado — evita mezclar grid+pack
        info_row = ctk.CTkFrame(body, fg_color="transparent")
        info_row.pack(fill="x")

        # Card proveedor
        outer_prov, inner_prov = self._card(info_row, "DATOS DEL PROVEEDOR")
        outer_prov.pack(side="left", fill="both", expand=True, padx=(0, 8))
        for lbl, val in [
            ("Empresa",   d["proveedor"]),
            ("Contacto",  d["contacto"]),
            ("Teléfono",  d["telefono"]),
            ("Email",     d["email"]),
        ]:
            self._fila_dato(inner_prov, lbl, val)

        # Card compra
        outer_compra, inner_compra = self._card(info_row, "DATOS DE LA COMPRA")
        outer_compra.pack(side="left", fill="both", expand=True, padx=(8, 0))
        costo_str = (f"${d['costo_total']:,.2f}" if d["costo_total"] else "—")
        for lbl, val, resaltar in [
            ("No. Factura",       d["no_factura"],          False),
            ("Cert. Sanidad",     d["no_lote"],             False),
            ("Fecha de compra",   d["fecha_compra"],        False),
            ("Total comprado",    f"{d['total_comprado']:,} peces", True),
            ("Costo total",       costo_str,                False),
        ]:
            self._fila_dato(inner_compra, lbl, val, resaltar=resaltar)

        # Divisor con etiqueta
        self._divisor_seccion(body, "ASIGNACIÓN POR ESTANQUE")

        # ── TARJETAS DE ESTANQUES ─────────────────────────────────────────
        lotes = d["lotes"]

        # Separar normales vs cosecha
        lotes_normales = [l for l in lotes
                          if l.get("tipo_estanque", "") not in ("Cosecha", "CosechaMaxima")]
        lotes_cosecha  = [l for l in lotes
                          if l.get("tipo_estanque", "") in ("Cosecha", "CosechaMaxima")]

        # Grid de tarjetas estándar (solo estanques normales, 4 por fila)
        filas_frames = []
        for idx, lote in enumerate(lotes_normales):
            if idx % 4 == 0:
                fila_frame = ctk.CTkFrame(body, fg_color="transparent")
                fila_frame.pack(fill="x", pady=(0, 0))
                filas_frames.append(fila_frame)
            es_este = (lote["id_tanque"] == self._id_tanque_origen)
            tarj = self._tarjeta_estanque(filas_frames[-1], idx + 1, lote, es_este)
            tarj.pack(side="left", padx=10, pady=10, anchor="n")

        # Sección separada para estanques de cosecha
        if lotes_cosecha:
            self._seccion_estanques_cosecha(body, lotes_cosecha,
                                            offset=len(lotes_normales))

        # ── SECCIÓN INOCUIDAD ────────────────────────────────────────────
        self._seccion_inocuidad(body, lotes)

        # ── SECCIÓN INCIDENCIAS ──────────────────────────────────────────
        self._seccion_incidencias(body, lotes)

        # ── FOOTER TOTALES ───────────────────────────────────────────────
        self._footer(body, lotes, d["total_comprado"])

    # ------------------------------------------------------------------
    # Helpers de construcción
    # ------------------------------------------------------------------
    @property
    def _id_tanque_origen(self):
        # Alias de compatibilidad — ahora siempre se setea en __init__
        return getattr(self, "_origen_id", -1)

    def _card(self, parent, titulo):
        """Crea una card oscura con título dorado.
        Retorna (outer, inner): outer se coloca en el padre, inner recibe los datos."""
        outer = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                             border_width=1, border_color="#1E3A5F")
        ctk.CTkLabel(outer,
                     text=titulo,
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=18, pady=(14, 4))
        ctk.CTkFrame(outer, fg_color="#1E3A5F", height=1, corner_radius=0).pack(fill="x", padx=14)
        inner = ctk.CTkFrame(outer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=18, pady=(8, 16))
        return outer, inner

    def _fila_dato(self, parent, label, valor, resaltar=False):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=3)
        ctk.CTkLabel(row, text=label,
                     font=cargar_fuente("Montserrat", 10),
                     text_color="#7A9BBF",
                     width=130, anchor="w").pack(side="left")
        color_val = COLOR_ACENTO_DORADO if resaltar else "white"
        fuente_val = cargar_fuente("Montserrat", 11, "bold") if resaltar else cargar_fuente("Montserrat", 11)
        ctk.CTkLabel(row, text=str(valor),
                     font=fuente_val,
                     text_color=color_val,
                     anchor="w").pack(side="left")

    def _divisor_seccion(self, parent, texto):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=(28, 16))
        ctk.CTkLabel(frame, text=texto,
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(side="left")
        ctk.CTkFrame(frame, fg_color="#1E3A5F", height=1, corner_radius=0).pack(
            side="left", fill="x", expand=True, padx=(14, 0), pady=6)

    def _seccion_estanques_cosecha(self, parent, lotes_cosecha, offset=0):
        """
        Sección compacta para estanques de Cosecha / CosechaMaxima.
        Muestra mini-cards horizontales con total + desglose de orígenes
        en formato de tabla ligera, separada visualmente de las tarjetas normales.
        """
        # Separador de sección
        sep = ctk.CTkFrame(parent, fg_color="transparent")
        sep.pack(fill="x", pady=(18, 8), padx=10)
        ctk.CTkLabel(sep,
                     text="ESTANQUES DE COSECHA",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_TIPO_COSECHA).pack(side="left")
        ctk.CTkFrame(sep, fg_color=COLOR_TIPO_COSECHA, height=1).pack(
            side="left", fill="x", expand=True, padx=(10, 0), pady=5)

        # Contenedor horizontal de mini-cards
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(0, 8))

        for idx, lote in enumerate(lotes_cosecha):
            tipo_est  = lote.get("tipo_estanque", "Cosecha")
            es_max    = tipo_est == "CosechaMaxima"
            color_tip = COLOR_TIPO_COSECHA_MAX if es_max else COLOR_TIPO_COSECHA
            emoji_tip = "🏭" if es_max else "🌿"
            label_tip = "COSECHA MÁX." if es_max else "COSECHA MÍN."
            desglose  = lote.get("desglose", [])
            total     = lote["cantidad"]
            num       = offset + idx + 1

            # ── Mini-card ────────────────────────────────────────────────
            card = ctk.CTkFrame(row,
                                fg_color="#0D1E0E" if es_max else "#0B1C10",
                                corner_radius=10, border_width=2,
                                border_color=color_tip)
            card.pack(side="left", padx=(0, 14), anchor="n")

            # Header mini — 2 líneas: tipo arriba, número+nombre abajo
            hdr = ctk.CTkFrame(card, fg_color=color_tip, corner_radius=0)
            hdr.pack(fill="x")
            ctk.CTkLabel(hdr,
                         text=f"  {emoji_tip}  {label_tip}",
                         font=cargar_fuente("Montserrat", 7, "bold"),
                         text_color="white").pack(anchor="w", padx=4, pady=(6, 0))
            ctk.CTkLabel(hdr,
                         text=f"  #{num}  {lote['nombre_tanque']}",
                         font=cargar_fuente("Montserrat", 11, "bold"),
                         text_color="white",
                         wraplength=220, justify="left").pack(anchor="w", padx=4, pady=(0, 6))

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(padx=14, pady=10)

            # Total grande
            ctk.CTkLabel(inner,
                         text=f"{total:,}",
                         font=cargar_fuente("Montserrat", 28, "bold"),
                         text_color="white").pack()
            ctk.CTkLabel(inner,
                         text="peces en este estanque",
                         font=cargar_fuente("Montserrat", 8),
                         text_color="#7A9BBF").pack(pady=(0, 8))

            # Tabla de desglose
            if desglose:
                # Cabecera tabla
                hdr_t = ctk.CTkFrame(inner, fg_color="transparent")
                hdr_t.pack(fill="x")
                ctk.CTkLabel(hdr_t, text="ORIGEN",
                             font=cargar_fuente("Montserrat", 7, "bold"),
                             text_color=color_tip, width=110, anchor="w").pack(side="left")
                ctk.CTkLabel(hdr_t, text="CANT.",
                             font=cargar_fuente("Montserrat", 7, "bold"),
                             text_color=color_tip, width=50, anchor="e").pack(side="right")
                ctk.CTkLabel(hdr_t, text="%",
                             font=cargar_fuente("Montserrat", 7, "bold"),
                             text_color=color_tip, width=34, anchor="e").pack(side="right")
                ctk.CTkFrame(inner, fg_color=color_tip, height=1).pack(fill="x", pady=(2, 4))

                for nombre_orig, cant_orig in desglose:
                    pct = (cant_orig / total * 100) if total > 0 else 0

                    fila = ctk.CTkFrame(inner, fg_color="transparent")
                    fila.pack(fill="x", pady=1)
                    ctk.CTkLabel(fila,
                                 text=nombre_orig,
                                 font=cargar_fuente("Montserrat", 9),
                                 text_color="white",
                                 width=110, anchor="w").pack(side="left")
                    ctk.CTkLabel(fila,
                                 text=f"{pct:.0f}%",
                                 font=cargar_fuente("Montserrat", 9),
                                 text_color="#7A9BBF",
                                 width=34, anchor="e").pack(side="right")
                    ctk.CTkLabel(fila,
                                 text=f"{cant_orig:,}",
                                 font=cargar_fuente("Montserrat", 9, "bold"),
                                 text_color=color_tip,
                                 width=50, anchor="e").pack(side="right")

                # Línea total
                ctk.CTkFrame(inner, fg_color="#1A3A1A", height=1).pack(fill="x", pady=(4, 2))
                tot_row = ctk.CTkFrame(inner, fg_color="transparent")
                tot_row.pack(fill="x")
                ctk.CTkLabel(tot_row, text="TOTAL",
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color="white", width=110, anchor="w").pack(side="left")
                ctk.CTkLabel(tot_row, text="100%",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#7A9BBF", width=34, anchor="e").pack(side="right")
                ctk.CTkLabel(tot_row,
                             text=f"{total:,}",
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color="white", width=50, anchor="e").pack(side="right")

            # ── Indicador de capacidad del estanque ──────────────────────
            cap_m3   = lote.get("capacidad_m3", 0)
            max_peces = int(cap_m3 * DENSIDAD_LIMITE_PELIGRO) if cap_m3 > 0 else 0
            opt_peces = int(cap_m3 * DENSIDAD_LIMITE_ADVERTENCIA) if cap_m3 > 0 else 0
            restantes = max(0, max_peces - total)
            pct_ocup  = min(100, (total / max_peces * 100)) if max_peces > 0 else 0

            if cap_m3 > 0:
                ctk.CTkFrame(inner, fg_color="#1A3A1A", height=1).pack(fill="x", pady=(10, 6))

                # Título sección
                ctk.CTkLabel(inner,
                             text="CAPACIDAD DEL ESTANQUE",
                             font=cargar_fuente("Montserrat", 7, "bold"),
                             text_color=color_tip).pack(anchor="w")

                # Barra de llenado
                bar_cont = ctk.CTkFrame(inner, fg_color="#1A2E1A", height=16, corner_radius=6)
                bar_cont.pack(fill="x", pady=(4, 2))
                bar_cont.pack_propagate(False)
                if pct_ocup > 0:
                    # Color: verde=ok, amarillo=advertencia, rojo=lleno/peligro
                    if pct_ocup >= 100:
                        bcolor = "#E74C3C"
                    elif pct_ocup >= 70:
                        bcolor = "#F39C12"
                    else:
                        bcolor = color_tip
                    bar_f = ctk.CTkFrame(bar_cont, fg_color=bcolor,
                                         height=16, corner_radius=6)
                    bar_f.place(relx=0, rely=0,
                                relwidth=min(pct_ocup / 100, 1.0), relheight=1)

                # Porcentaje ocupado
                row_pct = ctk.CTkFrame(inner, fg_color="transparent")
                row_pct.pack(fill="x", pady=(2, 0))
                ctk.CTkLabel(row_pct,
                             text=f"{pct_ocup:.0f}% ocupado",
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color="#E74C3C" if pct_ocup >= 100
                                        else "#F39C12" if pct_ocup >= 70
                                        else color_tip).pack(side="left")
                ctk.CTkLabel(row_pct,
                             text=f"{total:,} / {max_peces:,}",
                             font=cargar_fuente("Montserrat", 8),
                             text_color="#7A9BBF").pack(side="right")

                # Mensaje de estado
                if pct_ocup >= 100:
                    msg_cap = (f"🚫  ESTANQUE LLENO — no puede recibir más alevines.\n"
                               f"    Capacidad máxima: {max_peces:,} peces ({cap_m3} m³)")
                    msg_color = "#E74C3C"
                elif pct_ocup >= 70:
                    msg_cap = (f"⚠️  Densidad alta — quedan ≈ {restantes:,} espacios\n"
                               f"    ({100 - pct_ocup:.0f}% restante antes del límite).")
                    msg_color = "#F39C12"
                else:
                    msg_cap = (f"✅  Capacidad disponible: ≈ {restantes:,} peces más\n"
                               f"    ({100 - pct_ocup:.0f}% restante · cap. {cap_m3} m³).")
                    msg_color = color_tip

                ctk.CTkLabel(inner,
                             text=msg_cap,
                             font=cargar_fuente("Montserrat", 8),
                             text_color=msg_color,
                             wraplength=190, justify="left").pack(anchor="w", pady=(4, 0))

            # Meta info
            ctk.CTkFrame(inner, fg_color="#1A3A1A", height=1).pack(fill="x", pady=(8, 4))
            for lbl, val in [("Ubicación", lote["ubicacion"]),
                              ("Estado",    lote["status"])]:
                r = ctk.CTkFrame(inner, fg_color="transparent")
                r.pack(fill="x", pady=1)
                ctk.CTkLabel(r, text=lbl,
                             font=cargar_fuente("Montserrat", 8),
                             text_color="#5A7A9A", width=70, anchor="w").pack(side="left")
                ctk.CTkLabel(r, text=val,
                             font=cargar_fuente("Montserrat", 8, "bold"),
                             text_color=COLOR_DISPONIBLE if val == "Activo" else "#7A9BBF",
                             anchor="w").pack(side="left")

    def _tarjeta_estanque(self, parent, numero, lote, es_origen):
        """Tarjeta estándar para estanques normales."""
        # ── Tarjeta estándar ───────────────────────────────────────────
        borde   = COLOR_ACENTO_DORADO if es_origen else "#1E3A5F"
        fondo   = "#1A2E45" if es_origen else "#132338"
        w, h    = 240, 310

        outer = ctk.CTkFrame(parent, fg_color=fondo, corner_radius=10,
                             border_width=2 if es_origen else 1,
                             border_color=borde, width=w, height=h)
        outer.pack_propagate(False)

        etapa_color = {
            "Alevinaje":  "#A78BFA",
            "Preengorda": "#4FC3F7",
            "Engorda":    COLOR_ACENTO_DORADO,
            "Cosecha":    COLOR_DISPONIBLE,
        }.get(lote["etapa"], "#7A9BBF")

        top = ctk.CTkFrame(outer, fg_color="#0D1B2A" if not es_origen else "#1B3A6B",
                           height=40, corner_radius=0)
        top.pack(fill="x")
        top.pack_propagate(False)

        ctk.CTkLabel(top,
                     text=f"  #{numero}  {lote['nombre_tanque']}",
                     font=cargar_fuente("Montserrat", 11, "bold"),
                     text_color=COLOR_ACENTO_DORADO if es_origen else "white").pack(side="left", pady=10)

        if es_origen:
            ctk.CTkLabel(top, text="◀ este  ",
                         font=cargar_fuente("Montserrat", 9),
                         text_color=COLOR_ACENTO_DORADO).pack(side="right", pady=10)

        body = ctk.CTkFrame(outer, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=10)

        ctk.CTkLabel(body,
                     text=f"{lote['cantidad']:,}",
                     font=cargar_fuente("Montserrat", 32, "bold"),
                     text_color="white").pack(pady=(6, 0))
        ctk.CTkLabel(body,
                     text="peces asignados",
                     font=cargar_fuente("Montserrat", 9),
                     text_color="#7A9BBF").pack()

        ctk.CTkFrame(body, fg_color="#1E3A5F", height=1).pack(fill="x", pady=(10, 8))

        for lbl, val, color in [
            ("Gramaje inicial",  f"{lote['gramaje']} g",    "white"),
            ("Etapa",            lote["etapa"],             etapa_color),
            ("Fecha ingreso",    lote["fecha_inicio"],      "white"),
            ("Ubicación",        lote["ubicacion"],         "#7A9BBF"),
            ("Estado",           lote["status"],            COLOR_DISPONIBLE if lote["status"]=="Activo" else "#7A9BBF"),
        ]:
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=1)
            ctk.CTkLabel(row, text=lbl,
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#5A7A9A", width=92, anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=str(val),
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color=color, anchor="w").pack(side="left")

        if lote["observaciones"] and lote["observaciones"] != "—":
            ctk.CTkFrame(body, fg_color="#1E3A5F", height=1).pack(fill="x", pady=(8, 4))
            ctk.CTkLabel(body,
                         text=lote["observaciones"],
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#7A9BBF",
                         wraplength=200, justify="left").pack(anchor="w")

        return outer


    def _abrir_arbol(self, d):
        """Abre el modal de árbol de producción."""
        if d.get("lotes"):
            id_lote_ref = d["lotes"][0].get("id_lote_real") or self._origen_id
        else:
            id_lote_ref = self._origen_id
        modal = ModalArbolLote(self, id_lote_ref,
                               titulo_lote=f"Lote {d['no_lote']} — {d['proveedor']}")
        self.wait_window(modal)

    def _seccion_inocuidad(self, parent, lotes):
        """
        Sección de inocuidad en Ver Detalles.
        Muestra una fila resumen por estanque con su último dictamen
        y un botón para abrir el historial completo + registro.
        """
        self._divisor_seccion(parent, "PRUEBAS DE INOCUIDAD")

        DICTAMEN_COLORES = {
            "Apto para consumo":                  ("#1A7A4A", "#E8F5EE"),
            "No apto para consumo":               ("#B02020", "#FDE8E8"),
            "En proceso / Pendiente resultado":   ("#C07A00", "#FFF4DC"),
            "Condicional (requiere tratamiento)": ("#2D5AA0", "#E8EEF5"),
        }

        # ── Tabla resumen grupal ─────────────────────────────────────────
        tabla = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                             border_width=1, border_color="#1E3A5F")
        tabla.pack(fill="x", pady=(0, 16))

        # Encabezado de tabla
        hdr = ctk.CTkFrame(tabla, fg_color="#0A1628", corner_radius=0, height=34)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        for txt, w in [("Estanque", 180), ("Pruebas", 70),
                       ("Último dictamen", 260), ("Última fecha", 110), ("", 160)]:
            ctk.CTkLabel(hdr, text=txt,
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color=COLOR_ACENTO_DORADO,
                         width=w, anchor="w").pack(side="left", padx=(14 if w==180 else 4, 0), pady=8)

        # Filas por estanque
        for idx, lote in enumerate(lotes):
            id_lote = lote.get("id_lote_real")
            if not id_lote:
                continue
            pruebas = obtener_pruebas_inocuidad(id_lote)
            n_pruebas   = len(pruebas)
            ultima      = pruebas[0] if pruebas else None
            dictamen    = ultima["dictamen"] if ultima else "—"
            fecha_ult   = ultima["fecha"]    if ultima else "—"
            color_d, bg_d = DICTAMEN_COLORES.get(dictamen, ("#7A9BBF", "#1A2E45"))

            bg_fila = "#1A2E45" if idx % 2 == 0 else "#132338"
            fila = ctk.CTkFrame(tabla, fg_color=bg_fila, corner_radius=0)
            fila.pack(fill="x")

            # Nombre estanque
            ctk.CTkLabel(fila, text=lote["nombre_tanque"],
                         font=cargar_fuente("Montserrat", 10, "bold"),
                         text_color="white", width=180, anchor="w").pack(side="left", padx=(14, 4), pady=10)

            # Cantidad de pruebas
            ctk.CTkLabel(fila, text=str(n_pruebas),
                         font=cargar_fuente("Montserrat", 10, "bold"),
                         text_color="#4FC3F7", width=70, anchor="w").pack(side="left", padx=4, pady=10)

            # Dictamen pill
            pill_frame = ctk.CTkFrame(fila, fg_color="transparent", width=260)
            pill_frame.pack(side="left", padx=4, pady=6)
            pill_frame.pack_propagate(False)
            if dictamen != "—":
                pill = ctk.CTkFrame(pill_frame, fg_color=bg_d, corner_radius=10)
                pill.pack(anchor="w", pady=2)
                ctk.CTkLabel(pill,
                             text=f"  ⬤  {dictamen}  ",
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color=color_d).pack(padx=4, pady=3)
            else:
                ctk.CTkLabel(pill_frame, text="Sin pruebas",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A").pack(anchor="w", pady=6)

            # Fecha
            ctk.CTkLabel(fila, text=fecha_ult,
                         font=cargar_fuente("Montserrat", 10),
                         text_color="#7A9BBF", width=110, anchor="w").pack(side="left", padx=4, pady=10)

            # Botón ver historial individual
            ctk.CTkButton(fila,
                          text="Ver historial",
                          command=lambda il=id_lote, nt=lote["nombre_tanque"],
                                         nl=lote.get("no_lote", "—"):
                              self._abrir_historial_inocuidad(il, nt, nl),
                          height=28, width=130,
                          font=cargar_fuente("Montserrat", 9, "bold"),
                          fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                          text_color="white", corner_radius=6).pack(side="left", padx=8, pady=6)

        # ── Separador y botón ver historial GRUPAL de todo el lote ───────
        sep_row = ctk.CTkFrame(parent, fg_color="transparent")
        sep_row.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(sep_row,
                      text="📋  Ver todas las pruebas del lote",
                      command=lambda: self._abrir_historial_grupal(lotes),
                      height=36, width=260,
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      fg_color="#132338", hover_color="#1A2E45",
                      text_color=COLOR_ACENTO_DORADO,
                      border_width=1, border_color=COLOR_ACENTO_DORADO,
                      corner_radius=8).pack(anchor="w")

    def _abrir_historial_inocuidad(self, id_lote, nombre_tanque, no_lote):
        """Abre el modal de historial + registro para UN estanque."""
        modal = ModalHistorialInocuidad(
            self, id_lote=id_lote,
            nombre_tanque=nombre_tanque,
            no_lote=no_lote,
            modo="individual",
        )
        self.wait_window(modal)
        # Solo reconstruir si se agregó una prueba nueva
        if getattr(modal, "_hubo_cambios", False):
            for w in self.winfo_children():
                w.destroy()
            datos = obtener_detalle_lote_por_tanque(self._origen_id)
            if datos:
                self._construir(datos, self._nombre_tanque_origen)

    def _abrir_historial_grupal(self, lotes):
        """Abre el modal de historial agrupando todos los estanques del lote."""
        modal = ModalHistorialInocuidad(
            self, id_lote=None,
            nombre_tanque="Todos los estanques",
            no_lote="—",
            modo="grupal",
            lotes=lotes,
        )
        self.wait_window(modal)
        # Solo reconstruir si se agregó una prueba nueva
        if getattr(modal, "_hubo_cambios", False):
            for w in self.winfo_children():
                w.destroy()
            datos = obtener_detalle_lote_por_tanque(self._origen_id)
            if datos:
                self._construir(datos, self._nombre_tanque_origen)



    def _seccion_incidencias(self, parent, lotes):
        """Sección de incidencias en Ver Detalles — tabla resumen por estanque."""
        TIPO_COL = {"Enfermedad":"#B02020","Tratamiento":"#2D5AA0",
                    "Mortalidad":"#C07A00","Comportamiento":"#1A7A4A",
                    "Incidencia Técnica":"#6D3DBF","Otro":"#7A9BBF"}
        ALERTA_COL = {"Normal":"#4FC3F7","Alerta":"#C07A00","Crítico":"#B02020"}
        self._divisor_seccion(parent, "INCIDENCIAS")

        tabla = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                             border_width=1, border_color="#1E3A5F")
        tabla.pack(fill="x", pady=(0,16))

        hdr = ctk.CTkFrame(tabla, fg_color="#0A1628", corner_radius=0, height=34)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        for txt, w in [("Estanque",180),("Total",60),("Última",200),("Alerta",90),("",150)]:
            ctk.CTkLabel(hdr, text=txt, font=cargar_fuente("Montserrat",9,"bold"),
                         text_color=COLOR_ACENTO_DORADO,
                         width=w, anchor="w").pack(side="left", padx=(14 if w==180 else 4,0), pady=8)

        for idx, lote in enumerate(lotes):
            id_lote = lote.get("id_lote_real")
            if not id_lote: continue
            incs = obtener_incidencias_lote(id_lote)
            n = len(incs)
            ult = incs[0] if incs else None
            bg = "#1A2E45" if idx%2==0 else "#132338"
            fila = ctk.CTkFrame(tabla, fg_color=bg, corner_radius=0)
            fila.pack(fill="x")

            ctk.CTkLabel(fila, text=lote["nombre_tanque"],
                         font=cargar_fuente("Montserrat",10,"bold"),
                         text_color="white", width=180, anchor="w").pack(side="left", padx=(14,4), pady=10)
            ctk.CTkLabel(fila, text=str(n),
                         font=cargar_fuente("Montserrat",10,"bold"),
                         text_color="#4FC3F7", width=60, anchor="w").pack(side="left", padx=4, pady=10)

            tipo_frame = ctk.CTkFrame(fila, fg_color="transparent", width=200)
            tipo_frame.pack(side="left", padx=4, pady=6)
            tipo_frame.pack_propagate(False)
            if ult:
                ct = TIPO_COL.get(ult["tipo"], "#7A9BBF")
                pill = ctk.CTkFrame(tipo_frame, fg_color="#1A2E45", corner_radius=8)
                pill.pack(anchor="w", pady=2)
                ctk.CTkLabel(pill, text=f"  ⬤  {ult['tipo']}  ",
                             font=cargar_fuente("Montserrat",9,"bold"),
                             text_color=ct).pack(padx=2, pady=2)
            else:
                ctk.CTkLabel(tipo_frame, text="Sin incidencias",
                             font=cargar_fuente("Montserrat",9),
                             text_color="#5A7A9A").pack(anchor="w", pady=6)

            alerta_txt = ult["nivel"] if ult else "—"
            ca = ALERTA_COL.get(alerta_txt, "#4FC3F7")
            ctk.CTkLabel(fila, text=alerta_txt,
                         font=cargar_fuente("Montserrat",10,"bold"),
                         text_color=ca, width=90, anchor="w").pack(side="left", padx=4, pady=10)

            ctk.CTkButton(fila, text="Ver incidencias",
                          command=lambda il=id_lote, nt=lote["nombre_tanque"],
                                         nl=lote.get("no_lote","—"):
                              self._ver_incidencias_estanque(il, nt, nl),
                          height=28, width=130,
                          font=cargar_fuente("Montserrat",9,"bold"),
                          fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                          text_color="white", corner_radius=6).pack(side="left", padx=8, pady=6)

    def _ver_incidencias_estanque(self, id_lote, nombre_tanque, no_lote):
        modal = ModalHistorialIncidencias(self, id_lote=id_lote,
                                          nombre_tanque=nombre_tanque, no_lote=no_lote)
        self.wait_window(modal)
        # Solo reconstruir si se agregó una incidencia nueva
        if getattr(modal, "_hubo_cambios", False):
            for w in self.winfo_children():
                w.destroy()
            datos = obtener_detalle_lote_por_tanque(self._origen_id)
            if datos:
                self._construir(datos, self._nombre_tanque_origen)

    def _footer(self, parent, lotes, total_comprado):
        """Barra inferior con totales, pérdidas y botón Cerrar."""
        total_asignado = sum(l["cantidad"] for l in lotes)

        # Calcular pérdidas ANTES de pendiente
        total_perdidas = 0
        try:
            if lotes:
                id_lote_ref = lotes[0].get("id_lote_real")
                if id_lote_ref:
                    conn = get_connection()
                    cursor = conn.cursor()
                    cursor.execute("""
                        SELECT COALESCE(SUM(i.cantidad_bajas), 0)
                        FROM incidencias i
                        JOIN lotes_produccion lp ON lp.id_lote = i.id_lote
                        WHERE lp.id_orden_origen = (
                            SELECT id_orden_origen FROM lotes_produccion WHERE id_lote = ?
                        )
                        AND i.tipo = 'Mortalidad'
                    """, (id_lote_ref,))
                    row = cursor.fetchone()
                    total_perdidas = row[0] if row else 0
                
        except Exception as e:
            print(f"Error calculando pérdidas: {e}")

        pendiente = total_comprado - total_asignado - total_perdidas
        if pendiente < 0:
            pendiente = 0

        footer = ctk.CTkFrame(parent, fg_color="#0A1628", corner_radius=10,
                              border_width=1, border_color="#1E3A5F")
        footer.pack(fill="x", pady=(24, 8))
        inner = ctk.CTkFrame(footer, fg_color="transparent")
        inner.pack(fill="x", padx=28, pady=18)

        kpis_frame = ctk.CTkFrame(inner, fg_color="transparent")
        kpis_frame.pack(side="left", fill="y")

        for lbl, val, color in [
            ("TOTAL COMPRADO", f"{total_comprado:,} peces",  COLOR_ACENTO_DORADO),
            ("TOTAL ACTIVO",   f"{total_asignado:,} peces",  COLOR_DISPONIBLE),
            ("PÉRDIDAS",       f"{total_perdidas:,} peces",
             COLOR_MANTENIMIENTO if total_perdidas > 0 else "#3A5A7A"),
            ("PENDIENTE",      f"{pendiente:,} peces",
             COLOR_OCUPADO if pendiente > 0 else COLOR_DISPONIBLE),
            ("ESTANQUES",      str(len(lotes)),               "#4FC3F7"),
        ]:
            bloque = ctk.CTkFrame(kpis_frame, fg_color="transparent")
            bloque.pack(side="left", padx=20)
            ctk.CTkLabel(bloque, text=val,
                         font=cargar_fuente("Montserrat", 16, "bold"),
                         text_color=color).pack()
            ctk.CTkLabel(bloque, text=lbl,
                         font=cargar_fuente("Montserrat", 8),
                         text_color="#5A7A9A").pack()

        # Nota aclaratoria si hay pérdidas
        if total_perdidas > 0:
            nota = ctk.CTkFrame(inner, fg_color="transparent")
            nota.pack(side="left", padx=(16, 0), fill="both", expand=True)
            ctk.CTkLabel(nota,
                         text=f"⚠  {total_perdidas:,} peces registrados como bajas",
                         font=cargar_fuente("Montserrat", 9),
                         text_color=COLOR_MANTENIMIENTO).pack(anchor="w")
            ctk.CTkLabel(nota,
                         text=f"Total: {total_asignado + total_perdidas:,} de {total_comprado:,}",
                         font=cargar_fuente("Montserrat", 8),
                         text_color="#5A7A9A").pack(anchor="w")

        ctk.CTkButton(inner, text="Cerrar", command=self.destroy,
                      width=130, height=40,
                      fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                      text_color="white",
                      font=cargar_fuente("Montserrat", 12, "bold"),
                      corner_radius=6).pack(side="right")




# ============================================
# MODAL HISTORIAL DE ESTANQUE
class ModalHistorialEstanque(ctk.CTkToplevel):
    """Modal que muestra el historial completo de un estanque con relación
    visible entre cada movimiento y sus pruebas de inocuidad / incidencias."""
    def __init__(self, parent, id_tanque, nombre_tanque):
        super().__init__(parent)
        self.id_tanque = id_tanque
        self.nombre_tanque = nombre_tanque
        self.title(f"Historial del Estanque — {nombre_tanque}")
        self.geometry("1100x720")
        self.minsize(960, 560)
        self.resizable(True, True)
        self.configure(fg_color="#0D1B2A")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-1100)//2}+{(sh-720)//2}")
        self.transient(parent)
        self.grab_set()
        self._lote_info = {}
        self._construir()

    def _construir(self):
        for w in self.winfo_children():
            w.destroy()

        header = ctk.CTkFrame(self, fg_color="#0A1628", height=64, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=24, fill="y")
        ctk.CTkLabel(left, text="HISTORIAL COMPLETO DEL ESTANQUE",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(16, 0))
        ctk.CTkLabel(left, text=self.nombre_tanque,
                     font=cargar_fuente("Montserrat", 16, "bold"),
                     text_color="white").pack(anchor="w")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right", padx=24, fill="y")
        ctk.CTkButton(right, text="✕  Cerrar", command=self.destroy,
                      width=110, height=34,
                      fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                      text_color="white",
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      corner_radius=6).pack(side="right", pady=16)
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        datos = obtener_historial_tanque(self.id_tanque)
        if not datos:
            body = ctk.CTkFrame(self, fg_color="transparent")
            body.pack(fill="both", expand=True, padx=32, pady=24)
            ctk.CTkLabel(body,
                         text="No se encontró historial para este estanque.",
                         font=cargar_fuente("Montserrat", 13),
                         text_color="white").pack(pady=40)
            return

        # Pre-computar info de pruebas e incidencias por lote (una sola vez)
        self._lote_info = {}
        for lote in datos["lotes"]:
            id_l = lote["id_lote"]
            pruebas = obtener_pruebas_inocuidad(id_l)
            incs = obtener_incidencias_lote(id_l)
            self._lote_info[id_l] = {
                "n_pruebas": len(pruebas),
                "ult_prueba": pruebas[0] if pruebas else None,
                "n_incidencias": len(incs),
                "ult_incidencia": incs[0] if incs else None,
            }

        body_scroll = ctk.CTkScrollableFrame(
            self, fg_color="#0D1B2A",
            scrollbar_button_color="#1B3A6B",
            scrollbar_button_hover_color="#2D5AA0",
        )
        body_scroll.pack(fill="both", expand=True, padx=0, pady=0)

        body = ctk.CTkFrame(body_scroll, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=32, pady=24)

        self._seccion_resumen(body, datos)
        self._seccion_movimientos(body, datos["movimientos"])
        self._seccion_lotes_combined(body, datos["lotes"])

    def _seccion_resumen(self, parent, datos):
        total_mov = len(datos["movimientos"])
        total_lotes = len(datos["lotes"])
        total_pruebas = sum(v["n_pruebas"] for v in self._lote_info.values())
        total_incidencias = sum(v["n_incidencias"] for v in self._lote_info.values())

        resumen = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                               border_width=1, border_color="#1E3A5F")
        resumen.pack(fill="x", pady=(0, 18))
        inner = ctk.CTkFrame(resumen, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=18)

        for label, valor in [
            ("Movimientos", str(total_mov)),
            ("Lotes asociados", str(total_lotes)),
            ("Pruebas de inocuidad", str(total_pruebas)),
            ("Incidencias", str(total_incidencias)),
        ]:
            card = ctk.CTkFrame(inner, fg_color="transparent")
            card.pack(side="left", padx=18)
            ctk.CTkLabel(card, text=valor,
                         font=cargar_fuente("Montserrat", 18, "bold"),
                         text_color=COLOR_DISPONIBLE).pack()
            ctk.CTkLabel(card, text=label,
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#7A9BBF").pack()

    def _divisor_seccion(self, parent, texto):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=(28, 16))
        ctk.CTkLabel(frame, text=texto,
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(side="left")
        ctk.CTkFrame(frame, fg_color="#1E3A5F", height=1, corner_radius=0).pack(
            side="left", fill="x", expand=True, padx=(14, 0), pady=6)

    def _seccion_movimientos(self, parent, movimientos):
        self._divisor_seccion(parent, "MOVIMIENTOS DEL ESTANQUE")
        if not movimientos:
            ctk.CTkLabel(parent, text="No hay movimientos registrados para este estanque.",
                         font=cargar_fuente("Montserrat", 11),
                         text_color="#7A9BBF").pack(pady=18)
            return

        self._movimientos_totales = movimientos
        self._movimientos_mostrados = 0
        self._parent_movimientos = parent

        self._tabla_frame = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                                         border_width=1, border_color="#1E3A5F")
        self._tabla_frame.pack(fill="x", pady=(0, 16))

        # Encabezados
        hdr = ctk.CTkFrame(self._tabla_frame, fg_color="#0A1628", corner_radius=0, height=40)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        # (nombre, ancho, alineacion_anchor)
        cols_hdr = [("Fecha", 90, "w"), ("Cert. Sanidad", 130, "w"), ("Origen", 100, "w"),
                    ("Destino", 100, "w"), ("Cantidad", 75, "e"), ("Gramaje", 90, "center"),
                    ("Pruebas", 55, "center"), ("Incid.", 55, "center"), ("Observaciones", 0, "w")]
        for txt, w, align in cols_hdr:
            if txt == "Observaciones":
                ctk.CTkLabel(hdr, text=txt,
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color=COLOR_ACENTO_DORADO,
                             anchor="w").pack(side="left", fill="x", expand=True, padx=(8, 14), pady=8)
            else:
                cont = ctk.CTkFrame(hdr, fg_color="transparent", width=w)
                cont.pack(side="left", padx=(14 if txt == "Fecha" else 6, 0))
                cont.pack_propagate(False)
                ctk.CTkLabel(cont, text=txt,
                             font=cargar_fuente("Montserrat", 9, "bold"),
                             text_color=COLOR_ACENTO_DORADO,
                             anchor=align).pack(anchor=align, pady=8)

        # Contenedor de filas
        self._filas_container = ctk.CTkFrame(self._tabla_frame, fg_color="transparent")
        self._filas_container.pack(fill="x")

        # Cargar primeras 5 filas
        self._cargar_siguientes(5)

        # Botón "Ver más" si hay más registros
        if len(movimientos) > 5:
            btn_frame = ctk.CTkFrame(self._tabla_frame, fg_color="transparent")
            btn_frame.pack(fill="x", pady=(4, 10))
            self._btn_ver_mas = ctk.CTkButton(
                btn_frame,
                text=f"▼  Ver más ({len(movimientos) - 5} restantes)",
                command=lambda: self._cargar_siguientes(5),
                height=30, width=220,
                font=cargar_fuente("Montserrat", 10, "bold"),
                fg_color="#1E3A5F", hover_color="#2D5AA0",
                text_color="white", corner_radius=6)
            self._btn_ver_mas.pack(pady=(4, 0))

    def _cargar_siguientes(self, cantidad):
        inicio = self._movimientos_mostrados
        fin = min(inicio + cantidad, len(self._movimientos_totales))

        for idx in range(inicio, fin):
            mov = self._movimientos_totales[idx]
            es_par = (idx % 2 == 0)
            bg = "#1A2E45" if es_par else "#152535"
            fila = ctk.CTkFrame(self._filas_container, fg_color=bg, corner_radius=0)
            fila.pack(fill="x", expand=True)

            # Fecha
            fecha = mov["fecha_movimiento"].split(" ")[0] if mov["fecha_movimiento"] else "—"
            ctk.CTkLabel(fila, text=fecha,
                         font=cargar_fuente("Montserrat", 9),
                         text_color="white", width=90, anchor="w").pack(side="left", padx=(14, 6), pady=8)
            # Lote
            ctk.CTkLabel(fila, text=mov["no_lote"] or "—",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white", width=110, anchor="w").pack(side="left", padx=6, pady=8)
            # Origen
            ctk.CTkLabel(fila, text=mov["origen"] or "—",
                         font=cargar_fuente("Montserrat", 9),
                         text_color="white", width=100, anchor="w").pack(side="left", padx=6, pady=8)
            # Destino
            ctk.CTkLabel(fila, text=mov["destino"] or "—",
                         font=cargar_fuente("Montserrat", 9),
                         text_color="white", width=100, anchor="w").pack(side="left", padx=6, pady=8)
            # Cantidad (alineada a la derecha, con formato de miles)
            ctk.CTkLabel(fila, text=f"{mov['cantidad_asignada']:,}",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white", width=75, anchor="e").pack(side="left", padx=6, pady=8)
            # Gramaje (centrado)
            gram = f"{mov['gramaje_inicial']:.1f}/{mov['gramaje_final']:.1f}"
            ctk.CTkLabel(fila, text=gram,
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#A0B8CC", width=90, anchor="center").pack(side="left", padx=6, pady=8)

            # Badge Pruebas
            info = self._lote_info.get(mov["id_lote"])
            n_p = info["n_pruebas"] if info else 0
            p_color = "#4FC3F7" if n_p > 0 else "#2A3A4A"
            badge_p = ctk.CTkFrame(fila, fg_color=p_color, corner_radius=10, width=32, height=22)
            badge_p.pack(side="left", padx=6, pady=8)
            badge_p.pack_propagate(False)
            ctk.CTkLabel(badge_p, text=str(n_p),
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white").pack(expand=True)

            # Badge Incidencias
            n_i = info["n_incidencias"] if info else 0
            i_color = COLOR_ACENTO_DORADO if n_i > 0 else "#2A3A4A"
            badge_i = ctk.CTkFrame(fila, fg_color=i_color, corner_radius=10, width=32, height=22)
            badge_i.pack(side="left", padx=6, pady=8)
            badge_i.pack_propagate(False)
            ctk.CTkLabel(badge_i, text=str(n_i),
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color="white").pack(expand=True)

            # Observaciones (con textwrap)
            obs_raw = mov["observaciones"] or "—"
            obs_text = textwrap.fill(obs_raw, width=30)
            ctk.CTkLabel(fila,
                         text=obs_text,
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#A0B8CC",
                         wraplength=220,
                         justify="left",
                         anchor="nw").pack(side="left", fill="x", expand=True, padx=(8, 14), pady=8)

        self._movimientos_mostrados = fin

        # Actualizar botón
        if hasattr(self, "_btn_ver_mas"):
            restantes = len(self._movimientos_totales) - fin
            if restantes > 0:
                self._btn_ver_mas.configure(text=f"▼  Ver más ({restantes} restantes)")
            else:
                self._btn_ver_mas.configure(text="✓  Todos los movimientos cargados",
                                            fg_color="#1A3A2A", hover_color="#1A3A2A")

    def _seccion_lotes_combined(self, parent, lotes):
        self._divisor_seccion(parent, "PRUEBAS E INCIDENCIAS POR LOTE")

        for idx, lote in enumerate(lotes):
            id_lote = lote["id_lote"]
            no_lote = lote["no_lote"]
            info = self._lote_info.get(id_lote, {})
            n_pruebas = info.get("n_pruebas", 0)
            n_incidencias = info.get("n_incidencias", 0)

            card = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                                border_width=1, border_color="#1E3A5F")
            card.pack(fill="x", pady=(0, 12))

            hdr = ctk.CTkFrame(card, fg_color="#0A1628", corner_radius=0, height=36)
            hdr.pack(fill="x")
            hdr.pack_propagate(False)
            ctk.CTkLabel(hdr,
                         text=f"Cert. {no_lote}",
                         font=cargar_fuente("Montserrat", 10, "bold"),
                         text_color=COLOR_ACENTO_DORADO,
                         anchor="w").pack(side="left", padx=16, pady=8)
            ctk.CTkLabel(hdr,
                         text=f"{n_pruebas} prueba(s)  ·  {n_incidencias} incidencia(s)",
                         font=cargar_fuente("Montserrat", 9),
                         text_color="#7A9BBF",
                         anchor="e").pack(side="right", padx=16, pady=8)

            body_row = ctk.CTkFrame(card, fg_color="transparent")
            body_row.pack(fill="x", padx=16, pady=10)

            # Columna inocuidad
            col_inoc = ctk.CTkFrame(body_row, fg_color="transparent")
            col_inoc.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ctk.CTkLabel(col_inoc,
                         text="PRUEBAS DE INOCUIDAD",
                         font=cargar_fuente("Montserrat", 8, "bold"),
                         text_color="#4FC3F7",
                         anchor="w").pack(anchor="w", pady=(0, 4))

            if n_pruebas > 0:
                ult = info["ult_prueba"]
                ctk.CTkLabel(col_inoc,
                             text="Último dictamen:",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#7A9BBF",
                             anchor="w").pack(anchor="w")
                ctk.CTkLabel(col_inoc,
                             text=ult["dictamen"],
                             font=cargar_fuente("Montserrat", 10, "bold"),
                             text_color="white",
                             anchor="w").pack(anchor="w", pady=(0, 2))
                ctk.CTkLabel(col_inoc,
                             text=f"Fecha: {ult['fecha']}",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A",
                             anchor="w").pack(anchor="w", pady=(0, 4))
            else:
                ctk.CTkLabel(col_inoc,
                             text="Sin pruebas registradas",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A",
                             anchor="w").pack(anchor="w", pady=(0, 4))

            ctk.CTkButton(col_inoc,
                          text="Ver historial de pruebas",
                          command=lambda il=id_lote, nl=no_lote:
                              self._abrir_historial_inocuidad(il, nl),
                          height=28, width=180,
                          font=cargar_fuente("Montserrat", 9, "bold"),
                          fg_color="transparent",
                          border_width=1, border_color="#4FC3F7",
                          text_color="#4FC3F7",
                          hover_color="#1A2E45",
                          corner_radius=6).pack(anchor="w")

            ctk.CTkFrame(body_row, fg_color="#1E3A5F", width=1).pack(side="left", fill="y", padx=8)

            # Columna incidencias
            col_inc = ctk.CTkFrame(body_row, fg_color="transparent")
            col_inc.pack(side="left", fill="x", expand=True, padx=(8, 0))

            ctk.CTkLabel(col_inc,
                         text="INCIDENCIAS",
                         font=cargar_fuente("Montserrat", 8, "bold"),
                         text_color=COLOR_ACENTO_DORADO,
                         anchor="w").pack(anchor="w", pady=(0, 4))

            if n_incidencias > 0:
                ult = info["ult_incidencia"]
                ALERTA_COL = {"Normal": "#4FC3F7", "Alerta": "#C07A00", "Crítico": "#B02020"}
                ctk.CTkLabel(col_inc,
                             text="Último nivel:",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#7A9BBF",
                             anchor="w").pack(anchor="w")
                ctk.CTkLabel(col_inc,
                             text=ult["nivel"],
                             font=cargar_fuente("Montserrat", 10, "bold"),
                             text_color=ALERTA_COL.get(ult["nivel"], "white"),
                             anchor="w").pack(anchor="w", pady=(0, 2))
                ctk.CTkLabel(col_inc,
                             text=f"Fecha: {ult['fecha']}",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A",
                             anchor="w").pack(anchor="w", pady=(0, 4))
            else:
                ctk.CTkLabel(col_inc,
                             text="Sin incidencias registradas",
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A",
                             anchor="w").pack(anchor="w", pady=(0, 4))

            ctk.CTkButton(col_inc,
                          text="Ver incidencias",
                          command=lambda il=id_lote, nl=no_lote:
                              self._abrir_historial_incidencias(il, nl),
                          height=28, width=160,
                          font=cargar_fuente("Montserrat", 9, "bold"),
                          fg_color="transparent",
                          border_width=1, border_color=COLOR_ACENTO_DORADO,
                          text_color=COLOR_ACENTO_DORADO,
                          hover_color="#1A2E45",
                          corner_radius=6).pack(anchor="w")

    def _abrir_historial_inocuidad(self, id_lote, no_lote):
        modal = ModalHistorialInocuidad(
            self, id_lote=id_lote,
            nombre_tanque=self.nombre_tanque,
            no_lote=no_lote,
            modo="individual",
            solo_lectura=True,
        )
        self.wait_window(modal)

    def _abrir_historial_incidencias(self, id_lote, no_lote):
        modal = ModalHistorialIncidencias(
            self, id_lote=id_lote,
            nombre_tanque=self.nombre_tanque,
            no_lote=no_lote,
            solo_lectura=True,
        )
        self.wait_window(modal)


# ============================================
# MODAL HISTORIAL DE INOCUIDAD
# ==========================================
class ModalHistorialInocuidad(ctk.CTkToplevel):
    """
    Muestra el historial completo de pruebas de inocuidad.
    modo="individual" → un solo estanque, con botón para registrar nueva prueba.
    modo="grupal"     → todos los estanques del lote en tabs/secciones.
    """
    DICTAMEN_COLORES = {
        "Apto para consumo":                  ("#1A7A4A", "#E8F5EE"),
        "No apto para consumo":               ("#B02020", "#FDE8E8"),
        "En proceso / Pendiente resultado":   ("#C07A00", "#FFF4DC"),
        "Condicional (requiere tratamiento)": ("#2D5AA0", "#E8EEF5"),
    }

    def __init__(self, parent, id_lote, nombre_tanque, no_lote,
                 modo="individual", lotes=None, solo_lectura=False):
        super().__init__(parent)
        self.id_lote       = id_lote
        self.nombre_tanque = nombre_tanque
        self.no_lote       = no_lote
        self.modo          = modo
        self.lotes         = lotes or []
        self.solo_lectura  = solo_lectura

        titulo = (f"Inocuidad — {nombre_tanque}"
                  if modo == "individual" else "Inocuidad — Historial del Lote")
        self.title(titulo)
        self.geometry("900x680")
        self.minsize(760, 500)
        self.resizable(True, True)
        self.configure(fg_color="#0D1B2A")

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-900)//2}+{(sh-680)//2}")
        self.transient(parent)
        self.grab_set()
        self._hubo_cambios = False   # se pone True solo si se agrega una prueba
        self._construir()

    # ------------------------------------------------------------------
    def _construir(self):
        for w in self.winfo_children():
            w.destroy()

        # Header
        hdr = ctk.CTkFrame(self, fg_color="#0A1628", height=60, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        left = ctk.CTkFrame(hdr, fg_color="transparent")
        left.pack(side="left", padx=24, fill="y")
        ctk.CTkLabel(left,
                     text="HISTORIAL DE PRUEBAS DE INOCUIDAD",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(14, 0))
        ctk.CTkLabel(left,
                     text=self.nombre_tanque,
                     font=cargar_fuente("Montserrat", 15, "bold"),
                     text_color="white").pack(anchor="w")

        right = ctk.CTkFrame(hdr, fg_color="transparent")
        right.pack(side="right", padx=24, fill="y")

        # Botón nueva prueba (solo modo individual y no solo_lectura)
        if self.modo == "individual" and not self.solo_lectura:
            ctk.CTkButton(right, text="+ Nueva prueba",
                          command=self._abrir_nueva_prueba,
                          height=36, width=150,
                          font=cargar_fuente("Montserrat", 11, "bold"),
                          fg_color=COLOR_DISPONIBLE, hover_color="#155E3A",
                          text_color="white", corner_radius=6).pack(side="left", pady=12, padx=(0, 8))

        ctk.CTkButton(right, text="✕  Cerrar", command=self.destroy,
                      height=36, width=110,
                      font=cargar_fuente("Montserrat", 11, "bold"),
                      fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                      text_color="white", corner_radius=6).pack(side="left", pady=12)

        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        # Cuerpo scrollable
        scroll = ctk.CTkScrollableFrame(
            self, fg_color="#0D1B2A",
            scrollbar_button_color="#1B3A6B",
            scrollbar_button_hover_color="#2D5AA0",
        )
        scroll.pack(fill="both", expand=True)
        self.scroll_inner = ctk.CTkFrame(scroll, fg_color="transparent")
        self.scroll_inner.pack(fill="x", padx=28, pady=20)

        if self.modo == "individual":
            self._render_individual(self.scroll_inner, self.id_lote, self.nombre_tanque)
        else:
            self._render_grupal(self.scroll_inner)

    # ------------------------------------------------------------------
    def _render_individual(self, parent, id_lote, nombre_tanque):
        """Renderiza todas las pruebas de un único estanque."""
        pruebas = obtener_pruebas_inocuidad(id_lote)

        if not pruebas:
            vacio = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                                 border_width=1, border_color="#1E3A5F")
            vacio.pack(fill="x", pady=8)
            ctk.CTkLabel(vacio,
                         text="No hay pruebas registradas para este estanque.",
                         font=cargar_fuente("Montserrat", 12),
                         text_color="#5A7A9A").pack(pady=28)
            return

        # Contador resumen
        self._render_kpis(parent, pruebas)

        # Una card por prueba
        for i, p in enumerate(pruebas):
            self._render_card_prueba(parent, p, numero=i+1)

    # ------------------------------------------------------------------
    def _render_grupal(self, parent):
        """Renderiza secciones colapsables por estanque."""
        todas_pruebas = []
        for lote in self.lotes:
            id_lote = lote.get("id_lote_real")
            if not id_lote:
                continue
            pruebas = obtener_pruebas_inocuidad(id_lote)
            todas_pruebas.extend(pruebas)

            # Encabezado de estanque
            enc = ctk.CTkFrame(parent, fg_color="#0A1628", corner_radius=8,
                               border_width=1, border_color=COLOR_ACENTO_DORADO)
            enc.pack(fill="x", pady=(16, 4))
            enc_row = ctk.CTkFrame(enc, fg_color="transparent")
            enc_row.pack(fill="x", padx=16, pady=10)
            ctk.CTkLabel(enc_row,
                         text=f"⬤  {lote['nombre_tanque']}",
                         font=cargar_fuente("Montserrat", 13, "bold"),
                         text_color=COLOR_ACENTO_DORADO).pack(side="left")
            ctk.CTkLabel(enc_row,
                         text=f"{len(pruebas)} prueba(s)",
                         font=cargar_fuente("Montserrat", 10),
                         text_color="#7A9BBF").pack(side="left", padx=12)
            # Botón nueva prueba por estanque
            ctk.CTkButton(enc_row,
                          text="+ Nueva",
                          command=lambda il=id_lote, nt=lote["nombre_tanque"],
                                         nl=lote.get("no_lote","—"):
                              self._abrir_nueva_prueba_lote(il, nt, nl),
                          height=26, width=90,
                          font=cargar_fuente("Montserrat", 9, "bold"),
                          fg_color=COLOR_DISPONIBLE, hover_color="#155E3A",
                          text_color="white", corner_radius=5).pack(side="right")

            if not pruebas:
                ctk.CTkLabel(parent,
                             text="  Sin pruebas registradas.",
                             font=cargar_fuente("Montserrat", 10),
                             text_color="#5A7A9A").pack(anchor="w", padx=8, pady=4)
            else:
                for i, p in enumerate(pruebas):
                    self._render_card_prueba(parent, p, numero=i+1, compacto=True)

        # KPIs globales al final
        if todas_pruebas:
            ctk.CTkFrame(parent, fg_color="#1E3A5F", height=1).pack(fill="x", pady=20)
            ctk.CTkLabel(parent,
                         text="RESUMEN GLOBAL DEL LOTE",
                         font=cargar_fuente("Montserrat", 9, "bold"),
                         text_color=COLOR_ACENTO_DORADO).pack(anchor="w")
            self._render_kpis(parent, todas_pruebas)

    # ------------------------------------------------------------------
    def _render_kpis(self, parent, pruebas):
        """Banda de contadores por tipo de dictamen."""
        conteos = {}
        for p in pruebas:
            d = p["dictamen"]
            conteos[d] = conteos.get(d, 0) + 1

        kpi_frame = ctk.CTkFrame(parent, fg_color="#0A1628", corner_radius=8,
                                 border_width=1, border_color="#1E3A5F")
        kpi_frame.pack(fill="x", pady=(0, 16))
        inner = ctk.CTkFrame(kpi_frame, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        # Total siempre primero
        b0 = ctk.CTkFrame(inner, fg_color="transparent")
        b0.pack(side="left", padx=20)
        ctk.CTkLabel(b0, text=str(len(pruebas)),
                     font=cargar_fuente("Montserrat", 22, "bold"),
                     text_color="#4FC3F7").pack()
        ctk.CTkLabel(b0, text="TOTAL",
                     font=cargar_fuente("Montserrat", 8),
                     text_color="#5A7A9A").pack()

        ctk.CTkFrame(inner, fg_color="#1E3A5F", width=1).pack(side="left", fill="y", padx=12, pady=4)

        orden = [
            "Apto para consumo",
            "Condicional (requiere tratamiento)",
            "En proceso / Pendiente resultado",
            "No apto para consumo",
        ]
        for dictamen in orden:
            c = conteos.get(dictamen, 0)
            color_d, _ = self.DICTAMEN_COLORES.get(dictamen, ("#7A9BBF", ""))
            bloque = ctk.CTkFrame(inner, fg_color="transparent")
            bloque.pack(side="left", padx=14)
            ctk.CTkLabel(bloque, text=str(c),
                         font=cargar_fuente("Montserrat", 20, "bold"),
                         text_color=color_d if c > 0 else "#2A3A4A").pack()
            # Label corto
            label_corto = dictamen.split("/")[0].split("(")[0].strip()[:18]
            ctk.CTkLabel(bloque, text=label_corto.upper(),
                         font=cargar_fuente("Montserrat", 7),
                         text_color="#5A7A9A" if c == 0 else color_d).pack()

    # ------------------------------------------------------------------
    def _render_card_prueba(self, parent, p, numero, compacto=False):
        """Card individual de una prueba."""
        dictamen  = p["dictamen"]
        color_d, bg_d = self.DICTAMEN_COLORES.get(dictamen, ("#7A9BBF", "#1A2E45"))

        card = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                            border_width=1, border_color="#1E3A5F")
        card.pack(fill="x", pady=(0, 8))

        # Franja lateral de color según dictamen
        lado = ctk.CTkFrame(card, fg_color=color_d, width=5, corner_radius=0)
        lado.pack(side="left", fill="y")

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        # Primera fila: número + dictamen pill + fecha
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")

        ctk.CTkLabel(top,
                     text=f"#{numero}",
                     font=cargar_fuente("Montserrat", 11, "bold"),
                     text_color="#5A7A9A", width=28).pack(side="left")

        pill = ctk.CTkFrame(top, fg_color=bg_d, corner_radius=12)
        pill.pack(side="left", padx=(6, 0))
        ctk.CTkLabel(pill,
                     text=f"  ⬤  {dictamen}  ",
                     font=cargar_fuente("Montserrat", 10, "bold"),
                     text_color=color_d).pack(padx=4, pady=4)

        ctk.CTkLabel(top,
                     text=p["fecha"],
                     font=cargar_fuente("Montserrat", 10),
                     text_color="#7A9BBF").pack(side="right")

        # Separador
        ctk.CTkFrame(body, fg_color="#1E3A5F", height=1).pack(fill="x", pady=(8, 10))

        # Datos en dos columnas
        datos_frame = ctk.CTkFrame(body, fg_color="transparent")
        datos_frame.pack(fill="x")

        col_izq = ctk.CTkFrame(datos_frame, fg_color="transparent")
        col_izq.pack(side="left", fill="both", expand=True)
        col_der = ctk.CTkFrame(datos_frame, fg_color="transparent")
        col_der.pack(side="left", fill="both", expand=True)

        izq_datos = [
            ("No. Control",   p["no_control"]),
            ("Resultado",     p["resultado"]),
        ]
        der_datos = [
            ("Realizada por",      p["realizada_por"]),
            ("Medida preventiva",  p["medida_preventiva"]),
        ]

        for col, pares in [(col_izq, izq_datos), (col_der, der_datos)]:
            for lbl, val in pares:
                row = ctk.CTkFrame(col, fg_color="transparent")
                row.pack(fill="x", pady=2)
                ctk.CTkLabel(row, text=lbl,
                             font=cargar_fuente("Montserrat", 9),
                             text_color="#5A7A9A", anchor="w").pack(anchor="w")
                ctk.CTkLabel(row, text=str(val),
                             font=cargar_fuente("Montserrat", 10, "bold"),
                             text_color="white", anchor="w",
                             wraplength=320).pack(anchor="w")

    # ------------------------------------------------------------------
    def _abrir_nueva_prueba(self):
        modal = ModalInocuidad(self, id_lote=self.id_lote,
                               nombre_tanque=self.nombre_tanque,
                               no_lote=self.no_lote)
        self.wait_window(modal)
        if getattr(modal, "exitosa", False):
            self._hubo_cambios = True
            self._construir()

    def _abrir_nueva_prueba_lote(self, id_lote, nombre_tanque, no_lote):
        modal = ModalInocuidad(self, id_lote=id_lote,
                               nombre_tanque=nombre_tanque,
                               no_lote=no_lote)
        self.wait_window(modal)
        if getattr(modal, "exitosa", False):
            self._hubo_cambios = True
            self._construir()



# ============================================
# MODAL MOVER PECES
# ============================================
class ModalMoverPeces(ctk.CTkToplevel):
    ETAPAS = ["Alevinaje", "Preengorda", "Engorda", "Cosecha"]

    def __init__(self, parent, id_tanque, nombre_tanque, datos_lote):
        super().__init__(parent)
        self.id_tanque     = id_tanque
        self.nombre_tanque = nombre_tanque
        self.datos_lote    = datos_lote
        self.exitoso       = False
        self.modo          = ctk.StringVar(value="")

        self.title(f"Mover Peces — {nombre_tanque}")
        self.geometry("620x700")
        self.minsize(560, 500)
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-620)//2}+{(sh-700)//2}")
        self.transient(parent)
        self.grab_set()
        self._construir_selector()

    def _construir_selector(self):
        for w in self.winfo_children(): w.destroy()
        _construir_header_modal(self, f"Mover Peces  —  {self.nombre_tanque}")

        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE, scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # Resumen del lote
        info = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=8,
                            border_width=1, border_color=COLOR_BORDE)
        info.pack(fill="x", pady=(0,20))
        ctk.CTkLabel(info, text="LOTE ACTUAL", font=cargar_fuente("Montserrat",9,"bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=16, pady=(12,2))
        datos_row = ctk.CTkFrame(info, fg_color="transparent")
        datos_row.pack(fill="x", padx=16, pady=(0,12))
        d = self.datos_lote
        for lbl, val in [("Estanque", self.nombre_tanque),
                         ("Cantidad", f"{d['cantidad_actual']:,} peces"),
                         ("Etapa", d["etapa_actual"]),
                         ("Gramaje", f"{d['gramaje']} g")]:
            b = ctk.CTkFrame(datos_row, fg_color="transparent")
            b.pack(side="left", padx=16)
            ctk.CTkLabel(b, text=lbl, font=cargar_fuente("Montserrat",9),
                         text_color=COLOR_TEXTO_SECUNDARIO).pack()
            ctk.CTkLabel(b, text=str(val), font=cargar_fuente("Montserrat",11,"bold"),
                         text_color=COLOR_TEXTO_PRIMARIO).pack()

        _seccion(inner, "¿Qué deseas hacer?")

        opciones = [
            ("🔄  Cambiar etapa",  "etapa",
             "El lote permanece en este estanque.\nActualiza etapa, gramaje y cantidad."),
            ("➡️  Trasladar todo", "traslado",
             "Mueve el lote completo a otro estanque.\nEste estanque entra en mantenimiento."),
            ("✂️  Dividir lote",   "division",
             "Crea sublotes independientes en distintos estanques.\nEste estanque entra en mantenimiento."),
            # ── NUEVO ──────────────────────────────────────────────────────────
            ("🐟  Mover a estanque de cosecha", "traslado_cosecha",
             "Traslado PARCIAL hacia un estanque de Cosecha (Mín. o Máx.).\n"
             "El estanque origen sigue OCUPADO con la cantidad restante.\n"
             "No genera bajas ni pone el origen en mantenimiento."),
        ]
        for texto, valor, desc in opciones:
            card = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=10,
                                border_width=2, border_color=COLOR_BORDE)
            card.pack(fill="x", pady=6)
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkRadioButton(row, text=texto, variable=self.modo, value=valor,
                               font=cargar_fuente("Montserrat",13,"bold"),
                               text_color=COLOR_NAVY_MEDIO,
                               fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                               command=lambda v=valor: self._highlight_cards(inner, v)
                               ).pack(side="left")
            desc_frame = ctk.CTkFrame(card, fg_color="transparent")
            desc_frame.pack(fill="x", padx=(44, 16), pady=(0, 12))
            ctk.CTkLabel(desc_frame, text=desc, font=cargar_fuente("Montserrat",10),
                         text_color=COLOR_TEXTO_SECUNDARIO, justify="left",
                         wraplength=380).pack(anchor="w")

        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=20)
        crear_boton_secundario(btns, "Cancelar", self.destroy, 120).pack(side="right", padx=(8,0))
        crear_boton_primario(btns, "Continuar →", self._continuar, 160).pack(side="right")

    def _highlight_cards(self, parent, valor):
        pass  # visual feedback gestionado por radiobutton

    def _continuar(self):
        modo = self.modo.get()
        if not modo:
            messagebox.showwarning("Selección requerida", "Por favor selecciona una opción.")
            return
        if modo == "etapa":    self._form_etapa()
        elif modo == "traslado": self._form_traslado()
        elif modo == "division": self._form_division()
        elif modo == "traslado_cosecha": self._form_traslado_cosecha()   # ← NUEVO

    # ── MODO ETAPA ────────────────────────────────────────────────────
    def _form_etapa(self):
        for w in self.winfo_children(): w.destroy()
        _construir_header_modal(self, "Cambiar Etapa")
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE, scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        _seccion(inner, "Nueva Etapa")
        etapa_actual = self.datos_lote["etapa_actual"]
        etapas_disponibles = self.ETAPAS[self.ETAPAS.index(etapa_actual):]
        crear_label_seccion(inner,"Etapa").pack(anchor="w", pady=(8,2))
        self.combo_etapa = ctk.CTkComboBox(inner, values=etapas_disponibles,
            width=340, height=36, border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
            font=cargar_fuente("Montserrat",11), corner_radius=6)
        self.combo_etapa.set(etapas_disponibles[0])
        self.combo_etapa.pack(anchor="w")

        _divisor(inner)
        _seccion(inner, "Datos Actualizados")
        crear_label_seccion(inner, f"Cantidad actual (máx {self.datos_lote['cantidad_actual']:,})").pack(anchor="w", pady=(8,2))
        self.entry_cantidad = crear_entry_corporativo(inner, f"{self.datos_lote['cantidad_actual']}")
        self.entry_cantidad.pack(anchor="w")
        self.entry_cantidad.insert(0, str(self.datos_lote["cantidad_actual"]))

        crear_label_seccion(inner, "Nuevo gramaje (g)").pack(anchor="w", pady=(10,2))
        self.entry_gramaje = crear_entry_corporativo(inner, "Ej. 45.00")
        self.entry_gramaje.pack(anchor="w")

        crear_label_seccion(inner, "Observaciones").pack(anchor="w", pady=(10,2))
        self.entry_obs = crear_entry_corporativo(inner, "Observaciones del cambio de etapa")
        self.entry_obs.pack(anchor="w")

        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=20)
        crear_boton_secundario(btns, "← Volver", self._construir_selector, 120).pack(side="left")
        crear_boton_secundario(btns, "Cancelar", self.destroy, 110).pack(side="right", padx=(8,0))
        crear_boton_primario(btns, "Guardar Cambio", self._guardar_etapa, 170).pack(side="right")

    def _guardar_etapa(self):
        try:
            cant = int(self.entry_cantidad.get())
            if cant <= 0 or cant > self.datos_lote["cantidad_actual"]:
                messagebox.showwarning("Cantidad inválida",
                    f"Debe ser entre 1 y {self.datos_lote['cantidad_actual']}"); return
            gramaje = float(self.entry_gramaje.get().replace(",","."))
            sublote = {"cantidad": cant, "gramaje": gramaje,
                       "etapa": self.combo_etapa.get(),
                       "id_tanque_destino": self.id_tanque}
            res = registrar_movimiento_completo_db(
                self.datos_lote["id_lote"], self.id_tanque,
                [sublote], "etapa", 0, self.entry_obs.get().strip())
            if res is True:
                messagebox.showinfo("✓ Cambio registrado",
                    f"Etapa actualizada a {self.combo_etapa.get()}\nCantidad: {cant:,} peces\nGramaje: {gramaje}g")
                self.exitoso = True; self.destroy()
            else:
                messagebox.showerror("Error", str(res))
        except ValueError:
            messagebox.showwarning("Datos inválidos", "Revisa cantidad y gramaje.")

    # ── MODO TRASLADO ─────────────────────────────────────────────────
    def _form_traslado(self):
        for w in self.winfo_children(): w.destroy()
        _construir_header_modal(self, "Trasladar Lote Completo")
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE, scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        disponibles = obtener_estanques_disponibles()
        if not disponibles:
            ctk.CTkLabel(inner, text="⚠  No hay estanques disponibles para el traslado.",
                         font=cargar_fuente("Montserrat",12,"bold"),
                         text_color=COLOR_MANTENIMIENTO).pack(pady=30)
            crear_boton_secundario(inner, "← Volver", self._construir_selector, 130).pack()
            return

        _seccion(inner, "Estanque Destino")
        nombres = [e[1] for e in disponibles]
        self._disp_traslado = disponibles
        crear_label_seccion(inner, "Estanque").pack(anchor="w", pady=(8,2))
        self.combo_dest = ctk.CTkComboBox(inner, values=nombres,
            width=340, height=36, border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
            font=cargar_fuente("Montserrat",11), corner_radius=6)
        self.combo_dest.set(nombres[0])
        self.combo_dest.pack(anchor="w")

        _divisor(inner)
        _seccion(inner, "Datos del Traslado")

        etapa_actual = self.datos_lote["etapa_actual"]
        etapas_disp = self.ETAPAS[self.ETAPAS.index(etapa_actual):]
        crear_label_seccion(inner, "Etapa al llegar").pack(anchor="w", pady=(8,2))
        self.combo_etapa_t = ctk.CTkComboBox(inner, values=etapas_disp,
            width=340, height=36, border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
            font=cargar_fuente("Montserrat",11), corner_radius=6)
        self.combo_etapa_t.set(etapas_disp[0])
        self.combo_etapa_t.pack(anchor="w")

        crear_label_seccion(inner, f"Cantidad que llega (máx {self.datos_lote['cantidad_actual']:,})").pack(anchor="w", pady=(10,2))
        self.entry_cant_t = crear_entry_corporativo(inner, f"{self.datos_lote['cantidad_actual']}")
        self.entry_cant_t.pack(anchor="w")
        self.entry_cant_t.insert(0, str(self.datos_lote["cantidad_actual"]))

        crear_label_seccion(inner, "Gramaje al llegar (g)").pack(anchor="w", pady=(10,2))
        self.entry_gram_t = crear_entry_corporativo(inner, "Ej. 45.00")
        self.entry_gram_t.pack(anchor="w")

        _divisor(inner)
        _seccion(inner, "Mantenimiento del Estanque Origen")
        crear_label_seccion(inner, "Horas de mantenimiento (default 48h)").pack(anchor="w", pady=(8,2))
        self.entry_horas_t = crear_entry_corporativo(inner, "48")
        self.entry_horas_t.pack(anchor="w")
        self.entry_horas_t.insert(0, "48")

        crear_label_seccion(inner, "Observaciones").pack(anchor="w", pady=(10,2))
        self.entry_obs_t = crear_entry_corporativo(inner, "Observaciones del traslado")
        self.entry_obs_t.pack(anchor="w")

        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=20)
        crear_boton_secundario(btns, "← Volver", self._construir_selector, 120).pack(side="left")
        crear_boton_secundario(btns, "Cancelar", self.destroy, 110).pack(side="right", padx=(8,0))
        crear_boton_primario(btns, "Trasladar", self._guardar_traslado, 150).pack(side="right")

    def _guardar_traslado(self):
        try:
            nombre_dest = self.combo_dest.get()
            id_dest = next((e[0] for e in self._disp_traslado if e[1] == nombre_dest), None)
            if id_dest is None:
                messagebox.showwarning("Error", f"No se encontró el estanque '{nombre_dest}'"); return
            # Validar estanque destino
            if not validar_estanque_disponible(id_dest):
                return
            cant = int(self.entry_cant_t.get())
            if cant <= 0 or cant > self.datos_lote["cantidad_actual"]:
                messagebox.showwarning("Cantidad inválida",
                    f"Debe ser entre 1 y {self.datos_lote['cantidad_actual']}"); return
            # ── Validar densidad destino ──────────────────────────────
            conn_d = get_connection()
            cur_d  = conn_d.cursor()
            cur_d.execute("SELECT capacidad_m3 FROM tanques_fisicos WHERE id_tanque=?", (id_dest,))
            _row_d = cur_d.fetchone()
            _nivel, _titulo, _msg_d, _color, _puede = calcular_densidad(cant, _row_d[0] if _row_d else 0)
            if _nivel == "peligro":
                messagebox.showerror(_titulo, _msg_d); return
            elif _nivel == "advertencia":
                if not messagebox.askyesno(_titulo, _msg_d): return
            gramaje = float(self.entry_gram_t.get().replace(",","."))
            horas = float(self.entry_horas_t.get() or "48")
            sublote = {"cantidad": cant, "gramaje": gramaje,
                       "etapa": self.combo_etapa_t.get(), "id_tanque_destino": id_dest}
            res = registrar_movimiento_completo_db(
                self.datos_lote["id_lote"], self.id_tanque,
                [sublote], "traslado", horas, self.entry_obs_t.get().strip())
            if res is True:
                bajas = self.datos_lote["cantidad_actual"] - cant
                msg = f"Cosecha trasladada a {nombre_dest}\nCantidad: {cant:,} peces\nGramaje: {gramaje}g"
                if bajas > 0:
                    msg += f"\nMortalidad por manejo: {bajas} peces (registrada automáticamente)"
                msg += f"\n\nEstanque {self.nombre_tanque} en mantenimiento ({horas:.0f}h)"
                messagebox.showinfo("✓ Traslado registrado", msg)
                self.exitoso = True; self.destroy()
            else:
                messagebox.showerror("Error", str(res))
        except ValueError:
            messagebox.showwarning("Datos inválidos", "Revisa los campos numéricos.")

    # ── MODO DIVISIÓN ─────────────────────────────────────────────────
    def _form_division(self):
        for w in self.winfo_children(): w.destroy()
        _construir_header_modal(self, "Dividir Lote en Sublotes")

        self._disponibles_div = obtener_estanques_disponibles()
        if not self._disponibles_div:
            scroll2 = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL)
            scroll2.pack(fill="both", expand=True)
            i2 = ctk.CTkFrame(scroll2, fg_color="transparent")
            i2.pack(fill="x", padx=24, pady=20)
            ctk.CTkLabel(i2, text="⚠  No hay estanques disponibles para dividir.",
                         font=cargar_fuente("Montserrat",12,"bold"),
                         text_color=COLOR_MANTENIMIENTO).pack(pady=30)
            crear_boton_secundario(i2, "← Volver", self._construir_selector, 130).pack()
            return

        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE, scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)
        self._scroll_div = scroll
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)
        self._inner_div = inner

        _seccion(inner, "¿En cuántos sublotes?")
        max_n = len(self._disponibles_div)
        crear_label_seccion(inner, f"Número de sublotes (1 – {max_n})").pack(anchor="w", pady=(8,2))
        self.combo_n = ctk.CTkComboBox(inner,
            values=[str(i) for i in range(1, max_n+1)],
            command=self._rebuild_sublotes,
            width=120, height=36, border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
            font=cargar_fuente("Montserrat",13,"bold"), corner_radius=6)
        self.combo_n.set("2")
        self.combo_n.pack(anchor="w")

        _divisor(inner)
        self._frame_sublotes = ctk.CTkFrame(inner, fg_color="transparent")
        self._frame_sublotes.pack(fill="x")
        self._sublote_widgets = []
        self._rebuild_sublotes("2")

        _divisor(inner)
        _seccion(inner, "Mantenimiento Estanque Origen")
        crear_label_seccion(inner, "Horas de mantenimiento (default 48h)").pack(anchor="w", pady=(8,2))
        self.entry_horas_d = crear_entry_corporativo(inner, "48")
        self.entry_horas_d.pack(anchor="w")
        self.entry_horas_d.insert(0, "48")

        crear_label_seccion(inner, "Observaciones generales").pack(anchor="w", pady=(10,2))
        self.entry_obs_d = crear_entry_corporativo(inner, "Observaciones de la división")
        self.entry_obs_d.pack(anchor="w")

        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=20)
        crear_boton_secundario(btns, "← Volver", self._construir_selector, 120).pack(side="left")
        crear_boton_secundario(btns, "Cancelar", self.destroy, 110).pack(side="right", padx=(8,0))
        crear_boton_primario(btns, "Confirmar División", self._guardar_division, 190).pack(side="right")

    def _rebuild_sublotes(self, n_str):
        for w in self._frame_sublotes.winfo_children(): w.destroy()
        self._sublote_widgets = []
        n = int(n_str)
        nombres = [e[1] for e in self._disponibles_div]
        etapa_actual = self.datos_lote["etapa_actual"]
        etapas_disp = self.ETAPAS[self.ETAPAS.index(etapa_actual):]

        for i in range(n):
            card = ctk.CTkFrame(self._frame_sublotes, fg_color=COLOR_BG_TARJETA,
                                corner_radius=8, border_width=1, border_color=COLOR_BORDE)
            card.pack(fill="x", pady=6)

            hdr = ctk.CTkFrame(card, fg_color=COLOR_NAVY_MEDIO, height=28, corner_radius=0)
            hdr.pack(fill="x")
            ctk.CTkLabel(hdr, text=f"  Sublote #{i+1}",
                         font=cargar_fuente("Montserrat",10,"bold"),
                         text_color="white").pack(side="left", pady=4)

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(fill="x", padx=14, pady=10)

            crear_label_seccion(body, "Estanque destino").pack(anchor="w", pady=(0,2))
            combo_e = ctk.CTkComboBox(body, values=nombres,
                width=300, height=34, border_color=COLOR_BORDE, fg_color="#F8FAFC",
                text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
                font=cargar_fuente("Montserrat",11), corner_radius=6)
            combo_e.set(nombres[min(i, len(nombres)-1)])
            combo_e.pack(anchor="w")

            crear_label_seccion(body, "Cantidad").pack(anchor="w", pady=(8,2))
            sugerido = self.datos_lote['cantidad_actual'] // max(n, 1)
            entry_c = crear_entry_corporativo(body, f"Ej. {sugerido}", width=300)
            entry_c.pack(anchor="w")

            crear_label_seccion(body, "Gramaje (g)").pack(anchor="w", pady=(8,2))
            entry_g = crear_entry_corporativo(body, "Ej. 45.00", width=300)
            entry_g.pack(anchor="w")

            crear_label_seccion(body, "Etapa").pack(anchor="w", pady=(8,2))
            combo_et = ctk.CTkComboBox(body, values=etapas_disp,
                width=300, height=34, border_color=COLOR_BORDE, fg_color="#F8FAFC",
                text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
                font=cargar_fuente("Montserrat",11), corner_radius=6)
            combo_et.set(etapas_disp[0])
            combo_et.pack(anchor="w")

            self._sublote_widgets.append((combo_e, entry_c, entry_g, combo_et))

    def _guardar_division(self):
        nombres_usados = []
        sublotes = []
        errores = []
        for i, (ce, ec, eg, cet) in enumerate(self._sublote_widgets):
            nombre = ce.get()
            if nombre in nombres_usados:
                errores.append(f"Sublote #{i+1}: estanque duplicado"); continue
            id_est = next((e[0] for e in self._disponibles_div if e[1]==nombre), None)
            if not id_est:
                errores.append(f"Sublote #{i+1}: estanque no encontrado"); continue
            if not ec.get().strip() or not ec.get().isdigit():
                errores.append(f"Sublote #{i+1}: cantidad inválida"); continue
            try:
                gramaje = float(eg.get().replace(",","."))
            except ValueError:
                errores.append(f"Sublote #{i+1}: gramaje inválido"); continue
            nombres_usados.append(nombre)
            sublotes.append({"id_tanque_destino": id_est, "cantidad": int(ec.get()),
                              "gramaje": gramaje, "etapa": cet.get()})
        if errores:
            messagebox.showwarning("Errores", "\n".join(f"• {e}" for e in errores)); return
        total = sum(s["cantidad"] for s in sublotes)
        if total > self.datos_lote["cantidad_actual"]:
            messagebox.showwarning("Cantidad excedida",
                f"Suma de sublotes ({total:,}) supera el lote ({self.datos_lote['cantidad_actual']:,})"); return
        # Validar que los estanques destino no tengan mantenimiento
        ids_destinos = [s["id_tanque_destino"] for s in sublotes]
        ok, msg = validar_lista_estanques_disponibles(ids_destinos)
        if not ok:
            messagebox.showerror("Estanque no disponible", msg); return
        # ── Validar densidad por sublote ──────────────────────────────
        conn_d = get_connection()
        cur_d  = conn_d.cursor()
        for s in sublotes:
            cur_d.execute("SELECT nombre_identificador, capacidad_m3 FROM tanques_fisicos WHERE id_tanque=?",
                          (s["id_tanque_destino"],))
            _row_d = cur_d.fetchone()
            _nombre_d = _row_d[0] if _row_d else str(s["id_tanque_destino"])
            _cap_d    = _row_d[1] if _row_d else 0
            _nivel, _titulo, _msg_d, _color, _puede = calcular_densidad(s["cantidad"], _cap_d)
            if _nivel == "peligro":
                messagebox.showerror(_titulo, f"Sublote → '{_nombre_d}':\n\n{_msg_d}"); return
            elif _nivel == "advertencia":
                if not messagebox.askyesno(_titulo, f"Sublote → '{_nombre_d}':\n\n{_msg_d}"): return
        try:
            horas = float(self.entry_horas_d.get() or "48")
        except ValueError:
            horas = 48.0
        res = registrar_movimiento_completo_db(
            self.datos_lote["id_lote"], self.id_tanque,
            sublotes, "division", horas, self.entry_obs_d.get().strip())
        if res is True:
            bajas = self.datos_lote["cantidad_actual"] - total
            msg = f"División registrada: {len(sublotes)} sublotes\nTotal asignado: {total:,} peces"
            if bajas > 0:
                msg += f"\nMortalidad por manejo: {bajas} peces (registrada automáticamente)"
            msg += f"\n\nEstanque {self.nombre_tanque} en mantenimiento ({horas:.0f}h)"
            messagebox.showinfo("✓ División completada", msg)
            self.exitoso = True; self.destroy()
        else:
            messagebox.showerror("Error", str(res))

    def _form_traslado_cosecha(self):
        """Abre el modal de traslado parcial a estanques de cosecha."""
        modal = ModalTrasladoParcialCosecha(
            self.master,
            id_tanque=self.id_tanque,
            nombre_tanque=self.nombre_tanque,
            datos_lote=self.datos_lote,
        )
        self.withdraw()          # ocultar el selector mientras el sub-modal está abierto
        self.wait_window(modal)
        if getattr(modal, "exitoso", False):
            self.exitoso = True
            self.destroy()
        else:
            self.deiconify()     # volver a mostrar si cancelaron


# ============================================
# MODAL TRASLADO PARCIAL A COSECHA
# ============================================
class ModalTrasladoParcialCosecha(ctk.CTkToplevel):
    """
    Modal para realizar un Traslado Parcial desde un estanque normal
    hacia un estanque de Cosecha (Mínima o Máxima).

    Reglas:
    - El origen NO entra en mantenimiento.
    - La cantidad se descuenta del lote origen (que sigue Activo).
    - La cantidad se suma al inventario del estanque destino.
    - NO se registra mortalidad.
    - Se valida densidad en el destino (igual que en otros traslados).
    """

    # Topes de cosecha por tipo (máx. alevines por transacción de SALIDA, no entrada)
    TOPE_COSECHA_MINIMA = 800   # configurable

    def __init__(self, parent, id_tanque, nombre_tanque, datos_lote):
        super().__init__(parent)
        self.id_tanque     = id_tanque
        self.nombre_tanque = nombre_tanque
        self.datos_lote    = datos_lote
        self.exitoso       = False

        self.title(f"Traslado a Cosecha — {nombre_tanque}")
        self.geometry("640x720")
        self.minsize(580, 560)
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-640)//2}+{(sh-720)//2}")
        self.transient(parent)
        self.grab_set()
        self._construir()

    # ------------------------------------------------------------------
    def _construir(self):
        for w in self.winfo_children():
            w.destroy()

        _construir_header_modal(self, f"Traslado Parcial a Cosecha  —  {self.nombre_tanque}")

        # ── Botones fijos fuera del scroll (siempre visibles) ───────────
        btns = ctk.CTkFrame(self, fg_color=COLOR_BG_PRINCIPAL,
                            border_width=1, border_color=COLOR_BORDE)
        btns.pack(fill="x", side="bottom")
        crear_boton_secundario(btns, "Cancelar", self.destroy, 120).pack(
            side="right", padx=(8, 16), pady=12)
        crear_boton_primario(btns, "Confirmar Traslado", self._confirmar, 190).pack(
            side="right", pady=12)

        scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO,
        )
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # ── Resumen del lote origen ──────────────────────────────────────
        info = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=8,
                            border_width=1, border_color=COLOR_BORDE)
        info.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(info, text="LOTE EN ORIGEN",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=16, pady=(12, 4))

        datos_row = ctk.CTkFrame(info, fg_color="transparent")
        datos_row.pack(fill="x", padx=16, pady=(0, 12))
        d = self.datos_lote
        for lbl, val in [
            ("Estanque",  self.nombre_tanque),
            ("Disponibles", f"{d['cantidad_actual']:,} peces"),
            ("Etapa",     d["etapa_actual"]),
            ("Gramaje",   f"{d['gramaje']} g"),
        ]:
            b = ctk.CTkFrame(datos_row, fg_color="transparent")
            b.pack(side="left", padx=14)
            ctk.CTkLabel(b, text=lbl,
                         font=cargar_fuente("Montserrat", 9),
                         text_color=COLOR_TEXTO_SECUNDARIO).pack()
            ctk.CTkLabel(b, text=str(val),
                         font=cargar_fuente("Montserrat", 11, "bold"),
                         text_color=COLOR_TEXTO_PRIMARIO).pack()

        # ── Aviso informativo ────────────────────────────────────────────
        aviso = ctk.CTkFrame(inner, fg_color="#E8F5EE", corner_radius=8,
                             border_width=1, border_color=COLOR_DISPONIBLE)
        aviso.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(aviso,
                     text="ℹ️  El estanque origen permanecerá OCUPADO con la cantidad restante.\n"
                          "    Este movimiento NO genera bajas ni registros de mortalidad.",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_DISPONIBLE,
                     justify="left").pack(padx=16, pady=10)

        _divisor(inner)

        # ── Selección de estanque destino ────────────────────────────────
        _seccion(inner, "Estanque de Cosecha Destino")

        self._cosecha_disponibles = obtener_estanques_cosecha_disponibles()

        if not self._cosecha_disponibles:
            ctk.CTkLabel(inner,
                         text="⚠  No hay estanques de cosecha disponibles.\n"
                              "Registra un estanque de tipo 'Cosecha' o 'Cosecha Máxima'.",
                         font=cargar_fuente("Montserrat", 11),
                         text_color=COLOR_MANTENIMIENTO,
                         justify="left").pack(pady=20)
            crear_boton_secundario(inner, "Cerrar", self.destroy, 120).pack(pady=8)
            return

        # ComboBox con nombres de estanques de cosecha
        nombres_cosecha = [e[1] for e in self._cosecha_disponibles]
        crear_label_seccion(inner, "Estanque destino").pack(anchor="w", pady=(8, 2))
        self.combo_dest = ctk.CTkComboBox(
            inner, values=nombres_cosecha,
            command=self._actualizar_info_destino,
            width=380, height=36,
            border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO,
            button_color=COLOR_NAVY_MEDIO, button_hover_color=COLOR_NAVY_CLARO,
            dropdown_fg_color="white", dropdown_text_color=COLOR_TEXTO_PRIMARIO,
            font=cargar_fuente("Montserrat", 11), corner_radius=6,
        )
        self.combo_dest.set(nombres_cosecha[0])
        self.combo_dest.pack(anchor="w")

        # Card de info del estanque seleccionado
        self._info_destino_frame = ctk.CTkFrame(inner, fg_color="transparent")
        self._info_destino_frame.pack(fill="x", pady=(8, 0))
        self._actualizar_info_destino(nombres_cosecha[0])

        _divisor(inner)

        # ── Cantidad a trasladar ─────────────────────────────────────────
        _seccion(inner, "Cantidad a Trasladar")
        crear_label_seccion(inner,
                            f"Alevines a mover (máx. {d['cantidad_actual']:,})").pack(
            anchor="w", pady=(8, 2))
        self.entry_cantidad = crear_entry_corporativo(inner, "Ej. 500")
        self.entry_cantidad.pack(anchor="w")
        self.entry_cantidad.bind("<KeyRelease>", self._preview_densidad)

        # Label preview de densidad
        self._label_densidad_preview = ctk.CTkLabel(
            inner, text="",
            font=cargar_fuente("Montserrat", 10),
            text_color=COLOR_TEXTO_SECUNDARIO,
            anchor="w", justify="left",
        )
        self._label_densidad_preview.pack(anchor="w", pady=(6, 0))

        # Label de peces restantes en origen
        self._label_restantes = ctk.CTkLabel(
            inner, text="",
            font=cargar_fuente("Montserrat", 10, "bold"),
            text_color=COLOR_NAVY_MEDIO,
            anchor="w",
        )
        self._label_restantes.pack(anchor="w", pady=(2, 0))

        _divisor(inner)

        # ── Gramaje y observaciones ──────────────────────────────────────
        _seccion(inner, "Datos Adicionales")
        crear_label_seccion(inner, "Gramaje actual (g)").pack(anchor="w", pady=(8, 2))
        self.entry_gramaje = crear_entry_corporativo(inner, "Ej. 45.00")
        self.entry_gramaje.pack(anchor="w")
        # Pre-rellenar gramaje desde el lote
        self.entry_gramaje.insert(0, str(d.get("gramaje", "") or ""))

        crear_label_seccion(inner, "Observaciones (opcional)").pack(anchor="w", pady=(10, 2))
        self.entry_obs = crear_entry_corporativo(inner, "Ej. Traslado para venta mayoreo")
        self.entry_obs.pack(anchor="w")

    # ------------------------------------------------------------------
    def _obtener_dest_seleccionado(self):
        """Retorna la tupla (id, nombre, capacidad, tipo, cant_actual) del destino."""
        nombre = self.combo_dest.get()
        return next((e for e in self._cosecha_disponibles if e[1] == nombre), None)

    # ------------------------------------------------------------------
    def _actualizar_info_destino(self, nombre):
        """Redibuja la card de info del estanque destino seleccionado."""
        for w in self._info_destino_frame.winfo_children():
            w.destroy()

        dest = next((e for e in self._cosecha_disponibles if e[1] == nombre), None)
        if not dest:
            return

        id_dest, nombre_dest, cap_m3, tipo_est, cant_actual = dest

        # Color y etiqueta según tipo
        if tipo_est == "CosechaMaxima":
            tipo_color  = COLOR_TIPO_COSECHA_MAX
            tipo_label  = "🏭  COSECHA MÁXIMA"
            desc_tipo   = ("Optimizado para extracción de grandes volúmenes en "
                           "una sola operación de cosecha masiva.")
        else:
            tipo_color  = COLOR_TIPO_COSECHA
            tipo_label  = "🌿  COSECHA MÍNIMA"
            desc_tipo   = (f"Habilitado para cosechas incrementales de bajo volumen. "
                           f"Tope máximo por cosecha: {self.TOPE_COSECHA_MINIMA:,} alevines.")

        card = ctk.CTkFrame(self._info_destino_frame,
                            fg_color="#F8FAFC", corner_radius=8,
                            border_width=2, border_color=tipo_color)
        card.pack(fill="x")

        # Header del card
        hdr = ctk.CTkFrame(card, fg_color=tipo_color, height=28, corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text=f"  {tipo_label}",
                     font=cargar_fuente("Montserrat", 9, "bold"),
                     text_color="white").pack(side="left", pady=4)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="x", padx=14, pady=8)

        # Descripción del propósito
        ctk.CTkLabel(body, text=desc_tipo,
                     font=cargar_fuente("Montserrat", 9),
                     text_color=COLOR_TEXTO_SECUNDARIO,
                     wraplength=480, justify="left").pack(anchor="w", pady=(0, 6))

        # KPIs
        kpi_row = ctk.CTkFrame(body, fg_color="transparent")
        kpi_row.pack(fill="x")
        densidad_actual = cant_actual / cap_m3 if cap_m3 > 0 else 0
        libre = max(0, int(cap_m3 * DENSIDAD_LIMITE_PELIGRO) - cant_actual)

        for lbl, val, color in [
            ("Capacidad",       f"{cap_m3} m³",           COLOR_NAVY_MEDIO),
            ("Alevines actuales", f"{cant_actual:,}",      COLOR_OCUPADO if cant_actual > 0 else COLOR_TEXTO_SECUNDARIO),
            ("Densidad actual",  f"{densidad_actual:.1f} /m³", COLOR_DISPONIBLE if densidad_actual < DENSIDAD_LIMITE_ADVERTENCIA else COLOR_OCUPADO),
            ("Espacio libre",   f"≈ {libre:,}",            COLOR_DISPONIBLE),
        ]:
            b = ctk.CTkFrame(kpi_row, fg_color="transparent")
            b.pack(side="left", padx=12)
            ctk.CTkLabel(b, text=val,
                         font=cargar_fuente("Montserrat", 12, "bold"),
                         text_color=color).pack()
            ctk.CTkLabel(b, text=lbl,
                         font=cargar_fuente("Montserrat", 8),
                         text_color=COLOR_TEXTO_SECUNDARIO).pack()

        # Actualizar preview de densidad si ya hay cantidad ingresada
        self._preview_densidad()

    # ------------------------------------------------------------------
    def _preview_densidad(self, event=None):
        """Actualiza el label de preview de densidad en tiempo real."""
        # Guard: estos widgets se crean DESPUÉS del combobox en _construir(),
        # por lo que la primera llamada desde _actualizar_info_destino llega
        # antes de que existan. Salir silenciosamente es suficiente.
        if not hasattr(self, "entry_cantidad") or not hasattr(self, "_label_densidad_preview"):
            return

        dest = self._obtener_dest_seleccionado()
        if not dest:
            return
        id_dest, nombre_dest, cap_m3, tipo_est, cant_actual = dest

        try:
            cant = int(self.entry_cantidad.get())
        except (ValueError, AttributeError):
            self._label_densidad_preview.configure(text="")
            self._label_restantes.configure(text="")
            return

        # Densidad resultante en destino
        total_dest = cant_actual + cant
        nivel, titulo, msg, color_hex, puede = calcular_densidad(total_dest, cap_m3)

        if nivel == "peligro":
            txt = f"🚫 DENSIDAD CRÍTICA en destino: {total_dest/cap_m3:.1f} peces/m³  →  Excede el límite"
            color = COLOR_MANTENIMIENTO
        elif nivel == "advertencia":
            txt = f"⚠️  Densidad elevada en destino: {total_dest/cap_m3:.1f} peces/m³  (límite: {DENSIDAD_LIMITE_PELIGRO})"
            color = COLOR_OCUPADO
        else:
            txt = f"✅  Densidad óptima en destino: {total_dest/cap_m3:.1f} peces/m³"
            color = COLOR_DISPONIBLE

        self._label_densidad_preview.configure(text=txt, text_color=color)

        # Restantes en origen
        restantes = self.datos_lote["cantidad_actual"] - cant
        if restantes < 0:
            self._label_restantes.configure(
                text=f"⛔ Cantidad excede el disponible ({self.datos_lote['cantidad_actual']:,})",
                text_color=COLOR_MANTENIMIENTO)
        else:
            self._label_restantes.configure(
                text=f"Quedarán en origen:  {restantes:,} peces",
                text_color=COLOR_NAVY_MEDIO)

    # ------------------------------------------------------------------
    def _confirmar(self):
        dest = self._obtener_dest_seleccionado()
        if not dest:
            messagebox.showerror("Error", "No se encontró el estanque destino seleccionado.")
            return

        id_dest, nombre_dest, cap_m3, tipo_est, cant_actual_dest = dest

        # ── Validar cantidad ────────────────────────────────────────────
        cant_str = self.entry_cantidad.get().strip()
        if not cant_str or not cant_str.isdigit():
            messagebox.showwarning("Campo requerido", "Ingresa una cantidad válida (número entero).")
            return
        cant = int(cant_str)
        max_disp = self.datos_lote["cantidad_actual"]
        if cant <= 0 or cant > max_disp:
            messagebox.showwarning("Cantidad inválida",
                f"La cantidad debe ser entre 1 y {max_disp:,}.")
            return

        # ── Validar gramaje ─────────────────────────────────────────────
        try:
            gramaje = float(self.entry_gramaje.get().replace(",", "."))
            if gramaje <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Gramaje inválido", "Ingresa un gramaje válido mayor a 0.")
            return

        # ── Validar densidad en destino ─────────────────────────────────
        total_dest = cant_actual_dest + cant
        nivel, titulo_d, msg_d, color_d, puede = calcular_densidad(total_dest, cap_m3)

        if nivel == "peligro":
            # Mostrar mensaje de bloqueo con sugerencia
            libre = max(0, int(cap_m3 * DENSIDAD_LIMITE_PELIGRO) - cant_actual_dest)
            msg_bloqueo = (
                f"{msg_d}\n\n"
                f"💡 Sugerencia: Este estanque puede recibir como máximo "
                f"{libre:,} alevines más.\n"
                f"Considere seleccionar otro estanque de cosecha disponible."
            )
            messagebox.showerror(titulo_d, msg_bloqueo)
            return

        elif nivel == "advertencia":
            confirmado = messagebox.askyesno(
                titulo_d,
                f"{msg_d}\n\n"
                f"⚠️ El estanque destino '{nombre_dest}' quedará en alta densidad.\n"
                f"Se recomienda programar una cosecha pronto para reducir el estrés.\n\n"
                f"¿Deseas continuar con el traslado?"
            )
            if not confirmado:
                return

        # ── Validar que el destino no tenga mantenimiento programado ────
        if not validar_estanque_disponible(id_dest, mostrar_mensaje=True):
            return

        # ── Ejecutar el traslado ────────────────────────────────────────
        obs = self.entry_obs.get().strip()
        resultado = registrar_traslado_parcial_cosecha_db(
            id_lote_origen=self.datos_lote["id_lote"],
            id_tanque_origen=self.id_tanque,
            id_tanque_destino=id_dest,
            cantidad=cant,
            gramaje=gramaje,
            observaciones=obs,
        )

        if resultado is True:
            restantes = max_disp - cant
            nueva_densidad = total_dest / cap_m3 if cap_m3 > 0 else 0

            msg_exito = (
                f"✅  Traslado parcial registrado exitosamente\n\n"
                f"  Origen:    {self.nombre_tanque}  →  {restantes:,} peces restantes\n"
                f"  Destino:   {nombre_dest}  →  {total_dest:,} peces totales\n"
                f"  Trasladados: {cant:,} peces\n"
                f"  Densidad destino: {nueva_densidad:.1f} peces/m³\n"
            )
            if nivel == "advertencia":
                msg_exito += ("\n⚠️  Densidad alta en destino. "
                              "Se recomienda programar cosecha pronto.")

            messagebox.showinfo("Traslado Parcial Completado", msg_exito)
            self.exitoso = True
            self.destroy()
        else:
            messagebox.showerror("Error al registrar",
                f"No se pudo completar el traslado:\n\n{resultado}")


# ============================================
# MODAL INCIDENCIA
# ============================================
class ModalIncidencia(ctk.CTkToplevel):
    TIPOS = ["Enfermedad", "Tratamiento", "Mortalidad", "Comportamiento", "Incidencia Técnica", "Otro"]
    ALERTAS = ["Normal", "Alerta", "Crítico"]

    def __init__(self, parent, id_lote, nombre_tanque, no_lote):
        super().__init__(parent)
        self.id_lote       = id_lote
        self.nombre_tanque = nombre_tanque
        self.no_lote       = no_lote
        self.exitosa       = False

        self.title(f"Registrar Incidencia — {nombre_tanque}")
        self.geometry("540x700")
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-540)//2}+{(sh-700)//2}")
        self.transient(parent)
        self.grab_set()
        self._construir()

    def _construir(self):
        _construir_header_modal(self, f"Incidencia  —  {self.nombre_tanque}")
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE, scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # Info lote
        info = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=8,
                            border_width=1, border_color=COLOR_BORDE)
        info.pack(fill="x", pady=(0,16))
        crear_label_seccion(info, "Certificado de Sanidad").pack(anchor="w", padx=16, pady=(12,2))
        ctk.CTkLabel(info, text=f"{self.no_lote}  ·  {self.nombre_tanque}",
                     font=cargar_fuente("Montserrat",13,"bold"),
                     text_color=COLOR_TEXTO_PRIMARIO).pack(anchor="w", padx=16, pady=(0,12))

        _seccion(inner, "Tipo de Incidencia")
        TIPO_COLORES = {"Enfermedad":"#B02020","Tratamiento":"#1B3A6B",
                        "Mortalidad":"#C07A00","Comportamiento":"#1A7A4A",
                        "Incidencia Técnica":"#6D3DBF","Otro":"#5A6A7A"}
        self.tipo_var = ctk.StringVar(value="Enfermedad")
        tipos_frame = ctk.CTkFrame(inner, fg_color="transparent")
        tipos_frame.pack(fill="x", pady=(8,0))
        for t in self.TIPOS:
            ctk.CTkRadioButton(tipos_frame, text=t, variable=self.tipo_var, value=t,
                               font=cargar_fuente("Montserrat",11),
                               fg_color=TIPO_COLORES.get(t, COLOR_NAVY_MEDIO),
                               hover_color=COLOR_NAVY_CLARO,
                               command=self._toggle_campos).pack(anchor="w", pady=2)

        _divisor(inner)
        _seccion(inner, "Descripción")

        crear_label_seccion(inner,"Descripción / Síntomas").pack(anchor="w", pady=(8,2))
        self.entry_desc = crear_entry_corporativo(inner, "Describe la incidencia...")
        self.entry_desc.pack(anchor="w")

        crear_label_seccion(inner,"Acción a realizar").pack(anchor="w", pady=(10,2))
        self.entry_accion = crear_entry_corporativo(inner, "¿Qué se hará al respecto?")
        self.entry_accion.pack(anchor="w")

        crear_label_seccion(inner,"Responsable").pack(anchor="w", pady=(10,2))
        self.entry_resp = crear_entry_corporativo(inner, "Nombre del responsable")
        self.entry_resp.pack(anchor="w")

        crear_label_seccion(inner,"Nivel de alerta").pack(anchor="w", pady=(10,2))
        self.combo_alerta = ctk.CTkComboBox(inner, values=self.ALERTAS,
            width=340, height=36, border_color=COLOR_BORDE, fg_color="#F8FAFC",
            text_color=COLOR_TEXTO_PRIMARIO, button_color=COLOR_NAVY_MEDIO,
            font=cargar_fuente("Montserrat",11), corner_radius=6)
        self.combo_alerta.set("Normal")
        self.combo_alerta.pack(anchor="w")

        # Campos extra (Mortalidad y Tratamiento)
        self._frame_extra = ctk.CTkFrame(inner, fg_color="transparent")
        self._frame_extra.pack(fill="x")
        self._toggle_campos()

        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=20)
        crear_boton_secundario(btns, "Cancelar", self.destroy, 120).pack(side="right", padx=(8,0))
        crear_boton_primario(btns, "Guardar Incidencia", self._guardar, 190).pack(side="right")

    def _toggle_campos(self):
        for w in self._frame_extra.winfo_children(): w.destroy()
        tipo = self.tipo_var.get()
        if tipo == "Mortalidad":
            _divisor(self._frame_extra)
            _seccion(self._frame_extra, "Datos de Mortalidad")
            crear_label_seccion(self._frame_extra, "Cantidad de bajas (descuenta del lote)").pack(anchor="w", pady=(8,2))
            self.entry_bajas = crear_entry_corporativo(self._frame_extra, "Ej. 50")
            self.entry_bajas.pack(anchor="w")
        elif tipo == "Tratamiento":
            _divisor(self._frame_extra)
            _seccion(self._frame_extra, "Datos del Tratamiento")
            for attr, label, ph in [
                ("entry_med",  "Medicamento",  "Nombre del medicamento"),
                ("entry_dos",  "Dosis",        "Ej. 5ml/100L"),
                ("entry_dur",  "Duración",     "Ej. 7 días"),
            ]:
                crear_label_seccion(self._frame_extra, label).pack(anchor="w", pady=(8,2))
                e = crear_entry_corporativo(self._frame_extra, ph)
                e.pack(anchor="w")
                setattr(self, attr, e)
        elif tipo == "Enfermedad":
            _divisor(self._frame_extra)
            _seccion(self._frame_extra, "Datos de Enfermedad")
            crear_label_seccion(self._frame_extra, "Diagnóstico").pack(anchor="w", pady=(8,2))
            self.entry_diag = crear_entry_corporativo(self._frame_extra, "Diagnóstico preliminar")
            self.entry_diag.pack(anchor="w")
        elif tipo == "Incidencia Técnica":
            _divisor(self._frame_extra)
            _seccion(self._frame_extra, "Datos de la Incidencia Técnica")
            for attr, label, ph in [
                ("entry_tec_equipo",    "Equipo / Sistema afectado",  "Ej. Bomba de agua, aireador, filtro..."),
                ("entry_tec_falla",     "Tipo de falla",               "Ej. Falla eléctrica, rotura, obstrucción..."),
                ("entry_tec_impacto",   "Impacto en el cultivo",       "Ej. Reducción de oxígeno, suspensión de flujo..."),
                ("entry_tec_proveedor", "Técnico / Proveedor",         "Nombre del técnico o empresa"),
            ]:
                crear_label_seccion(self._frame_extra, label).pack(anchor="w", pady=(8,2))
                e = crear_entry_corporativo(self._frame_extra, ph)
                e.pack(anchor="w")
                setattr(self, attr, e)

    def _guardar(self):
        tipo = self.tipo_var.get()
        desc = self.entry_desc.get().strip()
        accion = self.entry_accion.get().strip()
        if not desc:
            messagebox.showwarning("Campo requerido", "La descripción es obligatoria"); return
        bajas = 0
        med = dos = dur = ""
        if tipo == "Mortalidad":
            try: bajas = int(getattr(self, "entry_bajas", None).get() or "0")
            except: bajas = 0
        elif tipo == "Tratamiento":
            med = getattr(self, "entry_med", None)
            dos = getattr(self, "entry_dos", None)
            dur = getattr(self, "entry_dur", None)
            med = med.get().strip() if med else ""
            dos = dos.get().strip() if dos else ""
            dur = dur.get().strip() if dur else ""
        elif tipo == "Enfermedad":
            diag = getattr(self, "entry_diag", None)
            if diag: desc += f" | Diagnóstico: {diag.get().strip()}"
        elif tipo == "Incidencia Técnica":
            partes = []
            for attr, etiq in [
                ("entry_tec_equipo",    "Equipo"),
                ("entry_tec_falla",     "Falla"),
                ("entry_tec_impacto",   "Impacto"),
                ("entry_tec_proveedor", "Técnico/Proveedor"),
            ]:
                val = getattr(self, attr, None)
                if val:
                    v = val.get().strip()
                    if v:
                        partes.append(f"{etiq}: {v}")
            if partes:
                desc += " | " + " | ".join(partes)

        ok = registrar_incidencia_db(
            id_lote=self.id_lote, tipo=tipo, descripcion=desc,
            accion=accion, responsable=self.entry_resp.get().strip(),
            cantidad_bajas=bajas, medicamento=med, dosis=dos, duracion=dur,
            nivel_alerta=self.combo_alerta.get())
        if ok:
            msg = f"Incidencia ({tipo}) registrada correctamente"
            if bajas > 0:
                msg += f"\n{bajas} bajas descontadas del lote"
            messagebox.showinfo("✓ Incidencia registrada", msg)
            self.exitosa = True; self.destroy()
        else:
            messagebox.showerror("Error", "No se pudo guardar la incidencia.")


# ============================================
# MODAL ÁRBOL DE LOTE
# ============================================
class ModalArbolLote(ctk.CTkToplevel):
    """Vista árbol completa del lote: padre → hijos → nietos con datos desplegables."""
    ESTADO_COLORES = {
        "Activo":   (COLOR_DISPONIBLE, COLOR_DISPONIBLE_BG),
        "Movido":   (COLOR_OCUPADO,    COLOR_OCUPADO_BG),
        "Dividido": (COLOR_NAVY_CLARO, "#E8EEF5"),
        "Cosechado":(COLOR_MANTENIMIENTO, COLOR_MANTENIMIENTO_BG),
    }
    ETAPA_COLORES = {
        "Alevinaje":  "#A78BFA",
        "Preengorda": "#4FC3F7",
        "Engorda":    COLOR_ACENTO_DORADO,
        "Cosecha":    COLOR_DISPONIBLE,
    }

    def __init__(self, parent, id_lote_origen, titulo_lote=""):
        super().__init__(parent)
        self.id_lote_origen = id_lote_origen
        self.titulo_lote    = titulo_lote
        self.title(f"Árbol de Producción — {titulo_lote}")
        self.geometry("1100x740")
        self.minsize(900, 600)
        self.resizable(True, True)
        self.configure(fg_color="#0D1B2A")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-1100)//2}+{(sh-740)//2}")
        self.transient(parent)
        self.grab_set()
        self._construir()

    def _construir(self):
        for w in self.winfo_children(): w.destroy()
        # Header
        hdr = ctk.CTkFrame(self, fg_color="#0A1628", height=64, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        left = ctk.CTkFrame(hdr, fg_color="transparent")
        left.pack(side="left", padx=24, fill="y")
        ctk.CTkLabel(left, text="ÁRBOL DE PRODUCCIÓN",
                     font=cargar_fuente("Montserrat",9,"bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(14,0))
        ctk.CTkLabel(left, text=self.titulo_lote,
                     font=cargar_fuente("Montserrat",16,"bold"),
                     text_color="white").pack(anchor="w")
        ctk.CTkButton(hdr, text="✕  Cerrar", command=self.destroy,
                      width=110, height=36, fg_color=COLOR_NAVY_MEDIO,
                      hover_color=COLOR_NAVY_CLARO, text_color="white",
                      font=cargar_fuente("Montserrat",11,"bold"),
                      corner_radius=6).pack(side="right", padx=24, pady=14)
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        scroll = ctk.CTkScrollableFrame(self, fg_color="#0D1B2A",
            scrollbar_button_color="#1B3A6B", scrollbar_button_hover_color="#2D5AA0")
        scroll.pack(fill="both", expand=True)
        body = ctk.CTkFrame(scroll, fg_color="transparent")
        body.pack(fill="x", padx=28, pady=20)

        # Construir árbol
        raiz_id = obtener_lote_raiz(self.id_lote_origen)
        arbol = obtener_arbol_lote(raiz_id)
        if arbol:
            self._render_nodo(body, arbol, nivel=0)
        else:
            ctk.CTkLabel(body, text="No se encontraron datos del árbol.",
                         font=cargar_fuente("Montserrat",12),
                         text_color="#5A7A9A").pack(pady=40)

    def _render_nodo(self, parent, nodo, nivel=0):
        indent = nivel * 32
        color_est, bg_est = self.ESTADO_COLORES.get(nodo["status"], ("#7A9BBF","#1A2E45"))
        etapa_color = self.ETAPA_COLORES.get(nodo["etapa"], "#7A9BBF")

        # Marco del nodo
        nodo_frame = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=10,
                                  border_width=2 if nivel==0 else 1,
                                  border_color=COLOR_ACENTO_DORADO if nivel==0 else "#1E3A5F")
        nodo_frame.pack(fill="x", padx=(indent, 0), pady=(0,4))

        # Conector visual
        if nivel > 0:
            ctk.CTkLabel(nodo_frame, text="└─ " if nivel==1 else "   └─ ",
                         font=cargar_fuente("Montserrat",11),
                         text_color=COLOR_ACENTO_DORADO).pack(anchor="w", padx=8, pady=(8,0))

        # Header del nodo
        hdr = ctk.CTkFrame(nodo_frame, fg_color="#0A1628" if nivel==0 else "#0D1B2A",
                           corner_radius=0, height=40)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        hdr_inner = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_inner.pack(side="left", fill="y", padx=14)

        # Nivel badge
        if nivel == 0:
            lbl_nivel = "PADRE"
        elif nivel == 1:
            lbl_nivel = "HIJO"
        else:
            lbl_nivel = f"NIV.{nivel}"

        ctk.CTkLabel(hdr_inner, text=lbl_nivel,
                     font=cargar_fuente("Montserrat",8,"bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(side="left", pady=10, padx=(0,8))
        ctk.CTkLabel(hdr_inner, text=nodo["nombre_tanque"],
                     font=cargar_fuente("Montserrat",12,"bold"),
                     text_color="white").pack(side="left", pady=10)

        # Pill de estado
        pill_status = ctk.CTkFrame(hdr, fg_color=bg_est, corner_radius=10)
        pill_status.pack(side="left", padx=8, pady=8)
        ctk.CTkLabel(pill_status, text=f"  ⬤  {nodo['status']}  ",
                     font=cargar_fuente("Montserrat",9,"bold"),
                     text_color=color_est).pack(padx=2, pady=3)

        # Pill de etapa
        pill_etapa = ctk.CTkFrame(hdr, fg_color="#1A2E45", corner_radius=10)
        pill_etapa.pack(side="left", padx=4, pady=8)
        ctk.CTkLabel(pill_etapa, text=f"  {nodo['etapa']}  ",
                     font=cargar_fuente("Montserrat",9,"bold"),
                     text_color=etapa_color).pack(padx=2, pady=3)

        # Body del nodo — datos principales
        body_nodo = ctk.CTkFrame(nodo_frame, fg_color="transparent")
        body_nodo.pack(fill="x", padx=14, pady=(8,0))

        # KPIs del nodo en fila
        kpis = ctk.CTkFrame(body_nodo, fg_color="#0D1B2A", corner_radius=8)
        kpis.pack(fill="x", pady=(0,8))
        kpi_inner = ctk.CTkFrame(kpis, fg_color="transparent")
        kpi_inner.pack(fill="x", padx=12, pady=10)

        for lbl, val, color in [
            ("Peces",       f"{nodo['cantidad']:,}",     "white"),
            ("Gramaje",     f"{nodo['gramaje']} g",      "#4FC3F7"),
            ("Ingreso",     nodo["fecha"],                "#7A9BBF"),
            ("Hijos",       str(len(nodo["hijos"])),      COLOR_ACENTO_DORADO),
        ]:
            b = ctk.CTkFrame(kpi_inner, fg_color="transparent")
            b.pack(side="left", padx=16)
            ctk.CTkLabel(b, text=val, font=cargar_fuente("Montserrat",14,"bold"),
                         text_color=color).pack()
            ctk.CTkLabel(b, text=lbl, font=cargar_fuente("Montserrat",8),
                         text_color="#5A7A9A").pack()

        # Secciones desplegables
        self._seccion_desplegable(body_nodo, "🔬  Pruebas de Inocuidad",
                                  nodo["id_lote"], "inocuidad")
        self._seccion_desplegable(body_nodo, "⚠️  Incidencias",
                                  nodo["id_lote"], "incidencias")

        ctk.CTkFrame(nodo_frame, fg_color="transparent", height=8).pack()

        # Renderizar hijos
        if nodo["hijos"]:
            hijos_frame = ctk.CTkFrame(parent, fg_color="transparent")
            hijos_frame.pack(fill="x", padx=(indent + 20, 0), pady=(0, 8))
            for hijo in nodo["hijos"]:
                self._render_nodo(hijos_frame, hijo, nivel+1)

    def _seccion_desplegable(self, parent, titulo, id_lote, tipo):
        """Sección colapsable con datos de inocuidad o incidencias."""
        estado_var = ctk.BooleanVar(value=False)
        container = ctk.CTkFrame(parent, fg_color="transparent")
        container.pack(fill="x", pady=2)

        contenido = ctk.CTkFrame(container, fg_color="#0A1628", corner_radius=6)

        def toggle():
            if estado_var.get():
                contenido.pack_forget()
                estado_var.set(False)
                btn_toggle.configure(text=f"▶  {titulo}")
            else:
                contenido.pack(fill="x", pady=(2,0))
                estado_var.set(True)
                btn_toggle.configure(text=f"▼  {titulo}")
                # Cargar datos solo al abrir
                for w in contenido.winfo_children(): w.destroy()
                if tipo == "inocuidad":
                    self._render_inocuidad_mini(contenido, id_lote)
                else:
                    self._render_incidencias_mini(contenido, id_lote)

        btn_toggle = ctk.CTkButton(container,
            text=f"▶  {titulo}",
            command=toggle,
            height=28, anchor="w",
            font=cargar_fuente("Montserrat",10),
            fg_color="#1A2E45", hover_color="#1E3A5F",
            text_color="#7A9BBF", corner_radius=4)
        btn_toggle.pack(fill="x")

    def _render_inocuidad_mini(self, parent, id_lote):
        DCOL = {"Apto para consumo": ("#1A7A4A","#E8F5EE"),
                "No apto para consumo": ("#B02020","#FDE8E8"),
                "En proceso / Pendiente resultado": ("#C07A00","#FFF4DC"),
                "Condicional (requiere tratamiento)": ("#2D5AA0","#E8EEF5")}
        pruebas = obtener_pruebas_inocuidad(id_lote)
        if not pruebas:
            ctk.CTkLabel(parent, text="  Sin pruebas registradas.",
                         font=cargar_fuente("Montserrat",10),
                         text_color="#5A7A9A").pack(anchor="w", padx=12, pady=8)
            return
        for p in pruebas:
            cd, bd = DCOL.get(p["dictamen"], ("#7A9BBF","#1A2E45"))
            fila = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=6)
            fila.pack(fill="x", padx=8, pady=3)
            top = ctk.CTkFrame(fila, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(6,2))
            pill = ctk.CTkFrame(top, fg_color=bd, corner_radius=8)
            pill.pack(side="left")
            ctk.CTkLabel(pill, text=f"  ⬤  {p['dictamen']}  ",
                         font=cargar_fuente("Montserrat",9,"bold"),
                         text_color=cd).pack(padx=2, pady=2)
            ctk.CTkLabel(top, text=p["fecha"],
                         font=cargar_fuente("Montserrat",9),
                         text_color="#7A9BBF").pack(side="right")
            datos = ctk.CTkFrame(fila, fg_color="transparent")
            datos.pack(fill="x", padx=10, pady=(2,6))
            for lbl, val in [("No.Control", p["no_control"]),
                              ("Por", p["realizada_por"]),
                              ("Resultado", p["resultado"])]:
                ctk.CTkLabel(datos, text=f"{lbl}: ",
                             font=cargar_fuente("Montserrat",9),
                             text_color="#5A7A9A").pack(side="left")
                ctk.CTkLabel(datos, text=f"{val}  ",
                             font=cargar_fuente("Montserrat",9,"bold"),
                             text_color="white").pack(side="left")

    def _render_incidencias_mini(self, parent, id_lote):
        TCOL = {"Enfermedad":"#B02020","Tratamiento":"#2D5AA0",
                "Mortalidad":"#C07A00","Comportamiento":"#1A7A4A","Otro":"#7A9BBF"}
        ACOL = {"Normal":"#4FC3F7","Alerta":"#C07A00","Crítico":"#B02020"}
        incidencias = obtener_incidencias_lote(id_lote)
        if not incidencias:
            ctk.CTkLabel(parent, text="  Sin incidencias registradas.",
                         font=cargar_fuente("Montserrat",10),
                         text_color="#5A7A9A").pack(anchor="w", padx=12, pady=8)
            return
        for inc in incidencias:
            ct = TCOL.get(inc["tipo"], "#7A9BBF")
            ca = ACOL.get(inc["nivel"], "#4FC3F7")
            fila = ctk.CTkFrame(parent, fg_color="#132338", corner_radius=6)
            fila.pack(fill="x", padx=8, pady=3)
            top = ctk.CTkFrame(fila, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(6,2))
            ctk.CTkLabel(top, text=inc["tipo"],
                         font=cargar_fuente("Montserrat",10,"bold"),
                         text_color=ct).pack(side="left")
            if inc["nivel"] != "Normal":
                ctk.CTkLabel(top, text=f"  ● {inc['nivel']}",
                             font=cargar_fuente("Montserrat",9,"bold"),
                             text_color=ca).pack(side="left")
            ctk.CTkLabel(top, text=inc["fecha"],
                         font=cargar_fuente("Montserrat",9),
                         text_color="#7A9BBF").pack(side="right")
            body_inc = ctk.CTkFrame(fila, fg_color="transparent")
            body_inc.pack(fill="x", padx=10, pady=(2,6))
            ctk.CTkLabel(body_inc, text=inc["descripcion"],
                         font=cargar_fuente("Montserrat",9),
                         text_color="#A0B4C8",
                         wraplength=600, justify="left").pack(anchor="w")
            if inc["bajas"] > 0:
                ctk.CTkLabel(body_inc, text=f"💀 {inc['bajas']} bajas",
                             font=cargar_fuente("Montserrat",9,"bold"),
                             text_color=TCOL["Mortalidad"]).pack(anchor="w")

# ============================================
# MODAL REGISTRAR PRUEBA DE INOCUIDAD
# ============================================
class ModalInocuidad(ctk.CTkToplevel):
    """
    Modal para registrar una nueva prueba de inocuidad de un lote/estanque.
    Diseño dark corporativo coherente con el resto del sistema.
    """
    DICTAMENES = [
        "En proceso / Pendiente resultado",
        "Apto para consumo",
        "Condicional (requiere tratamiento)",
        "No apto para consumo",
    ]
    DICTAMEN_COLORES = {
        "Apto para consumo":                     COLOR_DISPONIBLE,
        "No apto para consumo":                  COLOR_MANTENIMIENTO,
        "En proceso / Pendiente resultado":       COLOR_OCUPADO,
        "Condicional (requiere tratamiento)":     COLOR_NAVY_CLARO,
    }

    def __init__(self, parent, id_lote, nombre_tanque, no_lote):
        super().__init__(parent)
        self.id_lote       = id_lote
        self.nombre_tanque = nombre_tanque
        self.no_lote       = no_lote
        self.exitosa       = False

        self.title(f"Prueba de Inocuidad — {nombre_tanque}")
        self.geometry("540x660")
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-540)//2}+{(sh-660)//2}")

        self.transient(parent)
        self.grab_set()
        self._construir()

    def _construir(self):
        # Header
        _construir_header_modal(self, f"Prueba de Inocuidad  —  {self.nombre_tanque}")

        scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO,
        )
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        # Info card resumen del lote
        info = ctk.CTkFrame(inner, fg_color=COLOR_BG_TARJETA, corner_radius=8,
                            border_width=1, border_color=COLOR_BORDE)
        info.pack(fill="x", pady=(0, 16))
        crear_label_seccion(info, "Lote de producción").pack(anchor="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(info,
                     text=f"{self.no_lote}  ·  {self.nombre_tanque}",
                     font=cargar_fuente("Montserrat", 13, "bold"),
                     text_color=COLOR_TEXTO_PRIMARIO).pack(anchor="w", padx=16, pady=(0, 12))

        _divisor(inner)

        # ── Campos del formulario ─────────────────────────────────────────
        _seccion(inner, "Datos de la Prueba")

        crear_label_seccion(inner, "No. de Control").pack(anchor="w", pady=(8, 2))
        self.entry_no_control = crear_entry_corporativo(inner, "Ej. INOQ-2024-001")
        self.entry_no_control.pack(anchor="w")

        crear_label_seccion(inner, "Fecha de Evaluación").pack(anchor="w", pady=(10, 2))
        self.entry_fecha = crear_entry_corporativo(inner, "YYYY-MM-DD")
        self.entry_fecha.pack(anchor="w")
        self.entry_fecha.insert(0, datetime.now().strftime("%Y-%m-%d"))

        crear_label_seccion(inner, "Realizada por").pack(anchor="w", pady=(10, 2))
        self.entry_realizada_por = crear_entry_corporativo(inner, "Nombre del responsable")
        self.entry_realizada_por.pack(anchor="w")

        _divisor(inner)
        _seccion(inner, "Resultado y Dictamen")

        crear_label_seccion(inner, "Resultado de la prueba").pack(anchor="w", pady=(8, 2))
        self.entry_resultado = crear_entry_corporativo(inner, "Ej. Negativo a contaminantes")
        self.entry_resultado.pack(anchor="w")

        crear_label_seccion(inner, "Medida preventiva").pack(anchor="w", pady=(10, 2))
        self.entry_medida = crear_entry_corporativo(inner, "Ej. Ayuno 48 hrs antes de cosecha")
        self.entry_medida.pack(anchor="w")

        crear_label_seccion(inner, "Dictamen").pack(anchor="w", pady=(10, 2))

        # Botones radio de dictamen con color
        self.dictamen_var = ctk.StringVar(value=self.DICTAMENES[0])
        for d in self.DICTAMENES:
            color = self.DICTAMEN_COLORES.get(d, COLOR_NAVY_MEDIO)
            ctk.CTkRadioButton(
                inner, text=d,
                variable=self.dictamen_var, value=d,
                font=cargar_fuente("Montserrat", 11),
                text_color=COLOR_TEXTO_PRIMARIO,
                fg_color=color,
                hover_color=color,
            ).pack(anchor="w", pady=3)

        # Botones acción
        _divisor(inner)
        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack(fill="x", pady=(0, 16))
        crear_boton_secundario(btns, "Cancelar", self.destroy, width=120).pack(side="right", padx=(8, 0))
        crear_boton_primario(btns, "Guardar Prueba", self._guardar, width=170).pack(side="right")

    def _guardar(self):
        errores = []
        if not self.entry_fecha.get().strip():
            errores.append("Debe ingresar la fecha de evaluación")
        if not self.entry_no_control.get().strip():
            errores.append("Debe ingresar el número de control")
        if errores:
            messagebox.showwarning("Campos incompletos",
                "\n".join(f"• {e}" for e in errores))
            return
        ok = registrar_prueba_inocuidad_db(
            id_lote=self.id_lote,
            no_control=self.entry_no_control.get().strip(),
            fecha_evaluacion=self.entry_fecha.get().strip(),
            medida_preventiva=self.entry_medida.get().strip() or None,
            resultado=self.entry_resultado.get().strip() or None,
            realizada_por=self.entry_realizada_por.get().strip() or None,
            dictamen=self.dictamen_var.get(),
        )
        if ok:
            dictamen = self.dictamen_var.get()
            color_msg = {
                "Apto para consumo": "✅",
                "No apto para consumo": "❌",
                "En proceso / Pendiente resultado": "⏳",
                "Condicional (requiere tratamiento)": "⚠️",
            }.get(dictamen, "📋")
            messagebox.showinfo("Prueba Registrada",
                f"{color_msg} Prueba de inocuidad registrada correctamente\n"
                f"Estanque: {self.nombre_tanque}\n"
                f"No. Control: {self.entry_no_control.get().strip()}\n"
                f"Dictamen: {dictamen}")
            self.exitosa = True
            self.destroy()
        else:
            messagebox.showerror("Error", "No se pudo guardar la prueba. Revisa la consola.")



# ============================================
# MODAL HISTORIAL DE INCIDENCIAS
# ============================================
class ModalHistorialIncidencias(ctk.CTkToplevel):
    TIPO_COL  = {"Enfermedad":"#B02020","Tratamiento":"#2D5AA0",
                 "Mortalidad":"#C07A00","Comportamiento":"#1A7A4A",
                 "Incidencia Técnica":"#6D3DBF","Otro":"#7A9BBF"}
    ALERTA_COL = {"Normal":"#4FC3F7","Alerta":"#C07A00","Crítico":"#B02020"}

    def __init__(self, parent, id_lote, nombre_tanque, no_lote,
                 solo_lectura=False):
        super().__init__(parent)
        self.id_lote       = id_lote
        self.nombre_tanque = nombre_tanque
        self.no_lote       = no_lote
        self.solo_lectura  = solo_lectura
        self.title(f"Incidencias — {nombre_tanque}")
        self.geometry("860x660")
        self.resizable(True, True)
        self.configure(fg_color="#0D1B2A")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-860)//2}+{(sh-660)//2}")
        self.transient(parent)
        self.grab_set()
        self._hubo_cambios = False
        self._construir()

    def _construir(self):
        for w in self.winfo_children(): w.destroy()
        hdr = ctk.CTkFrame(self, fg_color="#0A1628", height=60, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        left = ctk.CTkFrame(hdr, fg_color="transparent")
        left.pack(side="left", padx=24, fill="y")
        ctk.CTkLabel(left, text="HISTORIAL DE INCIDENCIAS",
                     font=cargar_fuente("Montserrat",9,"bold"),
                     text_color=COLOR_ACENTO_DORADO).pack(anchor="w", pady=(14,0))
        ctk.CTkLabel(left, text=self.nombre_tanque,
                     font=cargar_fuente("Montserrat",15,"bold"),
                     text_color="white").pack(anchor="w")
        right = ctk.CTkFrame(hdr, fg_color="transparent")
        right.pack(side="right", padx=24, fill="y")
        if not self.solo_lectura:
            ctk.CTkButton(right, text="+ Nueva incidencia",
                          command=self._nueva,
                          height=36, width=170,
                          font=cargar_fuente("Montserrat",11,"bold"),
                          fg_color=COLOR_MANTENIMIENTO, hover_color="#8B1010",
                          text_color="white", corner_radius=6).pack(side="left", pady=12, padx=(0,8))
        ctk.CTkButton(right, text="✕  Cerrar", command=self.destroy,
                      height=36, width=110,
                      fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
                      text_color="white", font=cargar_fuente("Montserrat",11,"bold"),
                      corner_radius=6).pack(side="left", pady=12)
        ctk.CTkFrame(self, fg_color=COLOR_ACENTO_DORADO, height=2, corner_radius=0).pack(fill="x")

        scroll = ctk.CTkScrollableFrame(self, fg_color="#0D1B2A",
            scrollbar_button_color="#1B3A6B", scrollbar_button_hover_color="#2D5AA0")
        scroll.pack(fill="both", expand=True)
        inner = ctk.CTkFrame(scroll, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=16)

        incs = obtener_incidencias_lote(self.id_lote)
        if not incs:
            ctk.CTkLabel(inner, text="Sin incidencias registradas para este estanque.",
                         font=cargar_fuente("Montserrat",12),
                         text_color="#5A7A9A").pack(pady=40)
            return

        # KPIs
        total_bajas = sum(i["bajas"] for i in incs)
        kpi = ctk.CTkFrame(inner, fg_color="#0A1628", corner_radius=8,
                           border_width=1, border_color="#1E3A5F")
        kpi.pack(fill="x", pady=(0,16))
        ki = ctk.CTkFrame(kpi, fg_color="transparent")
        ki.pack(fill="x", padx=16, pady=12)
        for lbl, val, col in [
            ("TOTAL",      str(len(incs)),   "#4FC3F7"),
            ("BAJAS",      str(total_bajas), COLOR_OCUPADO),
            ("ABIERTAS",   str(sum(1 for i in incs if i["status"]=="Abierto")), COLOR_MANTENIMIENTO),
            ("RESUELTAS",  str(sum(1 for i in incs if i["status"]=="Resuelta")), COLOR_DISPONIBLE),
        ]:
            b = ctk.CTkFrame(ki, fg_color="transparent")
            b.pack(side="left", padx=20)
            ctk.CTkLabel(b, text=val, font=cargar_fuente("Montserrat",20,"bold"),
                         text_color=col).pack()
            ctk.CTkLabel(b, text=lbl, font=cargar_fuente("Montserrat",8),
                         text_color="#5A7A9A").pack()

        # Cards de incidencias
        for i, inc in enumerate(incs):
            ct  = self.TIPO_COL.get(inc["tipo"], "#7A9BBF")
            ca  = self.ALERTA_COL.get(inc["nivel"], "#4FC3F7")
            card = ctk.CTkFrame(inner, fg_color="#132338", corner_radius=10,
                                border_width=1, border_color="#1E3A5F")
            card.pack(fill="x", pady=(0,8))

            lado = ctk.CTkFrame(card, fg_color=ct, width=5, corner_radius=0)
            lado.pack(side="left", fill="y")

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(side="left", fill="both", expand=True, padx=14, pady=10)

            top = ctk.CTkFrame(body, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(top, text=f"#{i+1}  {inc['tipo']}",
                         font=cargar_fuente("Montserrat",12,"bold"),
                         text_color=ct).pack(side="left")
            if inc["nivel"] != "Normal":
                ctk.CTkLabel(top, text=f"  ● {inc['nivel']}",
                             font=cargar_fuente("Montserrat",10,"bold"),
                             text_color=ca).pack(side="left")
            ctk.CTkLabel(top, text=inc["fecha"],
                         font=cargar_fuente("Montserrat",10),
                         text_color="#7A9BBF").pack(side="right")

            # Status pill
            s_col = COLOR_DISPONIBLE if inc["status"]=="Resuelta" else COLOR_MANTENIMIENTO
            s_pill = ctk.CTkFrame(top, fg_color="#1A2E45", corner_radius=8)
            s_pill.pack(side="right", padx=(0,8))
            ctk.CTkLabel(s_pill, text=f"  {inc['status']}  ",
                         font=cargar_fuente("Montserrat",9,"bold"),
                         text_color=s_col).pack(padx=2, pady=2)

            ctk.CTkFrame(body, fg_color="#1E3A5F", height=1).pack(fill="x", pady=(6,8))

            grid = ctk.CTkFrame(body, fg_color="transparent")
            grid.pack(fill="x")
            col_izq = ctk.CTkFrame(grid, fg_color="transparent")
            col_izq.pack(side="left", fill="both", expand=True)
            col_der = ctk.CTkFrame(grid, fg_color="transparent")
            col_der.pack(side="left", fill="both", expand=True)

            izq = [("Descripción", inc["descripcion"]),
                   ("Acción", inc["accion"])]
            der = [("Responsable", inc["responsable"]),
                   ("Bajas", str(inc["bajas"]) if inc["bajas"] else "0")]
            if inc["medicamento"] != "—":
                izq.append(("Medicamento", inc["medicamento"]))
                der.append(("Dosis / Duración", f"{inc['dosis']} / {inc['duracion']}"))

            for col_frame, pares in [(col_izq, izq), (col_der, der)]:
                for lbl, val in pares:
                    ctk.CTkLabel(col_frame, text=lbl,
                                 font=cargar_fuente("Montserrat",9),
                                 text_color="#5A7A9A", anchor="w").pack(anchor="w")
                    ctk.CTkLabel(col_frame, text=val,
                                 font=cargar_fuente("Montserrat",10,"bold"),
                                 text_color="white", anchor="w",
                                 wraplength=350).pack(anchor="w", pady=(0,6))

    def _nueva(self):
        modal = ModalIncidencia(self, id_lote=self.id_lote,
                                nombre_tanque=self.nombre_tanque,
                                no_lote=self.no_lote)
        self.wait_window(modal)
        if getattr(modal, "exitosa", False):
            self._hubo_cambios = True
            self._construir()

# ============================================
# FORMULARIO AGREGAR ESTANQUE
# ============================================
class FormularioAgregarEstanque(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Nuevo Estanque")
        self.geometry("560x680")
        self.minsize(520, 640)
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{(sw-560)//2}+{(sh-680)//2}")
        self.transient(parent)
        self.grab_set()
        self.crear_interfaz()

    def crear_interfaz(self):
        _construir_header_modal(self, "Registrar Nuevo Estanque")

        scroll = ctk.CTkScrollableFrame(self, fg_color=COLOR_BG_PRINCIPAL,
            scrollbar_button_color=COLOR_BORDE,
            scrollbar_button_hover_color=COLOR_NAVY_MEDIO)
        scroll.pack(fill="both", expand=True)

        card = ctk.CTkFrame(scroll, fg_color=COLOR_BG_TARJETA, corner_radius=10,
                            border_width=1, border_color=COLOR_BORDE)
        card.pack(fill="x", padx=28, pady=24)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        crear_label_seccion(inner, "Nombre del estanque").pack(anchor="w", pady=(0, 2))
        self.entry_nombre = crear_entry_corporativo(inner, "Ej. Estanque A-01", width=460)
        self.entry_nombre.pack(anchor="w")

        crear_label_seccion(inner, "Capacidad (m³)").pack(anchor="w", pady=(14, 2))
        self.entry_capacidad = crear_entry_corporativo(inner, "Ej. 20.00", width=460)
        self.entry_capacidad.pack(anchor="w")

        crear_label_seccion(inner, "Ubicación").pack(anchor="w", pady=(14, 2))
        self.entry_ubicacion = crear_entry_corporativo(inner, "Ej. Módulo B, Nave 3", width=460)
        self.entry_ubicacion.pack(anchor="w")

        # ── Tipo de estanque ────────────────────────────────────────────
        crear_label_seccion(inner, "Tipo de estanque").pack(anchor="w", pady=(18, 6))
        TIPOS_INFO = [
            ("Normal",        "Estanque de producción general (color según cosecha activa)", COLOR_NAVY_MEDIO),
            ("Cosecha",       "Estanque de cosecha — color verde fijo",                      COLOR_TIPO_COSECHA),
            ("CosechaMaxima", "Estanque de cosecha máxima — color azul petróleo fijo",       COLOR_TIPO_COSECHA_MAX),
        ]
        self.tipo_var = ctk.StringVar(value="Normal")
        for val, desc, col in TIPOS_INFO:
            fila = ctk.CTkFrame(inner, fg_color="transparent")
            fila.pack(fill="x", pady=2)
            ctk.CTkRadioButton(fila, text="", variable=self.tipo_var, value=val,
                               fg_color=col, hover_color=col,
                               width=20).pack(side="left")
            ctk.CTkFrame(fila, fg_color=col, width=12, height=12,
                         corner_radius=6).pack(side="left", padx=(4,8))
            ctk.CTkLabel(fila, text=desc,
                         font=cargar_fuente("Montserrat", 10),
                         text_color=COLOR_TEXTO_PRIMARIO).pack(side="left")

        self.checkbox_estado = ctk.CTkCheckBox(
            inner, text="Marcar como Disponible al crear",
            font=cargar_fuente("Montserrat", 11),
            text_color=COLOR_TEXTO_PRIMARIO,
            fg_color=COLOR_NAVY_MEDIO, hover_color=COLOR_NAVY_CLARO,
            checkmark_color="white",
        )
        self.checkbox_estado.select()
        self.checkbox_estado.pack(anchor="w", pady=(18, 0))

        ctk.CTkFrame(inner, fg_color=COLOR_BORDE, height=1).pack(fill="x", pady=20)

        frame_botones = ctk.CTkFrame(inner, fg_color="transparent")
        frame_botones.pack(fill="x")
        crear_boton_secundario(frame_botones, "Cancelar", self.destroy, width=120).pack(side="right", padx=(8, 0))
        crear_boton_primario(frame_botones, "Guardar Estanque", self.agregar_estanque, width=170).pack(side="right")

    def agregar_estanque(self):
        nombre    = self.entry_nombre.get().strip()
        capacidad = self.entry_capacidad.get().strip()
        ubicacion = self.entry_ubicacion.get().strip()
        estado    = "Disponible" if self.checkbox_estado.get() else "Ocupado"
        if not nombre:
            messagebox.showwarning("Campo requerido", "El nombre del estanque es obligatorio")
            return
        if not capacidad:
            messagebox.showwarning("Campo requerido", "La capacidad es obligatoria")
            return
        try:
            capacidad_float = float(capacidad)
            if capacidad_float <= 0:
                messagebox.showwarning("Valor inválido", "La capacidad debe ser mayor a 0")
                return
        except ValueError:
            messagebox.showwarning("Valor inválido", "La capacidad debe ser un número")
            return
        tipo_est = getattr(self, "tipo_var", None)
        tipo_est = tipo_est.get() if tipo_est else "Normal"
        if agregar_estanque_db(nombre, capacidad_float, estado, ubicacion, tipo_est):
            self.mostrar_confirmacion()

    def mostrar_confirmacion(self):
        self.confirmacion = VentanaConfirmacion(self)
        self.wait_window(self.confirmacion)
        if self.confirmacion.aceptado:
            self.destroy()


# ============================================
# VENTANA CONFIRMACIÓN
# ============================================
class VentanaConfirmacion(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Confirmación")
        self.geometry("460x280")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG_PRINCIPAL)
        self.aceptado = False
        self.transient(parent)
        self.grab_set()
        self.crear_interfaz()

    def crear_interfaz(self):
        card = ctk.CTkFrame(self, fg_color=COLOR_BG_TARJETA, corner_radius=10,
                            border_width=1, border_color=COLOR_BORDE)
        card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.88)

        ctk.CTkLabel(card, text="✓", font=cargar_fuente("Montserrat", 32, "bold"),
                     text_color=COLOR_DISPONIBLE).pack(pady=(22, 0))
        ctk.CTkLabel(card, text="Estanque registrado correctamente",
                     font=cargar_fuente("Montserrat", 14, "bold"),
                     text_color=COLOR_TEXTO_PRIMARIO).pack(pady=(6, 2))
        ctk.CTkLabel(card, text="El nuevo estanque ya está disponible en el sistema.",
                     font=cargar_fuente("Montserrat", 10),
                     text_color=COLOR_TEXTO_SECUNDARIO).pack()
        crear_boton_primario(card, "Aceptar", self.aceptar, width=140, height=36).pack(pady=20)

    def aceptar(self):
        self.aceptado = True
        self.destroy()


# ============================================
# EJECUTAR
# ============================================
if __name__ == "__main__":
    app = VentanaPrincipal()
    app.mainloop()