# -*- coding: utf-8 -*-
import os
import re
import time
import threading

from jnius import autoclass, PythonJavaClass, java_method, cast
from android.runnable import run_on_ui_thread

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

from mente_humana import mente_liria

PALABRAS_ACTIVACION = (
    "hey liria", "ey liria", "oye liria", "hola liria",
    "hey libia", "oye libia", "hey lidia", "oye lidia",
    "hey siria", "oye siria", "liria"
)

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
        self.tts = None
        self.tts_listo = False
        self.hablando = False
        self.recognizer = None
        self.activo = True

    def iniciar(self):
        if self.servicio:
            try:
                self.servicio.setAutoRestartService(True)
            except Exception:
                pass
        self._iniciar_tts_ui()
        threading.Timer(1.5, self._abrir_oido_ui).start()

    @run_on_ui_thread
    def _iniciar_tts_ui(self):
        try:
            ctx = cast('android.content.Context', self.servicio)
            self._tts_listener = ServiceTTSListener(self._on_tts_ok)
            self.tts = TextToSpeech(ctx, self._tts_listener)
        except Exception:
            pass

    def _on_tts_ok(self, status):
        if status == 0 and self.tts is not None:
            try:
                for args in [("es", "US"), ("es", "MX"), ("es", "ES"), ("es", "VE"), ("es",)]:
                    if self.tts.setLanguage(Locale(*args)) >= 0:
                        break
                self.tts.setPitch(1.03)
                self.tts.setSpeechRate(0.98)
                self.tts_listo = True
            except Exception:
                pass

    @run_on_ui_thread
    def _hablar_ui(self, texto):
        if not self.tts_listo or self.tts is None:
            threading.Timer(0.6, self._abrir_oido_ui).start()
            return
        try:
            self.hablando = True
            mapa = HashMap()
            mapa.put(TextToSpeechEngine.KEY_PARAM_STREAM, str(AudioManager.STREAM_MUSIC))
            self.tts.speak(texto, TextToSpeech.QUEUE_FLUSH, mapa)
            dur = max(1.8, min(14.0, len(texto.split()) * 0.44))
            threading.Timer(dur, self._fin_habla).start()
        except Exception:
            self.hablando = False
            threading.Timer(0.6, self._abrir_oido_ui).start()

    def _fin_habla(self):
        self.hablando = False
        if self.activo:
            threading.Timer(0.6, self._abrir_oido_ui).start()

    @run_on_ui_thread
    def _abrir_oido_ui(self):
        if not self.activo or self.hablando or self.servicio is None:
            return
        try:
            ctx = cast('android.content.Context', self.servicio)
            if self.recognizer is not None:
                try:
                    self.recognizer.destroy()
                except Exception:
                    pass
            self.recognizer = SpeechRecognizer.createSpeechRecognizer(ctx)
            self._rec_listener = ServiceOidoListener(self._on_frase, self._on_error)
            self.recognizer.setRecognitionListener(self._rec_listener)

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, False)
            self.recognizer.startListening(intent)
        except Exception:
            threading.Timer(1.2, self._abrir_oido_ui).start()

    def _extraer_orden_hey_liria(self, frase):
        low = frase.lower().strip()
        for clave in PALABRAS_ACTIVACION:
            if clave in low:
                idx = low.find(clave)
                resto = frase[idx + len(clave):].strip(" ,.!?¿¡")
                return True, resto
        return False, ""

    def _on_frase(self, texto):
        activado, orden = self._extraer_orden_hey_liria(texto)
        if not activado:
            threading.Timer(0.4, self._abrir_oido_ui).start()
            return

        if not orden:
            self._hablar_ui("Dime Jean, aquí estoy escuchándote.")
            return

        if any(p in orden.lower() for p in ("abre tu ventana", "muéstrate", "muestrate", "ven")):
            self._traer_app_al_frente()
            self._hablar_ui("Aquí estoy contigo en pantalla, Jean.")
            return

        def _procesar():
            resp = mente_liria.responder(orden, es_creador=True, nombre_creador="Jean")
            self._hablar_ui(resp)

        threading.Thread(target=_procesar, daemon=True).start()

    def _traer_app_al_frente(self):
        try:
            pm = self.servicio.getPackageManager()
            intent = pm.getLaunchIntentForPackage(self.servicio.getPackageName())
            if intent:
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                self.servicio.startActivity(intent)
        except Exception:
            pass

    def _on_error(self, codigo):
        if self.activo and not self.hablando:
            threading.Timer(0.7, self._abrir_oido_ui).start()

if __name__ == '__main__':
    centinela = CentinelaHeyLiria()
    centinela.iniciar()
    while True:
        time.sleep(1.0)
