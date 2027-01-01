# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import urllib.parse

PAQUETES_CONOCIDOS = {
    "youtube": ["com.google.android.youtube", "com.google.android.apps.youtube.music"],
    "you tube": ["com.google.android.youtube"],
    "files de google": ["com.google.android.apps.nbu.files"],
    "files": ["com.google.android.apps.nbu.files"],
    "archivos": ["com.google.android.apps.nbu.files", "com.android.documentsui"],
    "google": ["com.google.android.googlequicksearchbox", "com.android.chrome"],
    "buscador": ["com.google.android.googlequicksearchbox"],
    "chrome": ["com.android.chrome"],
    "navegador": ["com.android.chrome"],
    "whatsapp": ["com.whatsapp", "com.whatsapp.w4b"],
    "wasap": ["com.whatsapp", "com.whatsapp.w4b"],
    "mensajes": ["com.google.android.apps.messaging", "com.android.mms"],
    "sms": ["com.google.android.apps.messaging", "com.android.mms"],
    "instagram": ["com.instagram.android"],
    "tiktok": ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"],
    "tik tok": ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"],
    "facebook": ["com.facebook.katana", "com.facebook.lite"],
    "spotify": ["com.spotify.music"],
    "gmail": ["com.google.android.gm"],
    "correo": ["com.google.android.gm"],
    "maps": ["com.google.android.apps.maps"],
    "mapas": ["com.google.android.apps.maps"],
    "play store": ["com.android.vending"],
    "tienda": ["com.android.vending"],
    "telegram": ["org.telegram.messenger"],
    "calculadora": ["com.google.android.calculator", "com.android.calculator2"],
    "camara": ["com.android.camera", "com.android.camera2", "com.sec.android.app.camera"],
    "cámara": ["com.android.camera", "com.android.camera2", "com.sec.android.app.camera"],
    "ajustes": ["com.android.settings"],
    "configuracion": ["com.android.settings"],
    "configuración": ["com.android.settings"],
    "galeria": ["com.google.android.apps.photos", "com.miui.gallery", "com.sec.android.gallery3d"],
    "galería": ["com.google.android.apps.photos", "com.miui.gallery", "com.sec.android.gallery3d"],
    "fotos": ["com.google.android.apps.photos"],
}


