# -*- coding: utf-8 -*-
import os
import re
import json
import urllib.request
import urllib.parse
from kivy.utils import platform

EN_ANDROID = (platform == 'android')

if EN_ANDROID:
    try:
        from jnius import autoclass
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Context = autoclass('android.content.Context')
        Intent = autoclass('android.content.Intent')
        Uri = autoclass('android.net.Uri')
        AudioManager = autoclass('android.media.AudioManager')
        BatteryManager = autoclass('android.os.BatteryManager')
        IntentFilter = autoclass('android.content.IntentFilter')
    except Exception:
        EN_ANDROID = False

def abrir_app_o_url(url_o_esquema, paquete_android=None):
    if not EN_ANDROID:
        return False
    try:
        actividad = PythonActivity.mActivity
        if actividad is None:
            return False
        if paquete_android:
            pm = actividad.getPackageManager()
            intent = pm.getLaunchIntentForPackage(paquete_android)
            if intent is not None:
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                actividad.startActivity(intent)
                return True
        if url_o_esquema:
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(str(url_o_esquema)))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            actividad.startActivity(intent)
            return True
    except Exception:
        pass
    return False

def controlar_volumen_sistema(low):
    if not EN_ANDROID:
        return "Listo, volumen ajustado."
    try:
        actividad = PythonActivity.mActivity
        if actividad is None:
            return None
        audio_mgr = actividad.getSystemService(Context.AUDIO_SERVICE)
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
        "https://pydolarve.org"
    ]
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, dict):
                    if "promedio" in data and data["promedio"]:
                        return float(data["promedio"])
                    if "monitors" in data and isinstance(data["monitors"], dict):
                        usd = data["monitors"].get("usd", {})
                        if "price" in usd:
                            return float(usd["price"])
        except Exception:
            continue
    return 0.0

def nivel_bateria_telefono():
    if not EN_ANDROID:
        return 100, False
    try:
        actividad = PythonActivity.mActivity
        ifilter = IntentFilter(Intent.ACTION_BATTERY_CHANGED)
        bateria = actividad.registerReceiver(None, ifilter)
        nivel = bateria.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        escala = bateria.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        estado = bateria.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
        cargando = estado in (BatteryManager.BATTERY_STATUS_CHARGING, BatteryManager.BATTERY_STATUS_FULL)
        pct = int((nivel / float(escala)) * 100) if escala > 0 else 100
        return pct, cargando
    except Exception:
        return 100, False

def ejecutar_accion_telefono(texto):
    low = texto.lower().strip()

    if "volumen" in low or "sonido" in low:
        res_vol = controlar_volumen_sistema(low)
        if res_vol:
            return res_vol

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

    if "batería" in low or "bateria" in low or "carga" in low:
        pct, cargando = nivel_bateria_telefono()
        extra = "y está cargando ahora mismo" if cargando else "sin cargador conectado"
        return f"Tu teléfono tiene {pct} por ciento de batería {extra}."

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
