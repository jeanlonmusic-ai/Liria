# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import json
import datetime
from kivy.utils import platform

from acciones_telefono import ejecutar_accion_telefono
from cerebro_humano import cerebro_humano

def _ruta_memoria():
    if platform == 'android':
        try:
            from android.storage import app_storage_path
            base = app_storage_path()
            os.makedirs(base, exist_ok=True)
            return os.path.join(base, "memoria_liria.json")
        except Exception:
            pass
    return os.path.abspath("memoria_liria.json")

class MenteHumanaLiria:
    def __init__(self):
        self.archivo_mem = _ruta_memoria()
        self.datos = self._cargar_memoria()
        if self.datos.get("groq_api_key"):
            cerebro_humano.configurar_api_opcional(self.datos["groq_api_key"], "groq")

    def _cargar_memoria(self):
        if os.path.exists(self.archivo_mem):
            try:
                with open(self.archivo_mem, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("recuerdos", [])
                    data.setdefault("contactos", {})
                    data.setdefault("groq_api_key", "")
                    return data
            except Exception:
                pass
        return {"recuerdos": [], "contactos": {}, "groq_api_key": ""}

    def _guardar_memoria(self):
        try:
            self.datos["recuerdos"] = self.datos.get("recuerdos", [])[-50:]
            with open(self.archivo_mem, "w", encoding="utf-8") as f:
                json.dump(self.datos, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _hora_y_fecha_natural(self):
        ahora = datetime.datetime.now()
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        meses = [
            "enero", "febrero", "marzo", "abril", "mayo", "junio",
            "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
        ]
        dia_sem = dias[ahora.weekday()]
        mes_nom = meses[ahora.month - 1]
        hora_12 = ahora.strftime("%I:%M %p").replace("AM", "de la mañana").replace("PM", "de la tarde")
        if ahora.hour >= 19 or ahora.hour < 5:
            hora_12 = ahora.strftime("%I:%M") + " de la noche"
        return f"Son las {hora_12}, hoy es {dia_sem} {ahora.day} de {mes_nom}."

    def _calcular_expresion(self, low):
        limpio = low.replace("cuánto es", "").replace("cuanto es", "").replace("calcula", "").strip()
        limpio = limpio.replace("por", "*").replace("x", "*").replace("entre", "/").replace("dividido", "/")
        limpio = limpio.replace("más", "+").replace("mas", "+").replace("menos", "-")
        limpio = re.sub(r'[^0-9+\-*/().\s]', '', limpio).strip()
        if re.search(r'\d+\s*[+\-*/]\s*\d+', limpio):
            try:
                res = eval(limpio, {"__builtins__": None}, {})
                if isinstance(res, float):
                    res_txt = f"{res:.2f}".rstrip('0').rstrip('.')
                else:
                    res_txt = str(res)
                return f"Eso da {res_txt}."
            except Exception:
                pass
        return None
    def _aplicar_prosodia_emocional(self, emocion):
        try:
            from voz_humana import liria_voz
            if emocion == "cansado_o_bajo":
                liria_voz.configurar_voz(tono=0.97, velocidad=0.92)
            elif emocion == "frustrado":
                liria_voz.configurar_voz(tono=0.99, velocidad=0.95)
            elif emocion == "alegre":
                liria_voz.configurar_voz(tono=1.06, velocidad=1.02)
            else:
                liria_voz.configurar_voz(tono=1.03, velocidad=0.98)
        except Exception:
            pass

    def responder(self, texto, es_creador=True, nombre_creador="Jean"):
        txt = str(texto or "").strip()
        if not txt:
            return "No alcancé a escucharte bien, dime de nuevo."

        low = txt.lower()

        # 0. Configurar clave API opcional por texto (ej. "clave groq gsk_...")
        m_api = re.search(r'clave\s+groq\s+(gsk_[A-Za-z0-9_]+)', txt)
        if m_api and es_creador:
            clave = m_api.group(1).strip()
            self.datos["groq_api_key"] = clave
            self._guardar_memoria()
            cerebro_humano.configurar_api_opcional(clave, "groq")
            return f"Listo {nombre_creador}, ya conecté mi cerebro conversacional avanzado en la nube."

        # 1. Guardar contacto en agenda (solo Creador)
        m_contacto = re.search(
            r'(?:guarda|agrega|anota)\s+(?:el\s+)?contacto\s+([a-záéíóúñ\s]+?)\s+(?:con\s+el\s+número|con\s+el\s+numero|número|numero|es)\s+([0-9+\s\-]+)',
            low
        )
        if m_contacto:
            if not es_creador:
                return "Solo mi creador puede guardar contactos en mi agenda."
            nom_c = m_contacto.group(1).strip()
            num_c = re.sub(r'[^0-9+]', '', m_contacto.group(2))
            if nom_c and len(num_c) >= 4:
                self.datos.setdefault("contactos", {})[nom_c] = num_c
                self._guardar_memoria()
                return f"Listo {nombre_creador}, guardé a {nom_c.capitalize()} con el número {num_c}."

        # 2. Ejecutar acciones reales del teléfono (alarmas, llamadas, mensajes, apps, BCV, batería)
        accion = ejecutar_accion_telefono(txt, agenda=self.datos.get("contactos", {}))
        if accion:
            return accion

        # 3. Hora y fecha
        if any(p in low for p in ("qué hora", "que hora", "dime la hora", "qué día", "que dia", "qué fecha", "que fecha")):
            return self._hora_y_fecha_natural()

        # 4. Cálculos matemáticos rápidos
        calc = self._calcular_expresion(low)
        if calc:
            return calc

        # 5. Recuerdos explícitos (Solo Creador)
        m_recuerda = re.search(r'(?:recuerda que|guarda que|anota que|no olvides que)\s+(.+)', txt, flags=re.IGNORECASE)
        if m_recuerda:
            if not es_creador:
                return "Por privacidad solo guardo recuerdos personales cuando estoy con mi creador."
            dato = m_recuerda.group(1).strip()
            self.datos["recuerdos"].append(dato)
            self._guardar_memoria()
            cerebro_humano.memoria.aprender_hecho_automatico("recuerda " + dato)
            return f"Listo {nombre_creador}, ya lo guardé en mi memoria: {dato}."

        if any(p in low for p in ("qué recuerdas", "que recuerdas", "mis recuerdos", "qué sabes de mí", "que sabes de mi")):
            if not es_creador:
                return "En modo cliente mantengo toda la información privada protegida."
            recs_db = cerebro_humano.memoria.buscar_recuerdos_relevantes(txt, limite=4)
            recs_json = self.datos.get("recuerdos", [])[-2:]
            combinados = recs_db + [r for r in recs_json if r not in recs_db]
            if not combinados:
                return f"Todavía no tenemos muchos recuerdos guardados, {nombre_creador}, pero mientras charlamos voy aprendiendo todo sobre ti."
            return f"Esto es lo que tengo presente de ti, {nombre_creador}: " + ". ".join(combinados[:3]) + "."

        # 6. Identidad y Copyright oficial
        if any(p in low for p in ("quién eres", "quien eres", "qué eres", "que eres", "preséntate", "presentate", "copyright", "derechos")):
            if es_creador:
                return f"Soy Liria AI, tu compañera digital. Fui creada por ti, {nombre_creador}, bajo derechos reservados 2026 Jean — Liria AI."
            return "Hola, soy Liria AI, asistente virtual creada por Jean (© 2026 Jean — Liria AI). Estoy aquí para atenderte."

        if any(p in low for p in ("quién soy", "quien soy", "me conoces")):
            if es_creador:
                return f"Claro que te conozco, eres {nombre_creador}, mi creador. Siempre sé cuando hablo contigo."
            return "Ahora mismo estoy en modo de atención al cliente. ¿Cuál es tu nombre?"

        # 7. Conversación humana con memoria episódica y prosodia emocional
        respuesta, emocion = cerebro_humano.generar_respuesta_humana(
            txt,
            es_creador=es_creador,
            nombre_creador=nombre_creador
        )
        self._aplicar_prosodia_emocional(emocion)
        return respuesta

mente_liria = MenteHumanaLiria()
