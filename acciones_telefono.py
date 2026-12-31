# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import urllib.parse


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
        url = f"https://whatsapp.com{num}&text={texto_cod}"
        if not self.es_android:
            return True, f"WhatsApp listo para {num}: {mensaje}"
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_VIEW)
            intent.setData(self.Uri.parse(url))
            act.startActivity(intent)
            return True, "Abriendo WhatsApp con el mensaje redactado."
        except Exception as e:
            return False, f"Error abriendo WhatsApp: {e}"

    def hacer_llamada(self, telefono):
        num = self.formatear_telefono_ve(telefono)
        if not self.es_android:
            return True, f"Llamando a {num}."
        try:
            act = self._actividad()
            intent = self.Intent(self.Intent.ACTION_CALL)
            intent.setData(self.Uri.parse(f"tel:{num}"))
            act.startActivity(intent)
            return True, f"Iniciando llamada a {num}."
        except Exception:
            try:
                act = self._actividad()
                intent = self.Intent(self.Intent.ACTION_DIAL)
                intent.setData(self.Uri.parse(f"tel:{num}"))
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
            act.startActivity(intent)
            return True, f"Alarma activada para las {hora:02d}:{minuto:02d}."
        except Exception as e:
            return False, f"No pude crear la alarma: {e}"

    def abrir_app(self, nombre_app):
        if not self.es_android:
            return False, "Solo disponible en Android."
        try:
            act = self._actividad()
            pm = act.getPackageManager()
            paquetes = pm.getInstalledApplications(0)
            objetivo = nombre_app.strip().lower()
            for i in range(paquetes.size()):
                app_info = paquetes.get(i)
                etiqueta = str(pm.getApplicationLabel(app_info)).lower()
                if objetivo in etiqueta:
                    launch = pm.getLaunchIntentForPackage(app_info.packageName)
                    if launch is not None:
                        act.startActivity(launch)
                        return True, f"Abriendo {etiqueta.title()}."
            return False, f"No encontré la aplicación {nombre_app}."
        except Exception as e:
            return False, f"Error al abrir aplicación: {e}"

