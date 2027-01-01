# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import re
import math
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
        self.ultimo_entrenamiento = 0.0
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
                    emocion TEXT DEFAULT 'neutral',
                    fecha TEXT
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS conocimiento_consolidado (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tema TEXT UNIQUE,
                    resumen TEXT,
                    relevancia INTEGER DEFAULT 1,
                    actualizado TEXT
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
            cur.execute("DELETE FROM conocimiento_consolidado")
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

    def guardar_recuerdo(self, texto, tipo="charla", emocion="neutral"):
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
                "INSERT INTO recuerdos (tipo, contenido, emocion, fecha) VALUES (?, ?, ?, ?)",
                (tipo, limpio, emocion, ahora)
            )
            conn.commit()
    def _vectorizar(self, texto):
        limpio = re.sub(r"[^a-z0-9áéíóúñ\s]", "", texto.lower())
        palabras = [p for p in limpio.split() if len(p) > 2]
        vec = {}
        for p in palabras:
            vec[p] = vec.get(p, 0.0) + 1.5
            for i in range(len(p) - 2):
                tri = p[i:i + 3]
                vec[tri] = vec.get(tri, 0.0) + 0.5
        return vec

    def _similitud_coseno(self, v1, v2):
        if not v1 or not v2:
            return 0.0
        comunes = set(v1.keys()) & set(v2.keys())
        if not comunes:
            return 0.0
        dot = sum(v1[k] * v2[k] for k in comunes)
        n1 = math.sqrt(sum(val * val for val in v1.values()))
        n2 = math.sqrt(sum(val * val for val in v2.values()))
        if n1 == 0.0 or n2 == 0.0:
            return 0.0
        return dot / (n1 * n2)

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
        v_actual = self._vectorizar(texto_actual)
        if not v_actual:
            return None
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("SELECT contenido, fecha FROM recuerdos ORDER BY id DESC LIMIT 60")
            filas = cur.fetchall()

        mejor_score = 0.0
        mejor_fila = None
        for contenido, fecha in filas:
            low_c = contenido.lower()
            if low_c == texto_actual.lower():
                continue
            if any(pat in low_c for pat in FRASES_CONTAMINADAS):
                continue
            score = self._similitud_coseno(v_actual, self._vectorizar(contenido))
            if score > mejor_score:
                mejor_score = score
                mejor_fila = (contenido, fecha)

        if mejor_fila and mejor_score >= 0.34:
            cuando = self._tiempo_humano(mejor_fila[1])
            return f"{cuando} me comentaste sobre '{mejor_fila[0]}'"
        return None

    def entrenar_nocturno(self):
        with self._conectar() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, contenido FROM recuerdos ORDER BY id DESC LIMIT 120")
            filas = cur.fetchall()
            if not filas:
                return "No hay recuerdos nuevos para consolidar esta noche."

            frecuencia = {}
            ejemplos = {}
            for _, cont in filas:
                for p in re.sub(r"[^a-z0-9áéíóúñ\s]", "", cont.lower()).split():
                    if len(p) > 4:
                        frecuencia[p] = frecuencia.get(p, 0) + 1
                        ejemplos[p] = cont

            ahora = datetime.now().isoformat()
            consolidados = 0
            for tema, count in sorted(frecuencia.items(), key=lambda x: x[1], reverse=True)[:10]:
                if count >= 2:
                    cur.execute("""
                        INSERT INTO conocimiento_consolidado (tema, resumen, relevancia, actualizado)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(tema) DO UPDATE SET
                            resumen = excluded.resumen,
                            relevancia = excluded.relevancia,
                            actualizado = excluded.actualizado
                    """, (tema, ejemplos[tema], count, ahora))
                    consolidados += 1

            cur.execute("DELETE FROM recuerdos WHERE id NOT IN (SELECT id FROM recuerdos ORDER BY id DESC LIMIT 200)")
            conn.commit()
        return f"Auto-entrenamiento completado: consolidé {consolidados} temas clave en mi memoria semántica."
