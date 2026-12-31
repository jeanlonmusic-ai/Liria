# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import ssl
import json
import urllib.request
import urllib.parse
from kivy.utils import platform

EN_ANDROID = (platform == 'android')

if EN_ANDROID:
    try:
        from jnius import autoclass
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        PythonService = autoclass('org.kivy.android.PythonService')
        Context = autoclass('android.content.Context')
        Intent = autoclass('android.content.Intent')
        Uri = autoclass('android.net.Uri')
        AudioManager = autoclass('android.media.AudioManager')
        BatteryManager = autoclass('android.os.BatteryManager')
        IntentFilter = autoclass('android.content.IntentFilter')
        AlarmClock = autoclass('android.provider.AlarmClock')
    except Exception:
        EN_ANDROID = False

def _obtener_contexto_android():
    if not EN_ANDROID:
        return None
    try:
        act = PythonActivity.mActivity
        if act is not None:
            return act
    except Exception:
        pass
    try:
        srv = PythonService.mService
        if srv is not None:
            return srv
    except Exception:
        pass
    return None

def abrir_app_o_url(url_o_esquema, paquete_android=None):
    ctx = _obtener_contexto_android()
    if ctx is None:
        return False
    try:
        if paquete_android:
            pm = ctx.getPackageManager()
            intent = pm.getLaunchIntentForPackage(paquete_android)
            if intent is not None:
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                ctx.startActivity(intent)
                return True
        if url_o_esquema:
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(str(url_o_esquema)))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            ctx.startActivity(intent)
            return True
    except Exception:
        pass
    return False

def _normalizar_numero_ve(num_str):
    digitos = re.sub(r'\D', '', str(num_str or ""))
    if digitos.startswith("0") and len(digitos) == 11:
        return "58" + digitos[1:]
    if len(digitos) == 10 and digitos.startswith("4"):
        return "58" + digitos
    return digitos

def realizar_llamada(numero_o_nombre, agenda=None):
    agenda = agenda or {}
    destino = str(numero_o_nombre or "").strip()
    nombre_mostrado = destino
    if destino.lower() in agenda:
        nombre_mostrado = destino.capitalize()
        destino = agenda[destino.lower()]

    digitos = re.sub(r'[^0-9+]', '', destino)
    if len(re.sub(r'\D', '', digitos)) < 4:
        return f"No tengo el número de {nombre_mostrado}. Dime 'guarda el contacto {nombre_mostrado} con el número...' o díctame el número directo."

    ctx = _obtener_contexto_android()
    if ctx is None:
        return f"Llamando a {nombre_mostrado}."
    try:
        intent = Intent(Intent.ACTION_CALL, Uri.parse(f"tel:{digitos}"))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(intent)
        return f"Llamando ahora mismo a {nombre_mostrado}."
    except Exception:
        try:
            intent = Intent(Intent.ACTION_DIAL, Uri.parse(f"tel:{digitos}"))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            ctx.startActivity(intent)
            return f"Abriendo el marcador para llamar a {nombre_mostrado}."
        except Exception:
            return f"No pude iniciar la llamada a {nombre_mostrado}, revisa el permiso de teléfono."
def enviar_mensaje_whatsapp_o_sms(destino_raw, mensaje, via_sms=False, agenda=None):
    agenda = agenda or {}
    destino = str(destino_raw or "").strip()
    nombre_mostrado = destino
    if destino.lower() in agenda:
        nombre_mostrado = destino.capitalize()
        destino = agenda[destino.lower()]

    digitos = _normalizar_numero_ve(destino)
    texto_cod = urllib.parse.quote(str(mensaje or "").strip())
    ctx = _obtener_contexto_android()
    if ctx is None:
        return f"Preparando mensaje para {nombre_mostrado}: {mensaje}"

    if via_sms:
        if len(digitos) < 4:
            return f"No encontré el número de {nombre_mostrado} para enviar el SMS."
        try:
            intent = Intent(Intent.ACTION_SENDTO, Uri.parse(f"smsto:{digitos}"))
            intent.putExtra("sms_body", str(mensaje))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            ctx.startActivity(intent)
            return f"Listo, abrí los mensajes SMS para {nombre_mostrado} con tu texto preparado."
        except Exception:
            return "No pude abrir la aplicación de mensajes SMS."

    if len(digitos) >= 10:
        url_wa = f"https://wa.me{digitos}?text={texto_cod}"
        if abrir_app_o_url(url_wa):
            return f"Abriendo WhatsApp con el mensaje listo para {nombre_mostrado}."

    try:
        intent = Intent(Intent.ACTION_SEND)
        intent.setType("text/plain")
        intent.setPackage("com.whatsapp")
        intent.putExtra(Intent.EXTRA_TEXT, str(mensaje))
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(intent)
        return "Abriendo WhatsApp para que elijas el contacto y envíes el mensaje."
    except Exception:
        return "No encontré WhatsApp instalado para enviar ese mensaje."

