# -*- coding: utf-8 -*-
import os
import re
import time
import threading
from kivy.utils import platform

EN_ANDROID = (platform == 'android')

if EN_ANDROID:
    try:
        from jnius import autoclass, PythonJavaClass, java_method, cast
        from android.runnable import run_on_ui_thread
        from android.permissions import request_permissions, Permission

        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Context = autoclass('android.content.Context')
        Intent = autoclass('android.content.Intent')
        HashMap = autoclass('java.util.HashMap')
        TextToSpeech = autoclass('android.speech.tts.TextToSpeech')
        TextToSpeechEngine = autoclass('android.speech.tts.TextToSpeech$Engine')
        SpeechRecognizer = autoclass('android.speech.SpeechRecognizer')
        RecognizerIntent = autoclass('android.speech.RecognizerIntent')
        Locale = autoclass('java.util.Locale')
        AudioManager = autoclass('android.media.AudioManager')
    except Exception as e:
        print(f"[VOZ_HUMANA] Error cargando Java: {e}")
        EN_ANDROID = False
else:
    def run_on_ui_thread(func):
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)
        return wrapper

def limpiar_texto_natural(texto):
    if not texto:
        return ""
    txt = str(texto)
    txt = re.sub(r'\[/?[a-zA-Z0-9=#_]+\]', '', txt)
    txt = re.sub(r'```[\s\(\S\)]*?```', '', txt)
    txt = re.sub(r'https?://\S+', 'enlace', txt)
    txt = re.sub(r'[*#_~>|•\-]+', ' ', txt)
    txt = re.sub(r'\s+', ' ', txt).strip()
    return txt

