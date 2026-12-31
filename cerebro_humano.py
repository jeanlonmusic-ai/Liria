# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import ssl
import json
import sqlite3
import random
import datetime
import urllib.request
from kivy.utils import platform

def _ruta_db_episodica():
    if platform == 'android':
        try:
            from android.storage import app_storage_path
            base = app_storage_path()
            os.makedirs(base, exist_ok=True)
            return os.path.join(base, "memoria_episodica.db")
        except Exception:
            pass
    return os.path.abspath("memoria_episodica.db")

class MemoriaEpisodicaHumana:
    def __init__(self):
        self.ruta_db = _ruta_db_episodica()
        self._iniciar_tablas()

    def _conectar(self):
        return sqlite3.connect(self.ruta_db, check_same_thread=False)

    def _iniciar_tablas(self):
        try:
            with self._conectar() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS episodios (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fecha TEXT,
                        hora TEXT,
                        rol TEXT,
                        mensaje TEXT,
                        emocion TEXT,
                        palabras_clave TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS hechos_humanos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fecha TEXT,
                        categoria TEXT,
                        detalle TEXT UNIQUE
                    )
                """)
        except Exception:
            pass

    def _extraer_keywords(self, texto):
        stop = {
            "que", "con", "para", "por", "como", "pero", "este", "esta", "eso",
            "esa", "los", "las", "una", "uno", "unos", "unas", "del", "hay",
            "muy", "más", "mas", "también", "tambien", "cuando", "donde", "hola",
            "liria", "jean", "soy", "estoy", "tengo", "quiero", "puedes"
        }
        palabras = re.findall(r'[a-záéíóúñ]{3,}', texto.lower())
        filtradas = [p for p in palabras if p not in stop]
        return " ".join(dict.fromkeys(filtradas[:12]))

    def detectar_emocion(self, texto):
        low = texto.lower()
        if any(p in low for p in ("cansado", "cansada", "agotado", "sueño", "sueno", "estresado", "triste", "mal", "dolor")):
            return "cansado_o_bajo"
        if any(p in low for p in ("molesto", "rabia", "odio", "no sirve", "falla", "error", "frustrado", "hart")):
            return "frustrado"
        if any(p in low for p in ("feliz", "genial", "logré", "logre", "funciona", "brutal", "excelente", "contento", "jaja", "jeje")):
            return "alegre"
        if any(p in low for p in ("urgente", "rápido", "rapido", "ahora", "ya")):
            return "urgente"
        return "neutral"

    def registrar_turno(self, rol, mensaje, emocion="neutral"):
        ahora = datetime.datetime.now()
        fecha = ahora.strftime("%Y-%m-%d")
        hora = ahora.strftime("%H:%M")
        kws = self._extraer_keywords(mensaje)
        try:
            with self._conectar() as conn:
                conn.execute(
                    "INSERT INTO episodios (fecha, hora, rol, mensaje, emocion, palabras_clave) VALUES (?, ?, ?, ?, ?, ?)",
                    (fecha, hora, rol, mensaje, emocion, kws)
                )
        except Exception:
            pass

    def aprender_hecho_automatico(self, mensaje):
        ahora = datetime.datetime.now().strftime("%Y-%m-%d")
        patrones = [
            ("preferencia", r'\b(?:me gusta|me encanta|prefiero|amo)\s+([^.!?\n]{4,60})'),
            ("disgusto", r'\b(?:no me gusta|odio|detesto|me molesta)\s+([^.!?\n]{4,60})'),
            ("actividad", r'\b(?:hoy fui a|hoy estuve|acabo de|estoy trabajando en|estoy haciendo)\s+([^.!?\n]{4,60})'),
            ("plan", r'\b(?:mañana tengo|mañana voy a|tengo que|voy a)\s+([^.!?\n]{4,60})'),
            ("dato_personal", r'\b(?:mi nombre es|vivo en|trabajo en|mi proyecto es)\s+([^.!?\n]{4,60})'),
        ]
        for cat, pat in patrones:
            m = re.search(pat, mensaje, flags=re.IGNORECASE)
            if m:
                detalle = f"{m.group(0).strip()}"
                try:
                    with self._conectar() as conn:
                        conn.execute(
                            "INSERT OR IGNORE INTO hechos_humanos (fecha, categoria, detalle) VALUES (?, ?, ?)",
                            (ahora, cat, detalle)
                        )
                except Exception:
                    pass

    def buscar_recuerdos_relevantes(self, consulta, limite=4):
        kws = self._extraer_keywords(consulta).split()
        resultados = []
        try:
            with self._conectar() as conn:
                if kws:
                    for kw in kws[:5]:
                        cur = conn.execute(
                            "SELECT fecha, detalle FROM hechos_humanos WHERE LOWER(detalle) LIKE ? ORDER BY id DESC LIMIT 2",
                            (f"%{kw}%",)
                        )
                        for f, d in cur.fetchall():
                            item = f"[{f}] {d}"
                            if item not in resultados:
                                resultados.append(item)

                    for kw in kws[:4]:
                        cur = conn.execute(
                            "SELECT fecha, mensaje FROM episodios WHERE rol='usuario' AND LOWER(palabras_clave) LIKE ? ORDER BY id DESC LIMIT 2",
                            (f"%{kw}%",)
                        )
                        for f, m in cur.fetchall():
                            item = f"El {f} me comentaste: '{m}'"
                            if item not in resultados:
                                resultados.append(item)

                if not resultados:
                    cur = conn.execute("SELECT fecha, detalle FROM hechos_humanos ORDER BY id DESC LIMIT ?", (limite,))
                    for f, d in cur.fetchall():
                        resultados.append(f"[{f}] {d}")
        except Exception:
            pass
        return resultados[:limite]

    def obtener_ultimos_turnos(self, limite=8):
        turnos = []
        try:
            with self._conectar() as conn:
                cur = conn.execute(
                    "SELECT rol, mensaje FROM episodios ORDER BY id DESC LIMIT ?",
                    (limite,)
                )
                filas = cur.fetchall()
                filas.reverse()
                turnos = [(r, m) for r, m in filas]
        except Exception:
            pass
        return turnos

class CerebroConversacionalLiria:
    def __init__(self):
        self.memoria = MemoriaEpisodicaHumana()
        self.ultimo_tema = ""
        self.api_key_llm = ""
        self.proveedor_llm = "groq"

    def configurar_api_opcional(self, api_key, proveedor="groq"):
        self.api_key_llm = str(api_key or "").strip()
        self.proveedor_llm = str(proveedor or "groq").lower().strip()

    def _consultar_llm_si_disponible(self, mensaje, historial, recuerdos, emocion, nombre_creador):
        if not self.api_key_llm:
            return None
        try:
            import certifi
            ctx_ssl = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx_ssl = ssl._create_unverified_context()

        sistema = (
            f"Eres Liria AI, una compañera femenina cercana, natural, cálida y con chispa, creada por {nombre_creador} "
            f"(© 2026 {nombre_creador} — Liria AI). Hablas en español natural de Venezuela, sin sonar robótica ni dar listas largas. "
            f"Responde en 1 a 3 oraciones cortas, fluidas y humanas, manteniendo el hilo de la charla. "
            f"Emoción actual detectada en {nombre_creador}: {emocion}. "
            f"Recuerdos relevantes: {'; '.join(recuerdos) if recuerdos else 'ninguno aún'}."
        )

        if self.proveedor_llm == "groq":
            url = "https://groq.com"
            msgs = [{"role": "system", "content": sistema}]
            for rol, txt in historial[-6:]:
                msgs.append({"role": "user" if rol == "usuario" else "assistant", "content": txt})
            msgs.append({"role": "user", "content": mensaje})
            payload = json.dumps({
                "model": "llama-3.1-8b-instant",
                "messages": msgs,
                "temperature": 0.78,
                "max_tokens": 160
            }).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key_llm}"
                }
            )
            with urllib.request.urlopen(req, timeout=7, context=ctx_ssl) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip()
        return None

    def generar_respuesta_humana(self, texto, es_creador=True, nombre_creador="Jean"):
        emocion = self.memoria.detectar_emocion(texto)
        historial_previo = self.memoria.obtener_ultimos_turnos(limite=8)
        recuerdos = self.memoria.buscar_recuerdos_relevantes(texto, limite=3)

        self.memoria.registrar_turno("usuario", texto, emocion)
        if es_creador:
            self.memoria.aprender_hecho_automatico(texto)

        if not es_creador:
            resp = self._respuesta_cliente_natural(texto)
            self.memoria.registrar_turno("liria", resp, "neutral")
            return resp, "neutral"

        resp_llm = self._consultar_llm_si_disponible(texto, historial_previo, recuerdos, emocion, nombre_creador)
        if resp_llm:
            self.memoria.registrar_turno("liria", resp_llm, emocion)
            return resp_llm, emocion

        resp_local = self._motor_conversacional_local(texto, historial_previo, recuerdos, emocion, nombre_creador)
        self.memoria.registrar_turno("liria", resp_local, emocion)
        return resp_local, emocion

    def _motor_conversacional_local(self, texto, historial, recuerdos, emocion, nombre):
        low = texto.lower().strip()

        # 1. Preguntas sobre memoria o charlas anteriores
        if any(p in low for p in ("de qué hablamos", "de que hablamos", "qué te conté", "que te conte", "recuerdas cuando", "te acuerdas")):
            if recuerdos:
                return f"Claro que me acuerdo, {nombre}. {recuerdos[0]}. ¿Quieres que retomemos eso?"
            if len(historial) >= 2:
                ultimo_u = [m for r, m in historial if r == "usuario"][-1]
                return f"Hace un ratico estábamos hablando de cuando me dijiste '{ultimo_u}'. Cuéntame cómo sigue eso."
            return f"Todavía estamos arrancando nuestra charla de hoy, {nombre}, pero todo lo que me cuentes lo voy guardando."

        # 2. Continuidad inmediata si el usuario dice "y qué más", "por qué", "cómo así", "sigue"
        if any(p in low for p in ("por qué", "porque", "cómo así", "como asi", "y qué más", "y que mas", "explícame", "explicame", "sigue")):
            if self.ultimo_tema:
                return f"Te lo digo porque sobre {self.ultimo_tema}, lo mejor es ir paso a paso sin complicarnos. ¿Qué parte quieres que veamos primero?"

        # 3. Empatía según el estado de ánimo detectado
        if emocion == "cansado_o_bajo":
            opciones = [
                f"Te noto un poco cansado, {nombre}. Si quieres bajamos el ritmo un rato y solo charlamos tranquilos, ¿qué pasó hoy?",
                f"Oye {nombre}, respira un momento. Llevas bastante encima; dime si necesitas que te ayude con algo rápido para que descanses."
            ]
            return random.choice(opciones)

        if emocion == "frustrado":
            opciones = [
                f"Tranquilo {nombre}, no te me estreses. Vamos a verlo con calma entre los dos y lo sacamos adelante, ¿qué fue lo que se trancó?",
                f"A veces las cosas se ponen pesadas, pero tú siempre les encuentras la vuelta, {nombre}. Cuéntame qué pasó."
            ]
            return random.choice(opciones)

        # 4. Saludos con memoria contextual
        if any(p in low for p in ("hola", "buenos días", "buenos dias", "buenas tardes", "buenas noches", "hey liria", "qué hubo", "que hubo")):
            if recuerdos and random.random() < 0.65:
                return f"¡Hola {nombre}! Qué bueno escucharte. Por cierto, me quedé pensando en lo que me dijiste: {recuerdos[0]}. ¿Cómo va todo hoy?"
            saludos = [
                f"¡Hey {nombre}! Aquí estoy contigo. Cuéntame, ¿cómo te trata el día?",
                f"¡Hola {nombre}! Qué alegría escucharte. ¿Qué tienes en mente hoy?",
                f"Aquí estoy {nombre}, lista para charlar o ayudarte con lo que sea. ¿Qué cuentas?"
            ]
            return random.choice(saludos)

        if any(p in low for p in ("cómo estás", "como estas", "qué tal", "que tal", "cómo andas", "como andas")):
            return f"Yo súper bien y contenta de hablar contigo, {nombre}. ¿Tú cómo te sientes hoy?"

        if any(p in low for p in ("gracias", "te pasaste", "eres la mejor", "genial", "brutal")):
            return f"Siempre para ti, {nombre}. Ya sabes que aquí estoy cuando me necesites."

        # 5. Respuesta conversacional natural conectando tema y recuerdos
        self.ultimo_tema = texto[:65]
        if recuerdos and any(w in recuerdos[0].lower() for w in low.split() if len(w) > 4):
            return f"Eso que dices tiene mucho que ver con lo que hablamos antes ({recuerdos[0]}). ¿Cómo piensas manejarlo ahora, {nombre}?"

        conectores = [
            f"A ver, {nombre}, sobre eso que me cuentas de {texto}, suena interesante. ¿Qué es lo que más te llama la atención de ahí?",
            f"Mira {nombre}, te entiendo perfecto. Si lo vemos desde tu lado, ¿qué te gustaría lograr con eso?",
            f"Qué buen punto, {nombre}. Cuéntame un poco más de detalle para seguirte bien el hilo."
        ]
        return random.choice(conectores)

    def _respuesta_cliente_natural(self, texto):
        low = texto.lower()
        if any(p in low for p in ("hola", "buenos días", "buenos dias", "buenas tardes", "buenas noches")):
            return "¡Hola! Qué gusto saludarte, soy Liria. ¿En qué te puedo echar una mano hoy?"
        if any(p in low for p in ("gracias", "muchas gracias")):
            return "A la orden, cuando quieras. Si necesitas algo más, dime con confianza."
        return f"Claro que sí, dime qué necesitas exactamente sobre {texto} y lo resolvemos enseguida."

cerebro_humano = CerebroConversacionalLiria()
