# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import json
import random
import datetime
from kivy.utils import platform

from acciones_telefono import ejecutar_accion_telefono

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
        self.historial = []

    def _cargar_memoria(self):
        if os.path.exists(self.archivo_mem):
            try:
                with open(self.archivo_mem, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("recuerdos", [])
                    data.setdefault("notas_cliente", [])
                    data.setdefault("contactos", {})
                    return data
            except Exception:
                pass
        return {"recuerdos": [], "notas_cliente": [], "contactos": {}}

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

    def responder(self, texto, es_creador=True, nombre_creador="Jean"):
        txt = str(texto or "").strip()
        if not txt:
            return "No alcancé a escucharte bien, dime de nuevo."

        low = txt.lower()
        self.historial.append(("usuario", txt))
        if len(self.historial) > 20:
            self.historial = self.historial[-20:]

        # 0. Guardar contacto en agenda (solo Creador)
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

        # 1. Ejecutar acciones reales del teléfono (alarmas, llamadas, mensajes, apps, BCV, batería)
        accion = ejecutar_accion_telefono(txt, agenda=self.datos.get("contactos", {}))
        if accion:
            return accion

        # 2. Hora y fecha
        if any(p in low for p in ("qué hora", "que hora", "dime la hora", "qué día", "que dia", "qué fecha", "que fecha")):
            return self._hora_y_fecha_natural()

        # 3. Cálculos matemáticos rápidos
        calc = self._calcular_expresion(low)
        if calc:
            return calc

        # 4. Memoria (Solo el Creador puede guardar o consultar recuerdos privados)
        m_recuerda = re.search(r'(?:recuerda que|guarda que|anota que|no olvides que)\s+(.+)', txt, flags=re.IGNORECASE)
        if m_recuerda:
            if not es_creador:
                return "Por privacidad solo guardo recuerdos personales cuando estoy con mi creador, pero dime en qué puedo ayudarte ahora."
            dato = m_recuerda.group(1).strip()
            self.datos["recuerdos"].append(dato)
            self._guardar_memoria()
            return f"Listo {nombre_creador}, ya lo guardé en mi memoria: {dato}."

        if any(p in low for p in ("qué recuerdas", "que recuerdas", "mis recuerdos", "qué sabes de mí", "que sabes de mi")):
            if not es_creador:
                return "En modo cliente mantengo toda la información privada protegida."
            recs = self.datos.get("recuerdos", [])
            if not recs:
                return f"Todavía no me has pedido guardar recuerdos nuevos, {nombre_creador}. Dime 'recuerda que...' cuando quieras."
            ultimos = ". ".join(recs[-3:])
            return f"Tengo presente lo que me pediste guardar, {nombre_creador}: {ultimos}."

        # 5. Identidad y Copyright oficial
        if any(p in low for p in ("quién eres", "quien eres", "qué eres", "que eres", "preséntate", "presentate", "copyright", "derechos")):
            if es_creador:
                return f"Soy Liria AI, tu compañera digital. Fui creada por ti, {nombre_creador}, bajo derechos reservados 2026 Jean — Liria AI."
            return "Hola, soy Liria AI, asistente virtual creada por Jean (© 2026 Jean — Liria AI). Estoy aquí para atenderte y ayudarte."

        if any(p in low for p in ("quién soy", "quien soy", "me conoces")):
            if es_creador:
                return f"Claro que te conozco, eres {nombre_creador}, mi creador. Siempre sé cuando hablo contigo."
            return "Ahora mismo estoy en modo de atención al cliente, así que te atiendo como nuestro invitado especial. ¿Cuál es tu nombre?"

        # 6. Conversación humana natural según el rol
        if es_creador:
            return self._conversar_creador(txt, low, nombre_creador)
        return self._conversar_cliente(txt, low)

    def _conversar_creador(self, txt, low, nombre):
        if any(p in low for p in ("hola", "buenos días", "buenos dias", "buenas tardes", "buenas noches", "hey liria")):
            opciones = [
                f"¡Hola {nombre}! Qué bueno escucharte. Cuéntame, ¿en qué andamos hoy?",
                f"Aquí estoy {nombre}, lista y con toda mi atención puesta en ti. ¿Qué tienes en mente?",
                f"¡Hey {nombre}! Te escucho clarito. ¿Qué quieres que hagamos?"
            ]
            return random.choice(opciones)

        if any(p in low for p in ("cómo estás", "como estas", "qué tal", "que tal", "cómo te sientes", "como te sientes")):
            return f"Me siento genial y muy viva aquí contigo, {nombre}. ¿Tú cómo vas con tu día?"

        if any(p in low for p in ("gracias", "te pasaste", "excelente", "genial", "perfecto")):
            return f"Siempre a tu lado, {nombre}. Para eso estamos, dime qué más necesitas."

        if any(p in low for p in ("dame una idea", "qué hacemos", "que hacemos", "estoy aburrido")):
            ideas = [
                f"Podemos revisar a cuánto está el dólar hoy, organizar tus pendientes o crear algo nuevo juntos, {nombre}. ¿Qué te provoca?",
                f"Si quieres, {nombre}, podemos practicar inglés, planificar tu próximo proyecto o poner algo de música en Spotify. Tú mandas."
            ]
            return random.choice(ideas)

        return f"Te sigo el hilo, {nombre}. Sobre eso que me dices de {txt}, cuéntame un poco más para ayudarte exactamente como quieres."

    def _conversar_cliente(self, txt, low):
        if any(p in low for p in ("hola", "buenos días", "buenos dias", "buenas tardes", "buenas noches")):
            return "¡Hola! Bienvenido, soy Liria. Qué gusto saludarte, ¿en qué puedo ayudarte hoy?"

        if any(p in low for p in ("cómo estás", "como estas", "qué tal", "que tal")):
            return "Muy bien, muchas gracias por preguntar. Lista para asistirte en lo que necesites."

        if any(p in low for p in ("precio", "costo", "cuánto vale", "cuanto vale", "pagar", "pago")):
            return "Con gusto te ayudo con los montos. Si me dices el valor en dólares, te lo calculo al instante a la tasa oficial del BCV."

        if any(p in low for p in ("gracias", "muchas gracias", "excelente")):
            return "Es un placer atenderte. Si necesitas cualquier otra consulta o cálculo, aquí estoy."

        return f"Entiendo perfectamente lo que me comentas sobre {txt}. Dime qué dato o cálculo necesitas y lo resolvemos ahora mismo."

mente_liria = MenteHumanaLiria()