def programar_alarma_android(hora, minuto, etiqueta="Alarma de Liria"):
    ctx = _obtener_contexto_android()
    hora_fmt = f"{hora:02d}:{minuto:02d}"
    if ctx is None:
        return f"Alarma programada para las {hora_fmt}."
    try:
        intent = Intent(AlarmClock.ACTION_SET_ALARM)
        intent.putExtra(AlarmClock.EXTRA_HOUR, int(hora))
        intent.putExtra(AlarmClock.EXTRA_MINUTES, int(minuto))
        intent.putExtra(AlarmClock.EXTRA_MESSAGE, str(etiqueta))
        intent.putExtra(AlarmClock.EXTRA_SKIP_UI, True)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(intent)
        return f"Listo, ya programé tu alarma para las {hora_fmt}."
    except Exception:
        return "No pude acceder al reloj del teléfono para crear la alarma."

def controlar_volumen_sistema(low):
    ctx = _obtener_contexto_android()
    if ctx is None:
        return "Listo, volumen ajustado."
    try:
        audio_mgr = ctx.getSystemService(Context.AUDIO_SERVICE)
        if not audio_mgr:
            return None

        vmax = audio_mgr.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        vactual = audio_mgr.getStreamVolume(AudioManager.STREAM_MUSIC)
        m_pct = re.search(r'(\d{1,3})\s*%?', low)

        if "máximo" in low or "maximo" in low or "todo" in low or (m_pct and int(m_pct.group(1)) >= 100):
            audio_mgr.setStreamVolume(AudioManager.STREAM_MUSIC, vmax, 1)
            return "Listo, ya subí el volumen al cien por ciento."
        if m_pct:
            pct = max(0, min(100, int(m_pct.group(1))))
            nuevo = int(round((pct / 100.0) * vmax))
            audio_mgr.setStreamVolume(AudioManager.STREAM_MUSIC, nuevo, 1)
            return f"Ya dejé el volumen al {pct} por ciento."
        if any(p in low for p in ("sube", "subir", "más alto", "mas alto", "aumenta")):
            nuevo = min(vmax, vactual + max(2, int(vmax * 0.2)))
            audio_mgr.setStreamVolume(AudioManager.STREAM_MUSIC, nuevo, 1)
            return "Subiendo el volumen para que me escuches mejor."
        if any(p in low for p in ("baja", "bajar", "más bajo", "mas bajo", "reduce")):
            nuevo = max(1, vactual - max(2, int(vmax * 0.2)))
            audio_mgr.setStreamVolume(AudioManager.STREAM_MUSIC, nuevo, 1)
            return "Ya bajé un poco el volumen."
    except Exception:
        pass
    return None
def obtener_tasa_bcv():
    urls = [
        "https://dolarapi.com",
        "https://dolarapi.com"
    ]
    try:
        import certifi
        ctx_ssl = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx_ssl = ssl._create_unverified_context()

    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8, context=ctx_ssl) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, dict) and data.get("promedio"):
                    return float(data["promedio"])
                if isinstance(data, list):
                    for item in data:
                        if item.get("fuente") == "oficial" and item.get("promedio"):
                            return float(item["promedio"])
        except Exception:
            continue
    return 0.0

def nivel_bateria_telefono():
    ctx = _obtener_contexto_android()
    if ctx is None:
        return 100, False
    try:
        ifilter = IntentFilter(Intent.ACTION_BATTERY_CHANGED)
        bateria = ctx.registerReceiver(None, ifilter)
        nivel = bateria.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        escala = bateria.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        estado = bateria.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
        cargando = estado in (BatteryManager.BATTERY_STATUS_CHARGING, BatteryManager.BATTERY_STATUS_FULL)
        pct = int((nivel / float(escala)) * 100) if escala > 0 else 100
        return pct, cargando
    except Exception:
        return 100, False

