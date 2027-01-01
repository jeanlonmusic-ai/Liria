# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import time
import threading

from jnius import autoclass, PythonJavaClass, java_method, cast

PythonService = autoclass('org.kivy.android.PythonService')
Context = autoclass('android.content.Context')
Intent = autoclass('android.content.Intent')
HashMap = autoclass('java.util.HashMap')
TextToSpeech = autoclass('android.speech.tts.TextToSpeech')
TextToSpeechEngine = autoclass('android.speech.tts.TextToSpeech$Engine')
SpeechRecognizer = autoclass('android.speech.SpeechRecognizer')
RecognizerIntent = autoclass('android.speech.RecognizerIntent')
Locale = autoclass('java.util.Locale')
AudioManager = autoclass('android.media.AudioManager')
Looper = autoclass('android.os.Looper')
Handler = autoclass('android.os.Handler')

from mente_humana import mente_liria

PALABRAS_ACTIVACION = (
    "hey liria", "ey liria", "oye liria", "hola liria",
    "hey libia", "oye libia", "hey lidia", "oye lidia",
    "hey siria", "oye siria", "a liria", "eliria",
    "hey lilian", "oye lilian", "liria"
)

def _log_srv(msg):
    try:
        from android.storage import app_storage_path
        ruta = os.path.join(app_storage_path(), "log_servicio.txt")
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except Exception:
        pass

class RunnablePy(PythonJavaClass):
    __javainterfaces__ = ['java/lang/Runnable']
    __javacontext__ = 'app'

    def __init__(self, func):
        super().__init__()
        self.func = func

    @java_method('()V')
    def run(self):
        try:
            self.func()
        except Exception as e:
            _log_srv(f"Error Runnable: {e}")

class ServiceTTSListener(PythonJavaClass):
    __javainterfaces__ = ['android/speech/tts/TextToSpeech$OnInitListener']
    __javacontext__ = 'app'

    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    @java_method('(I)V')
    def onInit(self, status):
        if self.cb:
            self.cb(status)
class ServiceOidoListener(PythonJavaClass):
    __javainterfaces__ = ['android/speech/RecognitionListener']
    __javacontext__ = 'app'

    def __init__(self, on_texto, on_err):
        super().__init__()
        self.on_texto = on_texto
        self.on_err = on_err

    @java_method('(Landroid/os/Bundle;)V')
    def onResults(self, results):
        try:
            matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
            if matches and matches.size() > 0 and self.on_texto:
                self.on_texto(str(matches.get(0)))
            elif self.on_err:
                self.on_err(0)
        except Exception:
            if self.on_err:
                self.on_err(0)

    @java_method('(I)V')
    def onError(self, error):
        if self.on_err:
            self.on_err(error)

    @java_method('(F)V')
    def onRmsChanged(self, rmsdB): pass
    @java_method('(Landroid/os/Bundle;)V')
    def onReadyForSpeech(self, params): pass
    @java_method('()V')
    def onBeginningOfSpeech(self): pass
    @java_method('([B)V')
    def onBufferReceived(self, buffer): pass
    @java_method('()V')
    def onEndOfSpeech(self): pass
    @java_method('(Landroid/os/Bundle;)V')
    def onPartialResults(self, partialResults): pass
    @java_method('(ILandroid/os/Bundle;)V')
    def onEvent(self, eventType, params): pass