if EN_ANDROID:
    class TTSInitListener(PythonJavaClass):
        __javainterfaces__ = ['android/speech/tts/TextToSpeech$OnInitListener']
        __javacontext__ = 'app'

        def __init__(self, callback):
            super().__init__()
            self.callback = callback

        @java_method('(I)V')
        def onInit(self, status):
            if self.callback:
                self.callback(status)

    class OidoContinuoListener(PythonJavaClass):
        __javainterfaces__ = ['android/speech/RecognitionListener']
        __javacontext__ = 'app'

        def __init__(self, on_texto, on_nivel, on_error_cb):
            super().__init__()
            self.on_texto = on_texto
            self.on_nivel = on_nivel
            self.on_error_cb = on_error_cb

        @java_method('(Landroid/os/Bundle;)V')
        def onResults(self, results):
            try:
                matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                if matches and matches.size() > 0 and self.on_texto:
                    self.on_texto(str(matches.get(0)))
                elif self.on_error_cb:
                    self.on_error_cb(0)
            except Exception:
                if self.on_error_cb:
                    self.on_error_cb(0)

        @java_method('(I)V')
        def onError(self, error):
            if self.on_error_cb:
                self.on_error_cb(error)

        @java_method('(F)V')
        def onRmsChanged(self, rmsdB):
            if self.on_nivel:
                self.on_nivel(float(rmsdB))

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
class CerebroVocalLiria:
    def __init__(self):
        self.tts = None
        self.listo = False
        self.inicializando = False
        self.hablando = False
        self.escuchando = False
        self.modo_manos_libres = True
        self.tono = 1.05
        self.velocidad = 1.0
        self.diagnostico = "Iniciando..."
        self.cola = []
        self.cb_estado = None
        self.cb_usuario_hablo = None
        self.cb_nivel_voz = None
        self.recognizer = None
        self._timer_fin = None
        self._timer_oido = None
        self._lock = threading.Lock()

    def solicitar_permisos(self):
        if not EN_ANDROID:
            return
        try:
            request_permissions([Permission.RECORD_AUDIO, Permission.MODIFY_AUDIO_SETTINGS])
        except Exception:
            pass

    def iniciar(self, cb_estado=None, cb_usuario_hablo=None, cb_nivel_voz=None):
        if cb_estado:
            self.cb_estado = cb_estado
        if cb_usuario_hablo:
            self.cb_usuario_hablo = cb_usuario_hablo
        if cb_nivel_voz:
            self.cb_nivel_voz = cb_nivel_voz

        if not EN_ANDROID:
            self.diagnostico = "No Android"
            return False
        self.solicitar_permisos()
        with self._lock:
            if self.listo and self.tts is not None:
                return True
            if self.inicializando:
                return True
            self.inicializando = True
            self.diagnostico = "Conectando TTS..."
        self._crear_tts_ui()
        return True

    @run_on_ui_thread
    def _crear_tts_ui(self):
        try:
            actividad = PythonActivity.mActivity
            if actividad is None:
                self.inicializando = False
                self.diagnostico = "mActivity None"
                return
            ctx = cast('android.content.Context', actividad)
            self._init_listener = TTSInitListener(self._on_tts_listo)
            self.tts = TextToSpeech(ctx, self._init_listener)
        except Exception as e:
            self.inicializando = False
            self.diagnostico = f"Error crear TTS: {e}"

    def _on_tts_listo(self, status):
        self.inicializando = False
        if status == 0 and self.tts is not None:
            try:
                motor = str(self.tts.getDefaultEngine() or "sin motor")
                idioma_ok = "default"
                for args in [("es", "US"), ("es", "MX"), ("es", "ES"), ("es", "VE"), ("es",)]:
                    if self.tts.setLanguage(Locale(*args)) >= 0:
                        idioma_ok = "-".join(args)
                        break
                else:
                    self.tts.setLanguage(Locale.getDefault())

                self.tts.setPitch(self.tono)
                self.tts.setSpeechRate(self.velocidad)
                self.listo = True
                self.diagnostico = f"TTS OK ({motor} | {idioma_ok})"

                if self.cola:
                    pendientes = list(self.cola)
                    self.cola.clear()
                    for msg in pendientes:
                        self._hablar_ui(msg, False)
                elif self.modo_manos_libres:
                    threading.Timer(0.5, self.abrir_oido).start()
            except Exception as e:
                self.diagnostico = f"Error config TTS: {e}"
        else:
            self.listo = False
            self.diagnostico = f"TTS fallo status={status}"
            if self.modo_manos_libres:
                threading.Timer(0.5, self.abrir_oido).start()

    def configurar_voz(self, tono=None, velocidad=None, manos_libres=None):
        if tono is not None:
            self.tono = max(0.75, min(1.35, float(tono)))
        if velocidad is not None:
            self.velocidad = max(0.75, min(1.35, float(velocidad)))
        if manos_libres is not None:
            self.modo_manos_libres = bool(manos_libres)
        if EN_ANDROID and self.tts is not None and self.listo:
            self._aplicar_parametros_ui()

    @run_on_ui_thread
    def _aplicar_parametros_ui(self):
        try:
            self.tts.setPitch(self.tono)
            self.tts.setSpeechRate(self.velocidad)
        except Exception:
            pass

    def subir_volumen_si_bajo(self):
        if not EN_ANDROID:
            return
        try:
            actividad = PythonActivity.mActivity
            audio_mgr = actividad.getSystemService(Context.AUDIO_SERVICE)
            if audio_mgr:
                vol = audio_mgr.getStreamVolume(AudioManager.STREAM_MUSIC)
                vmax = audio_mgr.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
                if vol < max(1, int(vmax * 0.5)) and vmax > 0:
                    audio_mgr.setStreamVolume(AudioManager.STREAM_MUSIC, max(1, int(vmax * 0.85)), 0)
        except Exception:
            pass

    def decir(self, texto, interrumpir=True):
        limpio = limpiar_texto_natural(texto)
        if not limpio:
            return False
        if not EN_ANDROID:
            return True

        self.cerrar_oido()
        self.subir_volumen_si_bajo()

        if not self.listo or self.tts is None:
            if interrumpir:
                self.cola.clear()
            self.cola.append(limpio)
            self.iniciar()
            return True

        self._hablar_ui(limpio, interrumpir)
        return True

    @run_on_ui_thread
    def _hablar_ui(self, texto, interrumpir):
        try:
            if self.tts is None:
                return
            modo = TextToSpeech.QUEUE_FLUSH if interrumpir else TextToSpeech.QUEUE_ADD
            mapa = HashMap()
            mapa.put(TextToSpeechEngine.KEY_PARAM_STREAM, str(AudioManager.STREAM_MUSIC))
            res = self.tts.speak(texto, modo, mapa)
            self.diagnostico = f"speak={res} | {self.diagnostico}"

            self.hablando = True
            if self.cb_estado:
                self.cb_estado("hablando")

            palabras = max(1, len(texto.split()))
            duracion = max(1.6, min(14.0, (palabras * 0.42) / max(0.6, self.velocidad)))

            if self._timer_fin:
                self._timer_fin.cancel()
            self._timer_fin = threading.Timer(duracion, self._finalizar_habla_programado)
            self._timer_fin.start()
        except Exception as e:
            self.diagnostico = f"Excepcion speak: {e}"
            self.hablando = False
            if self.modo_manos_libres:
                threading.Timer(0.5, self.abrir_oido).start()

    def _finalizar_habla_programado(self):
        self.hablando = False
        if self.cb_estado:
            self.cb_estado("reposo")
        if self.modo_manos_libres:
            self.abrir_oido()

    @run_on_ui_thread
    def abrir_oido(self):
        if not EN_ANDROID or self.hablando or not self.modo_manos_libres:
            return
        try:
            actividad = PythonActivity.mActivity
            if actividad is None:
                return
            ctx = cast('android.content.Context', actividad)
            if self.recognizer is not None:
                try:
                    self.recognizer.destroy()
                except Exception:
                    pass
            self.recognizer = SpeechRecognizer.createSpeechRecognizer(ctx)
            self._rec_listener = OidoContinuoListener(
                self._on_reconocido,
                self._on_nivel_audio,
                self._on_error_oido
            )
            self.recognizer.setRecognitionListener(self._rec_listener)

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, False)
            self.escuchando = True
            if self.cb_estado:
                self.cb_estado("escuchando")
            self.recognizer.startListening(intent)
        except Exception as e:
            self.diagnostico = f"Error oido: {e}"

    @run_on_ui_thread
    def cerrar_oido(self):
        self.escuchando = False
        try:
            if self.recognizer is not None:
                self.recognizer.stopListening()
                self.recognizer.destroy()
                self.recognizer = None
        except Exception:
            pass

    def _on_reconocido(self, texto):
        self.escuchando = False
        if self.cb_estado:
            self.cb_estado("pensando")
        if self.cb_usuario_hablo and texto.strip():
            self.cb_usuario_hablo(texto.strip())
        elif self.modo_manos_libres:
            threading.Timer(0.4, self.abrir_oido).start()

    def _on_nivel_audio(self, rms):
        if self.cb_nivel_voz:
            self.cb_nivel_voz(rms)

    def _on_error_oido(self, codigo):
        self.escuchando = False
        if self.cb_estado:
            self.cb_estado("reposo")
        if self.modo_manos_libres and not self.hablando:
            if self._timer_oido:
                self._timer_oido.cancel()
            self._timer_oido = threading.Timer(0.6, self.abrir_oido)
            self._timer_oido.start()

    @run_on_ui_thread
    def silenciar_todo(self):
        self.modo_manos_libres = False
        self.cola.clear()
        self.cerrar_oido()
        try:
            if self.tts is not None:
                self.tts.stop()
        except Exception:
            pass

liria_voz = CerebroVocalLiria()