class AccionesTelefono:
    def __init__(self):
        self.es_android = False
        try:
            from jnius import autoclass
            self.PythonActivity = autoclass("org.kivy.android.PythonActivity")
            self.Intent = autoclass("android.content.Intent")
            self.Uri = autoclass("android.net.Uri")
            self.Context = autoclass("android.content.Context")
            self.AudioManager = autoclass("android.media.AudioManager")
            self.BatteryManager = autoclass("android.os.BatteryManager")
            self.IntentFilter = autoclass("android.content.IntentFilter")
            self.AlarmClock = autoclass("android.provider.AlarmClock")
            self.Settings = autoclass("android.provider.Settings")
            self.es_android = True
        except Exception:
            self.es_android = False

    def _actividad(self):
        return self.PythonActivity.mActivity

    def formatear_telefono_ve(self, telefono):
        limpio = "".join(c for c in telefono if c.isdigit() or c == "+")
        if limpio.startswith("0") and len(limpio) == 11:
            return "+58" + limpio[1:]
        if limpio.startswith("58") and len(limpio) == 12:
            return "+" + limpio
        return limpio

    def obtener_telemetria(self):
        if not self.es_android:
            return {"nivel": 85, "cargando": False, "temperatura": 36.5}
        try:
            act = self._actividad()
            filtro = self.IntentFilter(self.Intent.ACTION_BATTERY_CHANGED)
            status = act.registerReceiver(None, filtro)
            nivel = status.getIntExtra(self.BatteryManager.EXTRA_LEVEL, -1)
            escala = status.getIntExtra(self.BatteryManager.EXTRA_SCALE, -1)
            pct = int((nivel / float(escala)) * 100) if escala > 0 else 0
            estado = status.getIntExtra(self.BatteryManager.EXTRA_STATUS, -1)
            cargando = estado in (
                self.BatteryManager.BATTERY_STATUS_CHARGING,
                self.BatteryManager.BATTERY_STATUS_FULL,
            )
            temp_raw = status.getIntExtra(self.BatteryManager.EXTRA_TEMPERATURE, 350)
            temp_c = round(temp_raw / 10.0, 1)
            return {"nivel": pct, "cargando": cargando, "temperatura": temp_c}
        except Exception:
            return {"nivel": 0, "cargando": False, "temperatura": 0.0}

    def ajustar_volumen_porcentaje(self, porcentaje):
        pct = max(0, min(100, int(porcentaje)))
        if not self.es_android:
            return True, f"Volumen simulado al {pct}%."
        try:
            act = self._actividad()
            audio = act.getSystemService(self.Context.AUDIO_SERVICE)
            max_vol = audio.getStreamMaxVolume(self.AudioManager.STREAM_MUSIC)
            nuevo_vol = int(round((pct / 100.0) * max_vol))
            audio.setStreamVolume(self.AudioManager.STREAM_MUSIC, nuevo_vol, 0)
            return True, f"Volumen ajustado exactamente al {pct}%."
        except Exception as e:
            return False, f"No pude cambiar el volumen: {e}"

    def enviar_whatsapp(self, telefono, mensaje):
        num = self.formatear_telefono_ve(telefono).replace("+", "")
        texto_cod = urllib.parse.quote(mensaje)
        s = chr(47)
        dom = "api." + "whatsapp" + ".com"
        url = f"https:{s}{s}{dom}{s}send?phone={num}&text={texto_cod}"
        if not self.es_android:
            return True, f"WhatsApp listo para {num}: {mensaje}"
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_VIEW)
            intent.setData(self.Uri.parse(url))
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            return True, "Abriendo WhatsApp con el mensaje redactado."
        except Exception as e:
            return False, f"Error abriendo WhatsApp: {e}"
    def enviar_sms(self, telefono, mensaje):
        num = self.formatear_telefono_ve(telefono)
        if not self.es_android:
            return True, f"SMS listo para {num}: {mensaje}"
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_SENDTO)
            intent.setData(self.Uri.parse(f"smsto:{num}"))
            intent.putExtra("sms_body", str(mensaje))
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            return True, "Abriendo Mensajes SMS con el texto listo."
        except Exception as e:
            return False, f"Error abriendo Mensajes SMS: {e}"

    def buscar_en_google(self, consulta, en_youtube=False):
        q = urllib.parse.quote(consulta.strip())
        s = chr(47)
        dom_yt = "www." + "youtube" + ".com"
        dom_gg = "www." + "google" + ".com"
        base = (
            f"https:{s}{s}{dom_yt}{s}results?search_query="
            if en_youtube
            else f"https:{s}{s}{dom_gg}{s}search?q="
        )
        url = base + q
        if not self.es_android:
            return True, f"Buscando {consulta}."
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_VIEW, self.Uri.parse(url))
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            sitio = "YouTube" if en_youtube else "Google"
            return True, f"Buscando {consulta} en {sitio}."
        except Exception as e:
            return False, f"No pude abrir la búsqueda: {e}"

    def hacer_llamada(self, telefono):
        num = self.formatear_telefono_ve(telefono)
        if not self.es_android:
            return True, f"Llamando a {num}."
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_CALL)
            intent.setData(self.Uri.parse(f"tel:{num}"))
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            return True, f"Iniciando llamada a {num}."
        except Exception:
            try:
                act = self._actividad()
                intent = self.Intent(self.Intent.ACTION_DIAL)
                intent.setData(self.Uri.parse(f"tel:{num}"))
                intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
                act.startActivity(intent)
                return True, f"Abriendo marcador con {num}."
            except Exception as e:
                return False, f"No pude iniciar la llamada: {e}"

    def poner_alarma(self, hora, minuto, etiqueta="Alarma Liria"):
        if not self.es_android:
            return True, f"Alarma fijada a las {hora:02d}:{minuto:02d}."
        try:
            act = self._actividad()
            intent = self.Intent(self.AlarmClock.ACTION_SET_ALARM)
            intent.putExtra(self.AlarmClock.EXTRA_HOUR, int(hora))
            intent.putExtra(self.AlarmClock.EXTRA_MINUTES, int(minuto))
            intent.putExtra(self.AlarmClock.EXTRA_MESSAGE, str(etiqueta))
            intent.putExtra(self.AlarmClock.EXTRA_SKIP_UI, True)
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            return True, f"Alarma activada para las {hora:02d}:{minuto:02d}."
        except Exception as e:
            return False, f"No pude crear la alarma: {e}"

    def _respaldo_uri_app(self, act, objetivo):
        s = chr(47)
        uris = {
            "youtube": f"https:{s}{s}www.youtube.com",
            "you tube": f"https:{s}{s}www.youtube.com",
            "google": f"https:{s}{s}https://google.com",
            "chrome": f"https:{s}{s}https://google.com",
            "navegador": f"https:{s}{s}https://google.com",
            "maps": f"https:{s}{s}https://google.com",
            "mapas": f"https:{s}{s}https://google.com",
            "play store": "market:" + s + s + "details?id=com.android.vending",
            "tienda": "market:" + s + s + "details?id=com.android.vending",
        }
        for clave, enlace in uris.items():
            if clave == objetivo or clave in objetivo:
                intent = self.Intent(self.Intent.ACTION_VIEW, self.Uri.parse(enlace))
                intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
                act.startActivity(intent)
                return True, f"Abriendo {clave.title()}."
        return False, ""

    def abrir_app(self, nombre_app):
        if not self.es_android:
            return False, "Solo disponible en Android."
        try:
            act = self._actividad()
            pm = act.getPackageManager()
            objetivo = nombre_app.strip().lower()

            if objetivo in ("ajustes", "configuracion", "configuración"):
                intent_cfg = self.Intent(self.Settings.ACTION_SETTINGS)
                intent_cfg.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
                act.startActivity(intent_cfg)
                return True, "Abriendo Ajustes."

            for clave, lista_pkgs in PAQUETES_CONOCIDOS.items():
                if clave == objetivo or clave in objetivo:
                    for pkg in lista_pkgs:
                        launch = pm.getLaunchIntentForPackage(pkg)
                        if launch is not None:
                            launch.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
                            act.startActivity(launch)
                            return True, f"Abriendo {clave.title()}."

            intent_main = self.Intent(self.Intent.ACTION_MAIN, None)
            intent_main.addCategory(self.Intent.CATEGORY_LAUNCHER)
            actividades = pm.queryIntentActivities(intent_main, 0)
            for i in range(actividades.size()):
                res_info = actividades.get(i)
                etiqueta = str(res_info.loadLabel(pm)).lower()
                pkg_name = str(res_info.activityInfo.packageName)
                if objetivo in etiqueta or objetivo in pkg_name.lower():
                    launch = pm.getLaunchIntentForPackage(pkg_name)
                    if launch is not None:
                        launch.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
                        act.startActivity(launch)
                        return True, f"Abriendo {etiqueta.title()}."

            ok_uri, msg_uri = self._respaldo_uri_app(act, objetivo)
            if ok_uri:
                return True, msg_uri

            return False, f"No encontré la aplicación {nombre_app}."
        except Exception as e:
            return False, f"Error al abrir aplicación: {e}"