class CentinelaHeyLiria:
    def __init__(self):
        self.servicio = PythonService.mService
        self.handler = Handler(Looper.getMainLooper())
        self._tareas_vivas = []
        self.tts = None
        self.tts_listo = False
        self.hablando = False
        self.recognizer = None
        self.activo = True

    def _en_hilo_principal(self, fn):
        r = RunnablePy(fn)
        self._tareas_vivas.append(r)
        if len(self._tareas_vivas) > 30:
            self._tareas_vivas = self._tareas_vivas[-15:]
        self.handler.post(r)

    def iniciar(self):
        _log_srv("Iniciando CentinelaHeyLiria...")
        if self.servicio:
            try:
                self.servicio.setAutoRestartService(True)
            except Exception as e:
                _log_srv(f"AutoRestart aviso: {e}")
        self._en_hilo_principal(self._iniciar_tts)
        threading.Timer(2.5, lambda: self._en_hilo_principal(self._abrir_oido)).start()

    def _iniciar_tts(self):
        try:
            ctx = cast('android.content.Context', self.servicio)
            self._tts_listener = ServiceTTSListener(self._on_tts_ok)
            self.tts = TextToSpeech(ctx, self._tts_listener)
        except Exception as e:
            _log_srv(f"Error TTS init: {e}")

    def _on_tts_ok(self, status):
        if status == 0 and self.tts is not None:
            try:
                for args in [("es", "VE"), ("es", "MX"), ("es", "ES"), ("es", "US"), ("es",)]:
                    if self.tts.setLanguage(Locale(*args)) >= 0:
                        break
                self.tts.setPitch(1.03)
                self.tts.setSpeechRate(0.98)
                self.tts_listo = True
                _log_srv("TTS listo en servicio.")
            except Exception as e:
                _log_srv(f"Error TTS config: {e}")
    def _hablar(self, texto):
        def _run():
            if not self.tts_listo or self.tts is None:
                threading.Timer(0.8, lambda: self._en_hilo_principal(self._abrir_oido)).start()
                return
            try:
                self.hablando = True
                mapa = HashMap()
                mapa.put(TextToSpeechEngine.KEY_PARAM_STREAM, str(AudioManager.STREAM_MUSIC))
                self.tts.speak(texto, TextToSpeech.QUEUE_FLUSH, mapa)
                dur = max(2.0, min(14.0, len(texto.split()) * 0.46))
                threading.Timer(dur, self._fin_habla).start()
            except Exception as e:
                _log_srv(f"Error speak: {e}")
                self.hablando = False
                threading.Timer(0.8, lambda: self._en_hilo_principal(self._abrir_oido)).start()
        self._en_hilo_principal(_run)

    def _fin_habla(self):
        self.hablando = False
        if self.activo:
            threading.Timer(1.2, lambda: self._en_hilo_principal(self._abrir_oido)).start()

    def _abrir_oido(self):
        if not self.activo or self.hablando or self.servicio is None:
            return
        try:
            ctx = cast('android.content.Context', self.servicio)
            if self.recognizer is not None:
                try:
                    self.recognizer.stopListening()
                    self.recognizer.cancel()
                    self.recognizer.destroy()
                except Exception:
                    pass
            self.recognizer = SpeechRecognizer.createSpeechRecognizer(ctx)
            self._rec_listener = ServiceOidoListener(self._on_frase, self._on_error)
            self.recognizer.setRecognitionListener(self._rec_listener)

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "es-VE")
            intent.putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, True)
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, False)
            self.recognizer.startListening(intent)
        except Exception as e:
            _log_srv(f"Error startListening: {e}")
            threading.Timer(1.8, lambda: self._en_hilo_principal(self._abrir_oido)).start()

    def _extraer_orden_hey_liria(self, frase):
        low = frase.lower().strip()
        for clave in PALABRAS_ACTIVACION:
            if clave in low:
                idx = low.find(clave)
                resto = frase[idx + len(clave):].strip(" ,.!?¿¡")
                return True, resto
        return False, ""

    def _on_frase(self, texto):
        _log_srv(f"Escuchado: {texto}")
        activado, orden = self._extraer_orden_hey_liria(texto)
        if not activado:
            threading.Timer(0.5, lambda: self._en_hilo_principal(self._abrir_oido)).start()
            return

        if not orden:
            self._traer_app_al_frente()
            self._hablar("Dime Jean, aquí estoy contigo.")
            return

        if any(p in orden.lower() for p in ("abre tu ventana", "muéstrate", "muestrate", "ven", "abre")):
            self._traer_app_al_frente()

        def _procesar():
            resp = mente_liria.responder(orden, es_creador=True, nombre_creador="Jean")
            self._hablar(resp)

        threading.Thread(target=_procesar, daemon=True).start()

    def _traer_app_al_frente(self):
        try:
            pm = self.servicio.getPackageManager()
            intent = pm.getLaunchIntentForPackage(self.servicio.getPackageName())
            if intent:
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                self.servicio.startActivity(intent)
        except Exception as e:
            _log_srv(f"Error traer al frente: {e}")

    def _on_error(self, codigo):
        if codigo not in (6, 7):
            _log_srv(f"SpeechRecognizer error code: {codigo}")
        if self.activo and not self.hablando:
            espera = 2.0 if codigo in (5, 8) else 0.9
            threading.Timer(espera, lambda: self._en_hilo_principal(self._abrir_oido)).start()

if __name__ == '__main__':
    centinela = CentinelaHeyLiria()
    centinela.iniciar()
    while True:
        time.sleep(1.0)
