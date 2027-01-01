# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import re
import queue
import struct
import threading

try:
    from android.runnable import run_on_ui_thread
    from jnius import PythonJavaClass, java_method, autoclass
    _ANDROID_OK = True
except Exception:
    _ANDROID_OK = False
    def run_on_ui_thread(fn):
        return fn

if _ANDROID_OK:
    class _EscuchaAndroid(PythonJavaClass):
        __javainterfaces__ = ["android/speech/RecognitionListener"]
        __javacontext__ = "app"

        def __init__(self, motor):
            super().__init__()
            self.motor = motor

        @java_method("(Landroid/os/Bundle;)V")
        def onReadyForSpeech(self, params):
            if self.motor._cb_estado and not self.motor.hablando:
                self.motor._cb_estado("escuchando")

        @java_method("()V")
        def onBeginningOfSpeech(self):
            pass

        @java_method("(F)V")
        def onRmsChanged(self, rmsdB):
            if self.motor._cb_nivel and not self.motor.hablando:
                self.motor._cb_nivel(max(0.0, float(rmsdB)))

        @java_method("([B)V")
        def onBufferReceived(self, buffer):
            pass

        @java_method("()V")
        def onEndOfSpeech(self):
            pass

        @java_method("(I)V")
        def onError(self, error):
            self.motor._oido_activo = False
            if self.motor.modo_manos_libres and not self.motor.hablando:
                threading.Timer(0.7, self.motor.abrir_oido).start()

        @java_method("(Landroid/os/Bundle;)V")
        def onResults(self, results):
            self.motor._oido_activo = False
            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                lista = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                if lista and lista.size() > 0 and not self.motor.hablando:
                    texto = str(lista.get(0)).strip()
                    if texto and self.motor._cb_usuario:
                        self.motor._cb_usuario(texto)
                        return
            except Exception as e:
                self.motor.diagnostico = f"Error oido: {e}"
            if self.motor.modo_manos_libres and not self.motor.hablando:
                threading.Timer(0.4, self.motor.abrir_oido).start()

        @java_method("(Landroid/os/Bundle;)V")
        def onPartialResults(self, partialResults):
            pass

        @java_method("(ILandroid/os/Bundle;)V")
        def onEvent(self, eventType, params):
            pass

