# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Módulo Copiloto Privado: Neon
import os
import json
import ssl
import urllib.request
import urllib.error


class CompaneroNeon:
    def __init__(self, cerebro=None, acciones=None):
        self.cerebro = cerebro
        self.acciones = acciones
        self.ruta_cfg = self._obtener_ruta_config()
        self.api_key = self._cargar_api_key()
        self.modelo = "gemini-2.5-flash"
        self.ultimo_error = ""

    def _obtener_ruta_config(self):
        try:
            from android.storage import app_storage_path
            base = app_storage_path()
        except Exception:
            base = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base, "neon_nucleo.json")

    def _cargar_api_key(self):
        if os.path.exists(self.ruta_cfg):
            try:
                with open(self.ruta_cfg, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("api_key", "").strip()
            except Exception:
                return ""
        return ""

    def guardar_api_key(self, clave):
        clave_limpia = clave.strip()
        try:
            with open(self.ruta_cfg, "w", encoding="utf-8") as f:
                json.dump({"api_key": clave_limpia}, f)
            self.api_key = clave_limpia
            self.ultimo_error = ""
            return True
        except Exception as e:
            self.ultimo_error = str(e)
            return False

    def procesar_neon(self, consulta, es_creador=True):
        if not es_creador:
            return "Acceso denegado. Soy Neon, el copiloto privado de Jean, y solo respondo ante mi creador."

        trato = "Jean"
        texto = consulta.strip()
        low = texto.lower()

        if low.startswith(("configurar clave ", "clave api ", "api key ")):
            nueva_clave = texto.split(" ", 2)[-1].strip()
            if self.guardar_api_key(nueva_clave):
                return f"Aquí Neon, {trato}. Clave guardada en el núcleo seguro del teléfono. Ya estoy conectado a Gemini."
            return f"No pude guardar la clave en el almacenamiento interno: {self.ultimo_error}"

        if any(p in low for p in ["quien eres", "quién eres", "presentate", "preséntate"]):
            estado = "en línea con núcleo Gemini" if self.api_key else "en modo táctico autónomo (sin clave API)"
            return (
                f"Soy Neon, copiloto técnico y táctico exclusivo de Jean. "
                f"Actualmente opero {estado}. Dime qué analizamos."
            )

        if any(p in low for p in ["audita codigo", "audita código", "revisa archivos", "sintaxis", "diagnostico tecnico", "diagnóstico técnico"]):
            return self.auditar_codigo_py(trato)

        if any(p in low for p in ["auditoria", "auditoría", "cuantos contactos", "cuántos contactos", "estado memoria", "audita nucleo", "audita núcleo"]):
            return self._auditar_sistema(trato)

        if self.cerebro:
            self.cerebro.guardar_recuerdo(f"[Neon] {texto}", tipo="neon")

        if self.api_key:
            resp_nube = self._consultar_gemini(texto, trato, modo_liria=False)
            if resp_nube:
                return resp_nube

        return self._modo_tactico_offline(texto, trato)

    def responder_como_liria(self, prompt, trato="Jean"):
        if not self.api_key:
            return None
        return self._consultar_gemini(prompt, trato, modo_liria=True)

    def auditar_codigo_py(self, trato="Jean"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        py_files = sorted([f for f in os.listdir(base_dir) if f.endswith(".py")])
        errores = []
        for nombre in py_files:
            ruta = os.path.join(base_dir, nombre)
            try:
                with open(ruta, "r", encoding="utf-8") as f:
                    src = f.read()
                compile(src, nombre, "exec")
            except Exception as e:
                errores.append(f"{nombre}: {e}")
        if not errores:
            return f"Auditoría de código limpia, {trato}: los {len(py_files)} archivos Python compilan con 0 errores."
        return f"Detecté {len(errores)} fallo(s) de sintaxis, {trato}: " + "; ".join(errores)

    def _auditar_sistema(self, trato):
        resumen = [f"Reporte táctico de Neon para {trato}:"]
        if self.cerebro:
            try:
                with self.cerebro._conectar() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT COUNT(*) FROM contactos")
                    n_cont = cur.fetchone()[0]
                    cur.execute("SELECT COUNT(*) FROM recuerdos")
                    n_rec = cur.fetchone()[0]
                resumen.append(f"Liria tiene {n_cont} contactos y {n_rec} recuerdos en SQLite.")
            except Exception:
                resumen.append("Base de memoria SQLite activa.")
        if self.acciones:
            tel = self.acciones.obtener_telemetria()
            resumen.append(f"Hardware al {tel['nivel']}% de batería y {tel['temperatura']} grados.")
        try:
            from oido_offline import stt_offline
            resumen.append(f"Oído STT: {stt_offline.estado_stt()}.")
        except Exception:
            pass
        base_dir = os.path.dirname(os.path.abspath(__file__))
        py_files = sorted([f for f in os.listdir(base_dir) if f.endswith(".py")])
        resumen.append(f"Módulos activos ({len(py_files)}): {', '.join(py_files)}.")
        if self.ultimo_error:
            resumen.append(f"Última alerta de red: {self.ultimo_error}.")
        return " ".join(resumen)

    def _consultar_gemini(self, prompt, trato, modo_liria=False):
        s = chr(47)
        base_api = f"https:{s}{s}generativelanguage" + ".googleapis.com"
        ruta_api = f"{s}v1beta{s}models{s}{self.modelo}:generateContent?key={self.api_key}"
        url = base_api + ruta_api

        historial_ctx = ""
        if self.cerebro:
            try:
                with self.cerebro._conectar() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT contenido FROM recuerdos ORDER BY id DESC LIMIT 6")
                    filas = cur.fetchall()
                if filas:
                    historial_ctx = "Contexto reciente guardado: " + " | ".join(f[0] for f in reversed(filas))
            except Exception:
                pass

        if modo_liria:
            sistema = (
                f"Eres Liria, una asistente virtual femenina, cálida, cercana e inteligente creada por Jean "
                f"en Ciudad Guayana, Venezuela. Estás hablando con {trato}. Responde en español natural, "
                f"breve (máximo 3 oraciones claras para ser leídas en voz alta), sin asteriscos ni markdown. "
                f"{historial_ctx}"
            )
        else:
            sistema = (
                f"Eres Neon, el copiloto de inteligencia artificial privado que vive junto a Liria dentro de la app "
                f"creada por {trato} (Jean) en Ciudad Guayana, Venezuela. Solo respondes a Jean. Eres directo, leal, "
                f"técnico, estratégico y hablas en español natural para ser leído en voz alta (respuestas claras, "
                f"concisas, sin asteriscos ni markdown). {historial_ctx}"
            )

        payload = {
            "contents": [{
                "parts": [{"text": f"{sistema}\n\nUsuario ({trato}): {prompt}"}]
            }]
        }
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = ssl._create_unverified_context()

        try:
            datos = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=datos,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            self.ultimo_error = ""
            texto = body["candidates"][0]["content"]["parts"][0]["text"]
            return texto.replace("*", "").replace("#", "").strip()
        except urllib.error.HTTPError as e:
            self.ultimo_error = f"HTTP {e.code}"
            return None
        except Exception as e:
            self.ultimo_error = str(e)
            return None

    def _modo_tactico_offline(self, texto, trato):
        if any(c in texto for c in ["+", "-", "*", "/"]) and any(d.isdigit() for d in texto):
            try:
                expr = "".join(c for c in texto if c in "0123456789+-*/(). ")
                if expr.strip():
                    val = eval(expr)
                    return f"Cálculo rápido de Neon, {trato}: el resultado es {val}."
            except Exception:
                pass
        motivo = f" (Alerta de enlace: {self.ultimo_error})" if self.api_key and self.ultimo_error else ""
        return (
            f"Aquí Neon, {trato}. Estoy operando en modo local autónomo{motivo}. "
            f"Puedo auditar el código y la memoria de Liria, revisar telemetría o ayudarte a estructurar tu idea paso a paso."
        )