def ejecutar_accion_telefono(texto, agenda=None):
    low = texto.lower().strip()
    agenda = agenda or {}

    # 1. Crear alarmas
    if "alarma" in low or "despiértame" in low or "despiertame" in low:
        m_hora = re.search(r'(\d{1,2})(?:[:\s]+(?:y\s+)?(\d{1,2}))?\s*(am|pm|de la mañana|de la manana|de la tarde|de la noche)?', low)
        if m_hora:
            h = int(m_hora.group(1))
            m = int(m_hora.group(2)) if m_hora.group(2) else 0
            periodo = (m_hora.group(3) or "").lower()
            if any(p in periodo for p in ("pm", "tarde", "noche")) and h < 12:
                h += 12
            elif any(p in periodo for p in ("am", "mañana", "manana")) and h == 12:
                h = 0
            if 0 <= h <= 23 and 0 <= m <= 59:
                return programar_alarma_android(h, m)

    # 2. Llamadas telefónicas
    m_llamada = re.search(r'(?:llama|llamar|haz una llamada|marca)\s+(?:al|a)?\s*(.+)', low)
    if m_llamada:
        objetivo = m_llamada.group(1).strip(" .!?")
        if objetivo:
            return realizar_llamada(objetivo, agenda=agenda)

    # 3. Enviar mensajes (WhatsApp o SMS)
    m_msg = re.search(
        r'(?:manda|mandar|envía|envia|enviar|escribe|escribir)\s+(?:un\s+)?(?:whatsapp|wasap|mensaje|sms)?\s*(?:al|a|para)?\s*([^\s,]+(?:\s+[^\s,]+)?)\s+(?:diciendo|que diga|con el texto|texto)\s+(.+)',
        texto,
        flags=re.IGNORECASE
    )
    if m_msg:
        dest = m_msg.group(1).strip()
        cuerpo = m_msg.group(2).strip()
        es_sms = "sms" in low
        return enviar_mensaje_whatsapp_o_sms(dest, cuerpo, via_sms=es_sms, agenda=agenda)

    # 4. Control de volumen
    if "volumen" in low or "sonido" in low:
        res_vol = controlar_volumen_sistema(low)
        if res_vol:
            return res_vol

    # 5. Abrir aplicaciones
    apps = [
        (("google", "chrome", "navegador", "internet"), "https://google.com", "com.android.chrome"),
        (("whatsapp", "wasap"), "https://wa.me", "com.whatsapp"),
        (("youtube",), "https://youtube.com", "com.google.android.youtube"),
        (("instagram",), "https://instagram.com", "com.instagram.android"),
        (("tiktok", "tik tok"), "https://tiktok.com", "com.zhiliaoapp.musically"),
        (("facebook",), "https://facebook.com", "com.facebook.katana"),
        (("spotify", "música", "musica"), "https://spotify.com", "com.spotify.music"),
        (("cámara", "camara", "foto"), None, "com.android.camera"),
        (("galería", "galeria", "fotos"), None, "com.miui.gallery"),
    ]

    if any(v in low for v in ("abre", "abrir", "pon", "inicia", "entrar a", "entra en")):
        for palabras, url, pkg in apps:
            if any(p in low for p in palabras):
                ok = abrir_app_o_url(url, pkg)
                nombre_app = palabras[0].capitalize()
                if ok:
                    return f"Listo, ya te abrí {nombre_app}."
                return f"Intenté abrir {nombre_app}, pero no la encontré instalada en este teléfono."

    # 6. Batería
    if "batería" in low or "bateria" in low or "carga" in low:
        pct, cargando = nivel_bateria_telefono()
        extra = "y está cargando ahora mismo" if cargando else "sin cargador conectado"
        return f"Tu teléfono tiene {pct} por ciento de batería {extra}."

    # 7. Tasa BCV
    if any(p in low for p in ("bcv", "dólar", "dolar", "tasa", "bolívares", "bolivares")):
        tasa = obtener_tasa_bcv()
        m_num = re.search(r'(\d+(?:[.,]\d+)?)', low)
        if tasa > 0:
            if m_num:
                monto = float(m_num.group(1).replace(",", "."))
                if "bolívar" in low or "bolivar" in low or "bs" in low:
                    usd = monto / tasa
                    return f"Con el BCV a {tasa:.2f} bolívares, {monto:.2f} bolívares equivalen a {usd:.2f} dólares."
                else:
                    bs = monto * tasa
                    return f"A la tasa oficial del BCV de {tasa:.2f}, {monto:.2f} dólares son {bs:.2f} bolívares."
            return f"El dólar oficial del Banco Central de Venezuela está en {tasa:.2f} bolívares."
        return "No pude consultar la tasa del BCV en este momento, revisa si tienes conexión a internet."

    # 8. Búsquedas web
    m_buscar = re.search(r'(?:busca|buscar|investiga|qué es|que es|quién es|quien es)\s+(.+)', low)
    if m_buscar:
        consulta = m_buscar.group(1).replace("en google", "").replace("en internet", "").replace("en youtube", "").strip()
        if consulta:
            q = urllib.parse.quote(consulta)
            if "youtube" in low:
                abrir_app_o_url(f"https://youtube.com{q}")
                return f"Buscando {consulta} en YouTube."
            abrir_app_o_url(f"https://google.com{q}")
            return f"Ya te abrí la búsqueda sobre {consulta} en Google."

    return None
