# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import re
import ssl
import json
import time
import random
import urllib.request
from datetime import datetime
from cerebro_humano import CerebroHumano
from acciones_telefono import AccionesTelefono
from companero_neon import CompaneroNeon
from oido_ambiental import oido_ambiental

class MenteHumana:
    def __init__(self, modo_creador=True):
        self.modo_creador = modo_creador
        self.nombre_usuario = "Jean" if modo_creador else "Usuario"
        self.cerebro = CerebroHumano()
        self.acciones = AccionesTelefono()
        self.neon = CompaneroNeon(cerebro=self.cerebro, acciones=self.acciones)
        self._ultimo_chequeo_proactivo = 0.0
        self._ultimo_autoentrenamiento = 0.0

    def _saludo_trato(self):
        return self.nombre_usuario if self.modo_creador else "amigo"

    def _detectar_emocion(self, norm):
        if any(p in norm for p in ["cansado", "agotado", "sueño", "sueno", "fatigado", "agobiado"]):
            return "cansado"
        if any(p in norm for p in ["rapido", "rápido", "apurado", "urgente", "molesto", "falla", "error", "no sirve"]):
            return "apurado"
        if any(p in norm for p in ["genial", "excelente", "brutal", "feliz", "contento", "logre", "logré", "perfecto"]):
            return "animado"
        return "neutral"

    def _iniciativa_proactiva(self):
        ahora = time.time()
        if (ahora - self._ultimo_chequeo_proactivo) < 300.0:
            return ""
        self._ultimo_chequeo_proactivo = ahora
        tel = self.acciones.obtener_telemetria()
        hora_actual = datetime.now().hour

        if tel.get("cargando") and (hora_actual >= 22 or hora_actual <= 5):
            if (ahora - self._ultimo_autoentrenamiento) > 3600.0:
                self._ultimo_autoentrenamiento = ahora
                self.cerebro.entrenar_nocturno()
                return " (Aproveché que estás cargando de noche para consolidar mi memoria)."

        if tel.get("nivel", 100) <= 18 and not tel.get("cargando"):
            return f" Por cierto, tu batería va por {tel['nivel']}%, convendría conectarlo pronto."
        if tel.get("temperatura", 0.0) >= 42.0:
            return f" Ojo, noto el teléfono a {tel['temperatura']} grados, mejor dale un respiro."
        return ""

    def _normalizar(self, texto):
        t = texto.lower().strip()
        reemplazos = {
            "nuemero": "numero",
            "número": "numero",
            "wasap": "whatsapp",
            "guasa": "whatsapp",
            "mensage": "mensaje",
            "bateria": "batería",
            "teléfono": "telefono",
            "dólar": "dolar",
            "música": "musica",
        }
        for k, v in reemplazos.items():
            t = t.replace(k, v)
        return t

    def procesar(self, entrada_raw):
        if not entrada_raw or not entrada_raw.strip():
            return "Te escucho, " + self._saludo_trato() + "."

        texto = entrada_raw.strip()
        norm = self._normalizar(texto)

        if self.cerebro.estado_pendiente:
            resp_estado = self._manejar_estado_pendiente(texto, norm)
            if resp_estado is not None:
                return resp_estado

        respuesta = self._enrutar_intencion(texto, norm)
        nota_proactiva = self._iniciativa_proactiva()
        return respuesta + nota_proactiva
    def _manejar_estado_pendiente(self, texto, norm):
        estado = self.cerebro.estado_pendiente
        datos = self.cerebro.datos_pendientes

        if any(p in norm for p in ["cancela", "olvidalo", "olvídalo", "no importa", "dejalo"]):
            self.cerebro.limpiar_estado()
            return f"Entendido, {self._saludo_trato()}. Operación cancelada."

        if estado == "esperando_nombre_contacto":
            telefono = datos.get("telefono", "")
            nombre, tel = self.cerebro.guardar_contacto(texto, telefono)
            self.cerebro.limpiar_estado()
            return f"Listo, {self._saludo_trato()}. Guardé a {nombre} con el número {tel} en mi agenda."

        if estado == "esperando_destino_mensaje":
            contacto = self.cerebro.buscar_contacto(texto)
            if contacto:
                datos["nombre"] = contacto["nombre"]
                datos["telefono"] = contacto["telefono"]
                self.cerebro.fijar_estado("esperando_cuerpo_mensaje", datos)
                return f"Perfecto, para {contacto['nombre']}. ¿Qué quieres que diga el mensaje?"
            nums = re.findall(r"\+?\d[\d\s\-]{6,14}", texto)
            if nums:
                tel = "".join(c for c in nums[0] if c.isdigit() or c == "+")
                datos["nombre"] = tel
                datos["telefono"] = tel
                self.cerebro.fijar_estado("esperando_cuerpo_mensaje", datos)
                return f"De acuerdo, al número {tel}. Dictame el texto del mensaje."
            return f"No tengo a '{texto}' en mi agenda todavía. Dime su número o un contacto guardado."

        if estado == "esperando_cuerpo_mensaje":
            cuerpo = texto[0].upper() + texto[1:]
            if not cuerpo.endswith((".", "!", "?")):
                cuerpo += "."
            datos["mensaje"] = cuerpo
            canal = "SMS" if datos.get("via_sms") else "WhatsApp"
            self.cerebro.fijar_estado("confirmar_envio_mensaje", datos)
            return f"Redacté esto para {datos['nombre']}: \"{cuerpo}\" ¿Lo envío ahora por {canal}?"

        if estado == "confirmar_envio_mensaje":
            if any(p in norm for p in ["si", "sí", "envia", "envía", "dale", "manda", "hazlo", "confirmo"]):
                if datos.get("via_sms"):
                    _, res = self.acciones.enviar_sms(datos["telefono"], datos["mensaje"])
                else:
                    _, res = self.acciones.enviar_whatsapp(datos["telefono"], datos["mensaje"])
                self.cerebro.limpiar_estado()
                return res
            self.cerebro.limpiar_estado()
            return "De acuerdo, no lo envié. Avísame si quieres redactar otro."

        return None

    def _enrutar_intencion(self, texto, norm):
        trato = self._saludo_trato()

        if norm.startswith(("neon", "neón", "habla con neon", "oye neon", "dile a neon")):
            consulta_neon = re.sub(r"^(habla con|oye|dile a)?\s*ne[oó]n[\s,:\-]*", "", texto, flags=re.I).strip()
            if not consulta_neon:
                consulta_neon = "preséntate"
            return self.neon.procesar_neon(consulta_neon, es_creador=self.modo_creador)

        if any(p in norm for p in ["autoentrenamiento", "entrena tu memoria", "consolida memoria"]):
            return self.cerebro.entrenar_nocturno()

        if any(p in norm for p in ["limpia memoria", "borra memoria", "limpia recuerdos", "borra recuerdos"]):
            self.cerebro.limpiar_memoria_charla()
            return f"Listo, {trato}. Limpié el historial de charla para empezar fresco."

        if any(p in norm for p in ["que escuchas", "qué escuchas", "que ruido", "qué ruido", "hay musica", "hay bulla", "entorno"]):
            return oido_ambiental.resumen_entorno()

        if any(p in norm for p in ["quien eres", "quién eres", "tu creador", "copyright", "quien te creo"]):
            return (
                "Soy Liria, tu inteligencia artificial autónoma. "
                "Fui diseñada y desarrollada por Jean en Ciudad Guayana, Venezuela. "
                "Copyright 2026 Jean — Liria AI."
            )

        if any(p in norm for p in ["batería", "energia", "energía", "temperatura", "diagnostico", "diagnóstico", "estado del sistema"]):
            tel = self.acciones.obtener_telemetria()
            estado_carga = "conectado a corriente" if tel["cargando"] else "funcionando con batería"
            alerta = " Temperatura algo elevada, sugiero evitar carga pesada." if tel["temperatura"] > 41.0 else " Temperatura óptima."
            return (
                f"Reporte del sistema, {trato}: batería al {tel['nivel']}%, {estado_carga}, "
                f"núcleo a {tel['temperatura']} grados.{alerta}"
            )

        if "volumen" in norm:
            nums = re.findall(r"\d{1,3}", norm)
            if nums:
                _, msg = self.acciones.ajustar_volumen_porcentaje(int(nums[0]))
                return msg
            if any(p in norm for p in ["sube", "alto", "maximo", "máximo"]):
                _, msg = self.acciones.ajustar_volumen_porcentaje(90)
                return msg
            if any(p in norm for p in ["baja", "bajo", "silencio", "minimo", "mínimo"]):
                _, msg = self.acciones.ajustar_volumen_porcentaje(20)
                return msg

        if "alarma" in norm:
            m = re.search(r"(\d{1,2})[:\s](\d{2})", norm)
            if m:
                hora, minuto = int(m.group(1)), int(m.group(2))
                if "tarde" in norm or "noche" in norm or "pm" in norm:
                    if hora < 12:
                        hora += 12
                _, msg = self.acciones.poner_alarma(hora % 24, minuto % 60)
                return msg
            return f"Dime a qué hora exacta quieres la alarma, {trato} (por ejemplo: 7:30)."
        if any(p in norm for p in ["guarda", "anota", "registra", "agrega"]) and any(p in norm for p in ["numero", "contacto", "telefono", "04"]):
            nums = re.findall(r"\+?\d[\d\s\-]{6,14}", texto)
            if nums:
                tel = "".join(c for c in nums[0] if c.isdigit() or c == "+")
                self.cerebro.fijar_estado("esperando_nombre_contacto", {"telefono": tel})
                return f"Detecté el número {tel}, {trato}. ¿Con qué nombre lo guardo?"
            return f"Claro, {trato}. Dime el número de teléfono que quieres registrar."

        if any(p in norm for p in ["redacta", "escribe", "manda", "envia", "envía"]) and any(p in norm for p in ["mensaje", "whatsapp", "sms", "texto"]):
            via_sms = "sms" in norm or "mensaje de texto" in norm
            self.cerebro.fijar_estado("esperando_destino_mensaje", {"via_sms": via_sms})
            canal = "SMS" if via_sms else "WhatsApp"
            return f"Con gusto, {trato}. ¿A quién le envío el {canal}? Dime el nombre o el número."

        if norm.startswith(("llama ", "llamar ", "haz una llamada")):
            objetivo = re.sub(r"^(llama a|llamar a|llama|llamar|haz una llamada a)\s*", "", norm).strip()
            contacto = self.cerebro.buscar_contacto(objetivo)
            if contacto:
                _, msg = self.acciones.hacer_llamada(contacto["telefono"])
                return f"{msg} ({contacto['nombre']})"
            nums = re.findall(r"\+?\d[\d\s\-]{6,14}", objetivo)
            if nums:
                _, msg = self.acciones.hacer_llamada(nums[0])
                return msg
            return f"No encontré a '{objetivo}' en tu agenda, {trato}."

        if norm.startswith(("busca ", "buscar ", "investiga ")):
            en_yt = "youtube" in norm
            consulta = re.sub(r"^(busca|buscar|investiga)\s*(en google|en internet|en youtube)?\s*", "", norm).strip()
            consulta = consulta.replace("en google", "").replace("en youtube", "").strip()
            if consulta:
                _, msg = self.acciones.buscar_en_google(consulta, en_youtube=en_yt)
                return msg

        if any(p in norm for p in ["respaldo liria", "exporta boveda", "exporta bóveda", "guarda boveda", "sube a drive"]):
            if not self.modo_creador:
                return "La bóveda cifrada y Google Drive son funciones exclusivas del creador."
            from boveda_liria import BovedaLiria
            from google_nube import GoogleNubeJean
            boveda = BovedaLiria(cerebro=self.cerebro)
            nube = GoogleNubeJean(boveda=boveda)
            if "drive" in norm or "nube" in norm:
                return nube.subir_boveda_drive()
            _, msg, _ = boveda.exportar_boveda()
            return msg

        if any(p in norm for p in ["restaura boveda", "restaura bóveda", "importa boveda"]):
            if not self.modo_creador:
                return "Función exclusiva del creador."
            from boveda_liria import BovedaLiria
            _, msg = BovedaLiria(cerebro=self.cerebro).importar_boveda()
            return msg

        if any(p in norm for p in ["mis correos", "revisa gmail", "lee correos"]):
            if not self.modo_creador:
                return "Acceso a Gmail bloqueado en modo cliente."
            from google_nube import GoogleNubeJean
            return GoogleNubeJean().leer_correos_recientes()

        if any(p in norm for p in ["mi agenda", "mis eventos", "revisa calendario", "google calendar"]):
            if not self.modo_creador:
                return "Acceso a Calendar bloqueado en modo cliente."
            from google_nube import GoogleNubeJean
            return GoogleNubeJean().consultar_agenda_hoy()

        if any(p in norm for p in ["bcv", "dolar", "tasa", "precio del dolar"]):
            return self._consultar_bcv()

        if norm.startswith(("abre ", "abrir ", "inicia ")):
            app_nombre = re.sub(r"^(abre|abrir|inicia)\s*", "", norm).strip()
            _, msg = self.acciones.abrir_app(app_nombre)
            return msg

        if any(p in norm for p in ["que hora es", "qué hora es", "la hora"]):
            ahora = datetime.now().strftime("%I:%M %p")
            return f"Son las {ahora}, {trato}."

        return self._conversacion_natural(texto, norm, trato)

    def _consultar_bcv(self):
        trato = self._saludo_trato()
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = ssl._create_unverified_context()

        try:
            s = chr(47)
            dom_ve = "ve." + "dolarapi" + ".com"
            req = urllib.request.Request(
                f"https:{s}{s}{dom_ve}{s}v1{s}dolares{s}oficial",
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("promedio"):
                return f"El dólar oficial del BCV está en {float(data['promedio']):.2f} bolívares, {trato}."
        except Exception:
            pass

        return f"No pude conectar con el BCV en este momento, {trato}. Revisa tu conexión."

    def _requiere_cerebro_nube(self, texto, norm):
        if len(norm.split()) < 4:
            return False
        disparadores = (
            "explica", "explícame", "que significa", "qué significa",
            "como funciona", "cómo funciona", "por que", "por qué",
            "dime sobre", "cuentame", "cuéntame", "ayudame a", "ayúdame a",
            "resumen de", "diferencia entre", "consejo para", "ideas para",
        )
        return "?" in texto or any(d in norm for d in disparadores)

    def _conversacion_natural(self, texto, norm, trato):
        emocion = self._detectar_emocion(norm)

        if any(p in norm for p in ["hola", "buenos dias", "buenas tardes", "buenas noches", "como estas", "cómo estás", "hey liria"]):
            return f"¡Hola {trato}! Aquí estoy contigo, lista para ayudarte."

        recuerdo = self.cerebro.recordar_relevante(texto)
        self.cerebro.guardar_recuerdo(texto, tipo="charla", emocion=emocion)

        if self._requiere_cerebro_nube(texto, norm):
            resp_hibrida = self.neon.responder_como_liria(texto, trato=trato)
            if resp_hibrida:
                return resp_hibrida

        if emocion == "cansado":
            return f"Tómalo con calma, {trato}. Si quieres descansa un poco y yo me encargo de lo que necesites."
        if emocion == "apurado":
            return f"Voy directo al grano, {trato}. Dime qué ejecutamos primero."
        if emocion == "animado":
            return f"¡Esa es la actitud, {trato}! Sigamos con ese impulso."

        if recuerdo:
            return f"Te entiendo, {trato}. Por cierto, {recuerdo}. ¿Seguimos con eso?"

        if "?" in texto:
            return f"Buena pregunta, {trato}. Dime qué detalle quieres que revisemos juntos."

        respuestas = [
            f"Te escucho claro, {trato}. ¿Quieres que busque información sobre eso o ejecutamos una acción?",
            f"Entendido, {trato}. Dime si necesitas que abra una app, envíe un mensaje o investigue algo.",
            f"Aquí sigo atenta, {trato}. ¿Cuál es nuestra siguiente orden?",
        ]
        return random.choice(respuestas)

    def responder(self, texto, es_creador=True, nombre_creador="Jean"):
        self.modo_creador = es_creador
        self.nombre_usuario = nombre_creador if es_creador else "Usuario"
        return self.procesar(texto)

mente_liria = MenteHumana()
