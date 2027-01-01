# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import sqlite3
from datetime import datetime

FRASES_CONTAMINADAS = (
    "memoria activa",
    "me comentaste sobre",
    "recibido, jean",
    "siguiente paso quieres",
    "seguimos trabajando sobre eso",
    "anime",
)

class CerebroHumano:
    def __init__(self, ruta_db=None):
        if ruta_db is None:
            try:
                from android.storage import app_storage_path
                base = app_storage_path()
            except Exception:
                base = os.path.dirname(os.path.abspath(__file__))
            ruta_db = os.path.join(base, "liria_memoria_viva.db")

        self.ruta_db = ruta_db
        self.estado_pendiente = None
        self.datos_pendientes = {}
        self._inicializar_db()
        self.purgar_recuerdos_falsos()

    def _conectar(self):
        return sqlite3.connect(self.ruta_db, check_same_thread=False)

    def _inicializar_db(self):
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS recuerdos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tipo TEXT,
                    contenido TEXT,
                    fecha TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS contactos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT UNIQUE,
                    telefono TEXT,
                    etiqueta TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS perfil_usuario (
                    clave TEXT PRIMARY KEY,
                    valor TEXT
                )
            """)
            conn.commit()

    def purgar_recuerdos_falsos(self):
        with self._conectar() as conn:
            cur = conn.cursor()
            for pat in FRASES_CONTAMINADAS:
                cur.execute("DELETE FROM recuerdos WHERE LOWER(contenido) LIKE ?", (f"%{pat}%",))
            conn.commit()

    def limpiar_memoria_charla(self):
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM recuerdos WHERE tipo = 'charla'")
            conn.commit()

    def fijar_estado(self, estado, datos=None):
        self.estado_pendiente = estado
        self.datos_pendientes = datos or {}

    def limpiar_estado(self):
        self.estado_pendiente = None
        self.datos_pendientes = {}

    def guardar_contacto(self, nombre, telefono, etiqueta="general"):
        nombre_limpio = nombre.strip().title()
        tel_limpio = "".join(c for c in telefono if c.isdigit() or c == "+")
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO contactos (nombre, telefono, etiqueta)
                VALUES (?, ?, ?)
                ON CONFLICT(nombre) DO UPDATE SET
                    telefono = excluded.telefono,
                    etiqueta = excluded.etiqueta
            """, (nombre_limpio, tel_limpio, etiqueta))
            conn.commit()
        return nombre_limpio, tel_limpio

    def buscar_contacto(self, consulta):
        q = f"%{consulta.strip().lower()}%"
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT nombre, telefono, etiqueta FROM contactos
                WHERE LOWER(nombre) LIKE ? OR telefono LIKE ?
                LIMIT 1
            """, (q, q))
            fila = cur.fetchone()
        if fila:
            return {"nombre": fila[0], "telefono": fila[1], "etiqueta": fila[2]}
        return None

    def guardar_recuerdo(self, texto, tipo="charla"):
        limpio = texto.strip()
        low = limpio.lower()
        if len(limpio.split()) < 3:
            return
        if any(pat in low for pat in FRASES_CONTAMINADAS):
            return
        ahora = datetime.now().isoformat()
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO recuerdos (tipo, contenido, fecha) VALUES (?, ?, ?)",
                (tipo, limpio, ahora)
            )
            conn.commit()

    def _tiempo_humano(self, fecha_iso):
        try:
            dt = datetime.fromisoformat(fecha_iso)
            diff = datetime.now() - dt
            mins = int(diff.total_seconds() // 60)
            if mins < 2:
                return "hace un instante"
            if mins < 60:
                return f"hace {mins} minutos"
            horas = mins // 60
            if horas < 24:
                return f"hace {horas} horas"
            dias = horas // 24
            if dias == 1:
                return "ayer"
            return f"hace {dias} días"
        except Exception:
            return "hace un tiempo"

    def recordar_relevante(self, texto_actual):
        palabras = [p.lower() for p in texto_actual.split() if len(p) > 4]
        if not palabras:
            return None
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("SELECT contenido, fecha FROM recuerdos ORDER BY id DESC LIMIT 25")
            filas = cur.fetchall()
        for contenido, fecha in filas:
            low_c = contenido.lower()
            if low_c == texto_actual.lower():
                continue
            if any(pat in low_c for pat in FRASES_CONTAMINADAS):
                continue
            if any(p in low_c for p in palabras):
                cuando = self._tiempo_humano(fecha)
                return f"{cuando} me comentaste sobre '{contenido}'"
        return None
