# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import re
import time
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

def _pausar_oido_ambiental(estado):
    try:
        from oido_ambiental import oido_ambiental
        oido_ambiental.pausar(estado)
    except Exception:
        pass

if _ANDROID_OK:
    class _EscuchaAndroid(PythonJavaClass):
        __javainterfaces__ = ["android/speech/RecognitionListener"]
        __javacontext__ = "app"

        def __init__(self, motor):
            super().__init__()
            self.motor = motor

        @java_method("(Landroid/os/Bundle;)V")
        def onReadyForSpeech(self, params):
            if not self.motor._escucha_habilitada or self.motor.hablando:
                return
            if self.motor._cb_estado:
                self.motor._cb_estado("escuchando")

        @java_method("()V")
        def onBeginningOfSpeech(self):
            pass

        @java_method("(F)V")
        def onRmsChanged(self, rmsdB):
            if not self.motor._escucha_habilitada or self.motor.hablando:
                return
            if self.motor._cb_nivel:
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
            _pausar_oido_ambiental(False)
            if self.motor._escucha_habilitada and self.motor.modo_manos_libres and not self.motor.hablando:
                self.motor._programar_oido(1.0)

        @java_method("(Landroid/os/Bundle;)V")
        def onResults(self, results):
            self.motor._oido_activo = False
            _pausar_oido_ambiental(False)
            if not self.motor._escucha_habilitada or self.motor.hablando or self.motor._oraciones_pendientes > 0:
                return
            try:
                SpeechRecognizer = autoclass("android.speech.SpeechRecognizer")
                lista = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                if lista and lista.size() > 0:
                    texto = str(lista.get(0)).strip()
                    if texto and not self.motor._es_eco_propio(texto):
                        self.motor._escucha_habilitada = False
                        if self.motor._cb_usuario:
                            self.motor._cb_usuario(texto)
                            return
            except Exception as e:
                self.motor.diagnostico = f"Error oido: {e}"
            if self.motor._escucha_habilitada and self.motor.modo_manos_libres and not self.motor.hablando:
                self.motor._programar_oido(0.85)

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
        self._escucha_habilitada = False
        self._oraciones_pendientes = 0
        self._lock_voz = threading.Lock()
        self._recognizer = None
        self._listener = None
        self._historial_dicho = []
        self._tiempo_fin_habla = 0.0
        self._segundos_pendientes = 0.0
        self._timer_oido = None
        self._timer_fin = None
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
        bases = []
        for ruta in (os.getcwd(), os.path.abspath("."), os.path.dirname(os.path.abspath(__file__))):
            if ruta and ruta not in bases:
                bases.append(ruta)
        try:
            from android.storage import app_storage_path
            p = app_storage_path()
            if p and p not in bases:
                bases.append(p)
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
        paso = "inicio"
        try:
            JClass = autoclass("java.lang.Class")
            JInt = autoclass("java.lang.Integer")
            JFloat = autoclass("java.lang.Float")
            JBool = autoclass("java.lang.Boolean")

            modelo, tokens, espeak = self._buscar_modelo()
            if not modelo:
                self.diagnostico = f"ONNX no hallado en {os.getcwd()}"
                return

            dir_espeak = str(espeak) if os.path.isdir(espeak) else ""

            try:
                VitsBuilder = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig$Builder")
                ModBuilder = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsModelConfig$Builder")
                TtsBuilder = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsConfig$Builder")
                OfflineTts = autoclass("com.k2fsa.sherpa.onnx.OfflineTts")

                paso = "BuilderVits"
                vb = VitsBuilder()
                vb.setModel(str(modelo))
                vb.setTokens(str(tokens))
                vb.setDataDir(dir_espeak)
                vits = vb.build()

                paso = "BuilderMod"
                mb = ModBuilder()
                mb.setVits(vits)
                mb.setNumThreads(2)
                mb.setDebug(False)
                model_cfg = mb.build()

                paso = "BuilderTts"
                tb = TtsBuilder()
                tb.setModel(model_cfg)
                tts_cfg = tb.build()

                paso = "OfflineTtsBuilder"
                try:
                    self.tts = OfflineTts(None, tts_cfg)
                except Exception:
                    self.tts = OfflineTts(tts_cfg)

                self.sample_rate = int(self.tts.getSampleRate())
                self.diagnostico = f"Sherpa-ONNX HD Activo ({self.sample_rate}Hz)"
                return
            except Exception as e_b:
                paso = f"NoBuilder:{str(e_b)[:25]}"

            def _instanciar_decl(nombre_cls, candidatos_args):
                cls = JClass.forName(nombre_cls)
                ctors = cls.getDeclaredConstructors()
                for args in candidatos_args:
                    for c in ctors:
                        pts = c.getParameterTypes()
                        if len(pts) == len(args):
                            try:
                                c.setAccessible(True)
                                return c.newInstance(args)
                            except Exception:
                                pass
                firmas = [",".join([p.getSimpleName() for p in c.getParameterTypes()]) for c in ctors]
                metodos = [m.getName() for m in cls.getDeclaredMethods()][:5]
                raise RuntimeError(f"C:{firmas} M:{metodos}")

            paso = "DeclVits"
            vits = _instanciar_decl("com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig", [
                [str(modelo), "", str(tokens), dir_espeak, JFloat(0.667), JFloat(0.8), JFloat(1.0)],
                [str(modelo), "", str(tokens), dir_espeak, "", JFloat(0.667), JFloat(0.8), JFloat(1.0)],
                [str(modelo), "", str(tokens), dir_espeak],
            ])

            paso = "DeclMod"
            model_cfg = _instanciar_decl("com.k2fsa.sherpa.onnx.OfflineTtsModelConfig", [
                [vits, JInt(2), JBool(False), "cpu"],
                [vits, JInt(2), JBool(False)],
            ])

            paso = "DeclTts"
            tts_cfg = _instanciar_decl("com.k2fsa.sherpa.onnx.OfflineTtsConfig", [
                [model_cfg, "", JInt(1), JFloat(0.0)],
                [model_cfg, "", JInt(1)],
                [model_cfg],
            ])

            paso = "DeclOfflineTts"
            self.tts = _instanciar_decl("com.k2fsa.sherpa.onnx.OfflineTts", [
                [None, tts_cfg],
                [tts_cfg],
            ])

            self.sample_rate = int(self.tts.getSampleRate())
            self.diagnostico = f"Sherpa-ONNX HD Activo ({self.sample_rate}Hz)"
        except Exception as e:
            self.tts = None
            self.diagnostico = f"[{paso}] {str(e)[:80]}"

    @run_on_ui_thread
    def _inicializar_tts_android(self):
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            self.tts_android = TextToSpeech(PythonActivity.mActivity, None)
            self.tts_android.setLanguage(Locale("es", "MX"))
        except Exception as e:
            self.diagnostico += f" | Sin TTS: {str(e)[:35]}"
    def iniciar(self, cb_estado=None, cb_usuario_hablo=None, cb_nivel_voz=None):
        self._cb_estado = cb_estado
        self._cb_usuario = cb_usuario_hablo
        self._cb_nivel = cb_nivel_voz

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

    def _registrar_dicho(self, texto):
        ahora = time.time()
        limpio = re.sub(r"[^a-z0-9áéíóúñ\s]", "", texto.lower()).strip()
        if limpio:
            self._historial_dicho.append((limpio, ahora))
        self._historial_dicho = [
            (t, ts) for (t, ts) in self._historial_dicho if (ahora - ts) <= 18.0
        ]

    def decir(self, texto, interrumpir=True):
        if not texto or not texto.strip():
            return
        self._escucha_habilitada = False
        self.cerrar_oido()
        _pausar_oido_ambiental(True)
        if interrumpir:
            self.detener_audio()
        self._cancelar = False
        self.hablando = True
        self._registrar_dicho(texto)
        if self._cb_estado:
            self._cb_estado("hablando")
        partes = [p.strip() for p in re.split(r"(?<=[.!?;:])\s+", texto.strip()) if p.strip()]
        with self._lock_voz:
            self._oraciones_pendientes += len(partes)
        for oracion in partes:
            self._cola_oraciones.put(oracion)

    def detener_audio(self):
        self._cancelar = True
        self._segundos_pendientes = 0.0
        with self._lock_voz:
            self._oraciones_pendientes = 0
        for t in (self._timer_fin, self._timer_oido):
            if t is not None:
                try:
                    t.cancel()
                except Exception:
                    pass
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
        self._escucha_habilitada = False
        self.detener_audio()
        self.cerrar_oido()
        _pausar_oido_ambiental(False)

    def _es_eco_propio(self, texto_oido):
        ahora = time.time()
        if not self._escucha_habilitada or self.hablando or self._oraciones_pendientes > 0:
            return True
        if (ahora - self._tiempo_fin_habla) < 1.8:
            return True
        a = re.sub(r"[^a-z0-9áéíóúñ\s]", "", texto_oido.lower()).strip()
        if not a:
            return True
        palabras_a = a.split()
        if len(palabras_a) >= 2 and len(set(palabras_a)) == 1:
            return True
        recientes = [t for (t, ts) in self._historial_dicho if (ahora - ts) <= 15.0]
        for b in recientes:
            if len(a) >= 3 and (a in b or b in a):
                return True
            set_a = set(palabras_a)
            set_b = set(b.split())
            if set_a and len(set_a & set_b) / float(len(set_a)) >= 0.45:
                return True
        return False
    def _programar_oido(self, retraso=1.8):
        if self._timer_oido is not None:
            try:
                self._timer_oido.cancel()
            except Exception:
                pass
        self._timer_oido = threading.Timer(retraso, self.abrir_oido)
        self._timer_oido.start()

    def _floats_a_pcm16(self, muestras):
        n = len(muestras)
        enteros = [max(-32768, min(32767, int(float(muestras[i]) * 32767.0))) for i in range(n)]
        return struct.pack(f"<{n}h", *enteros)

    @run_on_ui_thread
    def _speak_android_ui(self, oracion, modo_cola=1):
        if self.tts_android is not None:
            try:
                Locale = autoclass("java.util.Locale")
                HashMap = autoclass("java.util.HashMap")
                self.tts_android.setLanguage(Locale("es", "MX"))
                self.tts_android.setPitch(float(self.tono))
                self.tts_android.setSpeechRate(float(self.velocidad))
                params = HashMap()
                params.put("streamType", "3")
                self.tts_android.speak(str(oracion), int(modo_cola), params)
            except Exception as e:
                self.diagnostico = f"Err TTS: {str(e)[:60]}"

    def _programar_fin_habla(self, segundos):
        if self._timer_fin is not None:
            try:
                self._timer_fin.cancel()
            except Exception:
                pass
        self._timer_fin = threading.Timer(segundos, self._finalizar_habla_forzado)
        self._timer_fin.start()

    def _hablar_fallback_android(self, oracion):
        self._speak_android_ui(oracion, 1)
        self._segundos_pendientes += max(1.5, len(oracion) * 0.075)
        self._programar_fin_habla(self._segundos_pendientes)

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
                    self.diagnostico = f"Sherpa err: {str(e)[:50]}"
                    self._hablar_fallback_android(oracion)
            else:
                self._hablar_fallback_android(oracion)

    def _crear_audiotrack(self):
        AudioTrack = autoclass("android.media.AudioTrack")
        AudioFormat = autoclass("android.media.AudioFormat")
        AudioManager = autoclass("android.media.AudioManager")
        canal = AudioFormat.CHANNEL_OUT_MONO
        codif = AudioFormat.ENCODING_PCM_16BIT
        min_buf = AudioTrack.getMinBufferSize(int(self.sample_rate), canal, codif)
        track = AudioTrack(
            AudioManager.STREAM_MUSIC,
            int(self.sample_rate),
            canal,
            codif,
            max(int(min_buf) * 2, 16384),
            AudioTrack.MODE_STREAM
        )
        track.setVolume(1.0)
        return track

    def _hilo_reproduccion(self):
        ByteBuffer = autoclass("java.nio.ByteBuffer")
        try:
            self.audio_track = self._crear_audiotrack()
        except Exception as e:
            self.diagnostico = f"Err Track: {str(e)[:50]}"
            self.audio_track = None

        while True:
            pcm_bytes, oracion = self._cola_audio.get()
            if self._cancelar:
                self._finalizar_habla_forzado()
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

                silencio_cola = b"\x00" * int(self.sample_rate * 2 * 0.30)
                datos_completos = pcm_bytes + silencio_cola

                total = len(datos_completos)
                chunk_size = 4096
                offset = 0
                while offset < total and not self._cancelar:
                    pedazo = datos_completos[offset:offset + chunk_size]
                    tam = len(pedazo)
                    buf = ByteBuffer.allocateDirect(tam)
                    buf.put(bytearray(pedazo))
                    buf.flip()
                    escritos = self.audio_track.write(buf, tam, 0)
                    if escritos <= 0:
                        break
                    offset += escritos

                with self._lock_voz:
                    self._oraciones_pendientes = max(0, self._oraciones_pendientes - 1)
                    restantes = self._oraciones_pendientes

                if restantes == 0:
                    time.sleep(0.45)
                    try:
                        self.audio_track.pause()
                        self.audio_track.flush()
                    except Exception:
                        pass
                    self._finalizar_habla_forzado()

                self.diagnostico = "Sherpa-ONNX HD Activo"
            except Exception as e:
                self.diagnostico = f"FB: {str(e)[:55]}"
                self.audio_track = None
                self._hablar_fallback_android(oracion)

    def _finalizar_habla_forzado(self):
        with self._lock_voz:
            self._oraciones_pendientes = 0
        self.hablando = False
        self._segundos_pendientes = 0.0
        self._tiempo_fin_habla = time.time()
        _pausar_oido_ambiental(False)
        if self.modo_manos_libres:
            self._escucha_habilitada = True
            if self._cb_estado:
                self._cb_estado("escuchando")
            self._programar_oido(1.8)
        elif self._cb_estado:
            self._escucha_habilitada = False
            self._cb_estado("reposo")

    def abrir_oido(self):
        if self.hablando or self._oraciones_pendientes > 0 or not self.modo_manos_libres:
            return
        self._escucha_habilitada = True
        _pausar_oido_ambiental(True)
        if self._cb_estado:
            self._cb_estado("escuchando")
        if _ANDROID_OK:
            self._iniciar_reconocedor_ui()

    def cerrar_oido(self):
        self._escucha_habilitada = False
        self._oido_activo = False
        if self._timer_oido is not None:
            try:
                self._timer_oido.cancel()
            except Exception:
                pass
        if _ANDROID_OK:
            self._detener_reconocedor_ui()
        if self._cb_estado and not self.hablando:
            self._cb_estado("reposo")

    @run_on_ui_thread
    def _iniciar_reconocedor_ui(self):
        if not self._escucha_habilitada or self.hablando or self._oraciones_pendientes > 0 or self._oido_activo:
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
            try:
                from oido_offline import stt_offline
                stt_offline.configurar_intent_android(intent, RecognizerIntent)
            except Exception:
                intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
                intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "es-VE")
                intent.putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, True)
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
                self._recognizer.destroy()
                self._recognizer = None
        except Exception:
            self._recognizer = None

liria_voz = MotorVozLiria()