class MotorVozLiria:
    def __init__(self):
        self.tts = None
        self.tts_android = None
        self.audio_track = None
        self.sample_rate = 22050
        self.hablando = False
        self.tono = 1.0
        self.velocidad = 1.0
        self.modo_manos_libres = True
        self.diagnostico = "Iniciando motor neuronal..."
        self._cancelar = False
        self._oido_activo = False
        self._recognizer = None
        self._listener = None
        self._cola_oraciones = queue.Queue()
        self._cola_audio = queue.Queue(maxsize=8)
        self._cb_estado = None
        self._cb_usuario = None
        self._cb_nivel = None
        self._inicializar_sherpa()
        if _ANDROID_OK:
            self._inicializar_tts_android()
            self._iniciar_hilos_audio()

    def _buscar_modelo(self):
        bases = [os.path.dirname(os.path.abspath(__file__))]
        try:
            from android.storage import app_storage_path
            bases.insert(0, app_storage_path())
        except Exception:
            pass
        for base in bases:
            for raiz, _, archivos in os.walk(base):
                onnx = [f for f in archivos if f.endswith(".onnx")]
                if onnx:
                    r_onnx = os.path.join(raiz, onnx[0])
                    r_tok = os.path.join(raiz, "tokens.txt")
                    r_esp = os.path.join(raiz, "espeak-ng-data")
                    if os.path.exists(r_tok):
                        return r_onnx, r_tok, r_esp
        return None, None, None

    def _inicializar_sherpa(self):
        if not _ANDROID_OK:
            return
        try:
            OfflineTtsConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsConfig")
            OfflineTtsModelConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsModelConfig")
            OfflineTtsVitsModelConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig")
            OfflineTts = autoclass("com.k2fsa.sherpa.onnx.OfflineTts")

            modelo, tokens, espeak = self._buscar_modelo()
            if not modelo:
                self.diagnostico = "Modelo ONNX no hallado"
                return
            vits = OfflineTtsVitsModelConfig(
                model=modelo, lexicon="", tokens=tokens,
                dataDir=espeak if os.path.isdir(espeak) else ""
            )
            model_cfg = OfflineTtsModelConfig(vits=vits, numThreads=2, debug=False)
            self.tts = OfflineTts(OfflineTtsConfig(model=model_cfg))
            self.sample_rate = int(self.tts.getSampleRate())
            self.diagnostico = f"Sherpa-ONNX Activo ({self.sample_rate}Hz)"
        except Exception as e:
            self.tts = None
            self.diagnostico = f"Sherpa fallo: {e}"

    @run_on_ui_thread
    def _inicializar_tts_android(self):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            self.tts_android = TextToSpeech(PythonActivity.mActivity, None)
            self.tts_android.setLanguage(Locale("es", "MX"))
            self.diagnostico += " | TTS Android listo"
        except Exception as e:
            self.diagnostico += f" | Sin TTS: {e}"
    def iniciar(self, cb_estado=None, cb_usuario_hablo=None, cb_nivel_voz=None):
        self._cb_estado = cb_estado
        self._cb_usuario = cb_usuario_hablo
        self._cb_nivel = cb_nivel_voz
        if self.modo_manos_libres:
            threading.Timer(1.5, self.abrir_oido).start()

    def configurar_voz(self, tono=None, velocidad=None, manos_libres=None):
        if tono is not None:
            self.tono = float(tono)
        if velocidad is not None:
            self.velocidad = float(velocidad)
        if manos_libres is not None:
            self.modo_manos_libres = bool(manos_libres)

    def cambiar_siguiente_voz(self):
        if self.tts is not None:
            self.tts = None
            self.diagnostico = "Modo: Voz Sistema Android"
        else:
            self._inicializar_sherpa()

    def _iniciar_hilos_audio(self):
        threading.Thread(target=self._hilo_sintesis, daemon=True).start()
        threading.Thread(target=self._hilo_reproduccion, daemon=True).start()

    def decir(self, texto, interrumpir=True):
        if not texto or not texto.strip():
            return
        self.cerrar_oido()
        if interrumpir:
            self.detener_audio()
        self._cancelar = False
        self.hablando = True
        if self._cb_estado:
            self._cb_estado("hablando")
        partes = [p.strip() for p in re.split(r"(?<=[.!?;:])\s+", texto.strip()) if p.strip()]
        for oracion in partes:
            self._cola_oraciones.put(oracion)

    def detener_audio(self):
        self._cancelar = True
        for q in (self._cola_oraciones, self._cola_audio):
            while not q.empty():
                try:
                    q.get_nowait()
                except Exception:
                    break
        if self.audio_track is not None:
            try:
                self.audio_track.pause()
                self.audio_track.flush()
            except Exception:
                pass
        if self.tts_android is not None:
            try:
                self.tts_android.stop()
            except Exception:
                pass
        self.hablando = False

    def silenciar_todo(self):
        self.detener_audio()
        self.cerrar_oido()

    def _floats_a_pcm16(self, muestras):
        n = len(muestras)
        enteros = [max(-32768, min(32767, int(float(muestras[i]) * 32767.0))) for i in range(n)]
        return struct.pack(f"<{n}h", *enteros)

    @run_on_ui_thread
    def _speak_android_ui(self, oracion):
        if self.tts_android is not None:
            try:
                Locale = autoclass("java.util.Locale")
                Bundle = autoclass("android.os.Bundle")
                AudioManager = autoclass("android.media.AudioManager")
                self.tts_android.setLanguage(Locale("es", "MX"))
                self.tts_android.setPitch(float(self.tono))
                self.tts_android.setSpeechRate(float(self.velocidad))
                params = Bundle()
                params.putInt("streamType", AudioManager.STREAM_MUSIC)
                params.putFloat("volume", 1.0)
                self.tts_android.speak(str(oracion), 1, params, "liria_tts")
            except Exception as e:
                self.diagnostico = f"Error TTS UI: {e}"

    def _hablar_fallback_android(self, oracion):
        self._speak_android_ui(oracion)
        threading.Timer(max(1.3, len(oracion) * 0.07), self._finalizar_habla).start()

    def _hilo_sintesis(self):
        while True:
            oracion = self._cola_oraciones.get()
            if self._cancelar:
                continue
            if self.tts is not None:
                try:
                    audio_obj = self.tts.generate(oracion, sid=0, speed=float(self.velocidad))
                    muestras = audio_obj.getSamples()
                    if muestras and len(muestras) > 0 and not self._cancelar:
                        pcm_bytes = self._floats_a_pcm16(muestras)
                        self._cola_audio.put((pcm_bytes, oracion))
                    else:
                        self._hablar_fallback_android(oracion)
                except Exception as e:
                    self.diagnostico = f"Sherpa err: {e}"
                    self._hablar_fallback_android(oracion)
            else:
                self._hablar_fallback_android(oracion)

    def _crear_audiotrack(self):
        AudioTrack = autoclass("android.media.AudioTrack")
        AudioFormat = autoclass("android.media.AudioFormat")
        AudioAttributesBuilder = autoclass("android.media.AudioAttributes$Builder")
        AudioFormatBuilder = autoclass("android.media.AudioFormat$Builder")

        attrs = (
            AudioAttributesBuilder()
            .setUsage(1)
            .setContentType(2)
            .build()
        )
        fmt = (
            AudioFormatBuilder()
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setSampleRate(int(self.sample_rate))
            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
            .build()
        )
        min_buf = AudioTrack.getMinBufferSize(
            int(self.sample_rate),
            AudioFormat.CHANNEL_OUT_MONO,
            AudioFormat.ENCODING_PCM_16BIT
        )
        track = AudioTrack(
            attrs,
            fmt,
            max(int(min_buf) * 2, 8192),
            AudioTrack.MODE_STREAM,
            0
        )
        track.setVolume(1.0)
        return track

    def _hilo_reproduccion(self):
        ByteBuffer = autoclass("java.nio.ByteBuffer")
        try:
            self.audio_track = self._crear_audiotrack()
        except Exception as e:
            self.diagnostico = f"Error AudioTrack: {e}"
            self.audio_track = None

        while True:
            pcm_bytes, oracion = self._cola_audio.get()
            if self._cancelar:
                self._finalizar_habla()
                continue
            try:
                if self.audio_track is None:
                    self.audio_track = self._crear_audiotrack()
                self.hablando = True
                if self._cb_estado:
                    self._cb_estado("hablando")
                if self._cb_nivel:
                    self._cb_nivel(8.5)
                self.audio_track.play()
                buf = ByteBuffer.wrap(pcm_bytes)
                self.audio_track.write(buf, len(pcm_bytes), 0)
            except Exception as e:
                self.diagnostico = f"AudioTrack fallback: {e}"
                self._hablar_fallback_android(oracion)
                continue
            finally:
                if self._cola_audio.empty() and self._cola_oraciones.empty():
                    self._finalizar_habla()

    def _finalizar_habla(self):
        self.hablando = False
        if self.modo_manos_libres:
            if self._cb_estado:
                self._cb_estado("escuchando")
            threading.Timer(0.4, self.abrir_oido).start()
        elif self._cb_estado:
            self._cb_estado("reposo")

    def abrir_oido(self):
        if self.hablando or not self.modo_manos_libres:
            return
        if self._cb_estado:
            self._cb_estado("escuchando")
        if _ANDROID_OK:
            self._iniciar_reconocedor_ui()

    def cerrar_oido(self):
        self._oido_activo = False
        if _ANDROID_OK:
            self._detener_reconocedor_ui()
        if self._cb_estado and not self.hablando:
            self._cb_estado("reposo")

    @run_on_ui_thread
    def _iniciar_reconocedor_ui(self):
        if self.hablando or self._oido_activo:
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
            RecognizerIntent = autoclass("android.speech.RecognizerIntent")
            Intent = autoclass("android.content.Intent")

            ctx = PythonActivity.mActivity
            if ctx is None or not SpeechRecognizer.isRecognitionAvailable(ctx):
                return
            if self._recognizer is None:
                self._recognizer = SpeechRecognizer.createSpeechRecognizer(ctx)
                self._listener = _EscuchaAndroid(self)
                self._recognizer.setRecognitionListener(self._listener)

            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, False)
            self._oido_activo = True
            self._recognizer.startListening(intent)
        except Exception as e:
            self._oido_activo = False
            self.diagnostico = f"Error mic: {e}"

    @run_on_ui_thread
    def _detener_reconocedor_ui(self):
        try:
            if self._recognizer is not None:
                self._recognizer.stopListening()
                self._recognizer.cancel()
        except Exception:
            pass

liria_voz = MotorVozLiria()
