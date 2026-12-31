# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import time
import struct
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
        AudioTrack = autoclass('android.media.AudioTrack')
        AudioFormat = autoclass('android.media.AudioFormat')
    except Exception as e:
        print(f"[VOZ_HUMANA] Error cargando Java: {e}")
        EN_ANDROID = False
else:
    def run_on_ui_thread(func):
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)
        return wrapper


def humanizar_texto_para_voz(texto):
    if not texto:
        return ""
    txt = str(texto)
    txt = re.sub(r'\[/?[a-zA-Z0-9=#_]+\]', '', txt)
    txt = re.sub(r'```[\s\(\S\)]*?```', '', txt)
    txt = re.sub(r'https?://\S+', 'enlace', txt)
    txt = re.sub(r'[*#_~>|•\-]+', ' ', txt)
    txt = re.sub(r'\bBCV\b', 'Banco Central de Venezuela', txt, flags=re.IGNORECASE)
    txt = re.sub(r'\bUSD\b', 'dólares', txt, flags=re.IGNORECASE)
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
        self.tts_neuronal = None
        self.track_activo = None
        self.listo = False
        self.inicializando = False
        self.hablando = False
        self.escuchando = False
        self.modo_manos_libres = True
        self.tono = 1.03
        self.velocidad = 0.98
        self.diagnostico = "Iniciando voz neuronal..."
        self.voces_es = []
        self.indice_voz = 0
        self.nombre_voz_activa = "Liria Neuronal Offline"
        self.ultima_frase_dicha = ""
        self.marca_fin_habla = 0.0
        self.cola = []
        self.cb_estado = None
        self.cb_usuario_hablo = None
        self.cb_nivel_voz = None
        self.recognizer = None
        self._timer_fin = None
        self._timer_oido = None
        self._cancelar_habla = False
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
            if self.listo:
                return True
            if self.inicializando:
                return True
            self.inicializando = True

        threading.Thread(target=self._iniciar_motor_neuronal_embebido, daemon=True).start()
        return True

    def _buscar_carpeta_voz(self):
        dir_script = os.path.dirname(os.path.abspath(__file__))
        candidatas = [
            os.path.join(dir_script, "voz_offline"),
            os.path.abspath("voz_offline"),
        ]
        try:
            from android.storage import app_storage_path
            candidatas.append(os.path.join(app_storage_path(), "app", "voz_offline"))
            candidatas.append(os.path.join(app_storage_path(), "voz_offline"))
        except Exception:
            pass
        for ruta in candidatas:
            if os.path.exists(os.path.join(ruta, "model.onnx")):
                return ruta
        return None

    def _iniciar_motor_neuronal_embebido(self):
        try:
            base = self._buscar_carpeta_voz()
            if not base:
                self.diagnostico = "Falta carpeta voz_offline/model.onnx en APK"
                self._crear_tts_ui()
                return

            modelo = os.path.join(base, "model.onnx")
            tokens = os.path.join(base, "tokens.txt")
            data_dir = os.path.join(base, "espeak-ng-data")

            if not os.path.exists(tokens) or not os.path.exists(data_dir):
                self.diagnostico = "Falta tokens.txt o espeak-ng-data"
                self._crear_tts_ui()
                return

            OfflineTtsConfig = autoclass('com.k2fsa.sherpa.onnx.OfflineTtsConfig')
            OfflineTtsModelConfig = autoclass('com.k2fsa.sherpa.onnx.OfflineTtsModelConfig')
            OfflineTtsVitsModelConfig = autoclass('com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig')
            OfflineTts = autoclass('com.k2fsa.sherpa.onnx.OfflineTts')

            vits = OfflineTtsVitsModelConfig(modelo, "", tokens, data_dir, 1.0, 0.667, 0.8)
            model_cfg = OfflineTtsModelConfig(vits, 2, False, "cpu")
            cfg = OfflineTtsConfig(model_cfg, "", 1, 0.15)

            try:
                self.tts_neuronal = OfflineTts(cfg)
            except Exception:
                self.tts_neuronal = OfflineTts(None, cfg)

            self.listo = True
            self.inicializando = False
            self.nombre_voz_activa = "Liria Neuronal Offline"
            self.diagnostico = "Voz Neuronal Offline Activa"

            if self.cola:
                pendientes = list(self.cola)
                self.cola.clear()
                for msg in pendientes:
                    self.decir(msg, False)
            elif self.modo_manos_libres:
                threading.Timer(0.6, self.abrir_oido).start()
        except Exception as e:
            self.tts_neuronal = None
            self.diagnostico = f"Fallback TTS ({str(e)[:45]})"
            self._crear_tts_ui()

    @run_on_ui_thread
    def _crear_tts_ui(self):
        try:
            actividad = PythonActivity.mActivity
            if actividad is None:
                self.inicializando = False
                return
            ctx = cast('android.content.Context', actividad)
            self._init_listener = TTSInitListener(self._on_tts_listo)
            self.tts = TextToSpeech(ctx, self._init_listener)
        except Exception as e:
            self.inicializando = False
            if not self.tts_neuronal:
                self.diagnostico = f"Error TTS: {e}"

    def _on_tts_listo(self, status):
        self.inicializando = False
        if self.tts_neuronal is not None:
            return
        if status == 0 and self.tts is not None:
            try:
                for args in [("es", "VE"), ("es", "US"), ("es", "MX"), ("es", "ES"), ("es",)]:
                    if self.tts.setLanguage(Locale(*args)) >= 0:
                        break
                else:
                    self.tts.setLanguage(Locale.getDefault())

                self._cargar_voces_neuronales()
                self.tts.setPitch(self.tono)
                self.tts.setSpeechRate(self.velocidad)
                self.listo = True
                if "Fallback" not in self.diagnostico and "Falta" not in self.diagnostico:
                    self.diagnostico = f"Voz Sistema: {self.nombre_voz_activa}"

                if self.cola:
                    pendientes = list(self.cola)
                    self.cola.clear()
                    for msg in pendientes:
                        self.decir(msg, False)
                elif self.modo_manos_libres:
                    threading.Timer(0.6, self.abrir_oido).start()
            except Exception as e:
                self.diagnostico = f"Error config: {e}"
        else:
            self.listo = False
            self.diagnostico = f"TTS status={status}"
    def _cargar_voces_neuronales(self):
        try:
            conjunto = self.tts.getVoices()
            if conjunto is None:
                return
            lista = []
            for v in conjunto.toArray():
                nombre = str(v.getName() or "")
                loc = str(v.getLocale().toString() or "").lower()
                if loc.startswith("es"):
                    puntaje = 0
                    low_n = nombre.lower()
                    if "ve" in loc:
                        puntaje += 60
                    if "network" in low_n or "neural" in low_n:
                        puntaje += 50
                    if any(k in low_n for k in ("sfb", "eef", "esf", "female", "mujer")):
                        puntaje += 25
                    if v.getQuality() >= 400:
                        puntaje += 20
                    lista.append((puntaje, nombre, v))
            lista.sort(key=lambda x: x[0], reverse=True)
            self.voces_es = [(nom, obj) for _, nom, obj in lista]
            if self.voces_es:
                self.indice_voz = 0
                nom, obj = self.voces_es[0]
                self.tts.setVoice(obj)
                self.nombre_voz_activa = nom
        except Exception:
            pass

    @run_on_ui_thread
    def cambiar_siguiente_voz(self):
        if not EN_ANDROID or self.tts is None or not self.voces_es:
            return self.nombre_voz_activa
        try:
            self.indice_voz = (self.indice_voz + 1) % len(self.voces_es)
            nom, obj = self.voces_es[self.indice_voz]
            self.tts.setVoice(obj)
            self.nombre_voz_activa = nom
            self.diagnostico = f"Voz ({self.indice_voz+1}/{len(self.voces_es)}): {nom}"
        except Exception:
            pass
        return self.nombre_voz_activa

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
        limpio = humanizar_texto_para_voz(texto)
        if not limpio:
            return False
        if not EN_ANDROID:
            return True

        self.cerrar_oido()
        self.subir_volumen_si_bajo()

        if self.tts_neuronal is not None:
            self._cancelar_habla = True
            threading.Thread(target=self._hablar_neuronal_hilo, args=(limpio,), daemon=True).start()
            return True

        if not self.listo or self.tts is None:
            if interrumpir:
                self.cola.clear()
            self.cola.append(limpio)
            self.iniciar()
            return True

        self._hablar_ui(limpio, interrumpir)
        return True
    def _hablar_neuronal_hilo(self, texto):
        try:
            self._cancelar_habla = False
            self.ultima_frase_dicha = texto.lower()
            self.hablando = True
            if self.cb_estado:
                self.cb_estado("hablando")

            oraciones = [o.strip() for o in re.split(r'(?<=[.!?])\s+', texto) if o.strip()]
            sr = int(self.tts_neuronal.sampleRate())

            for idx, frase in enumerate(oraciones):
                if self._cancelar_habla:
                    break
                audio = self.tts_neuronal.generate(frase, 0, float(self.velocidad))
                muestras = audio.getSamples()
                if not muestras:
                    continue
                pcm = bytearray()
                for s in muestras:
                    val = max(-32767, min(32767, int(s * 32767.0)))
                    pcm.extend(struct.pack('<h', val))

                buf_size = max(
                    AudioTrack.getMinBufferSize(sr, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT),
                    len(pcm)
                )
                track = AudioTrack(
                    AudioManager.STREAM_MUSIC,
                    sr,
                    AudioFormat.CHANNEL_OUT_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    buf_size,
                    AudioTrack.MODE_STATIC
                )
                self.track_activo = track
                track.write(bytes(pcm), 0, len(pcm))
                track.play()
                dur = len(muestras) / float(sr)
                time.sleep(dur + (0.28 if idx < len(oraciones) - 1 else 0.05))
                try:
                    track.stop()
                    track.release()
                except Exception:
                    pass
                self.track_activo = None
        except Exception as e:
            self.diagnostico = f"Error audio neuronal: {str(e)[:40]}"
            self._crear_tts_ui()
            self._hablar_ui(texto, True)
            return
        finally:
            self.hablando = False
            self.marca_fin_habla = time.time()
            if self.cb_estado:
                self.cb_estado("reposo")
            if self.modo_manos_libres and not self._cancelar_habla:
                threading.Timer(0.55, self.abrir_oido).start()

    @run_on_ui_thread
    def _hablar_ui(self, texto, interrumpir):
        try:
            if self.tts is None:
                return
            self.ultima_frase_dicha = texto.lower()
            modo = TextToSpeech.QUEUE_FLUSH if interrumpir else TextToSpeech.QUEUE_ADD
            mapa = HashMap()
            mapa.put(TextToSpeechEngine.KEY_PARAM_STREAM, str(AudioManager.STREAM_MUSIC))
            self.tts.speak(texto, modo, mapa)

            self.hablando = True
            if self.cb_estado:
                self.cb_estado("hablando")

            palabras = max(1, len(texto.split()))
            duracion = max(1.8, min(15.0, (palabras * 0.44) / max(0.6, self.velocidad)))

            if self._timer_fin:
                self._timer_fin.cancel()
            self._timer_fin = threading.Timer(duracion, self._finalizar_habla_programado)
            self._timer_fin.start()
        except Exception:
            self.hablando = False
            if self.modo_manos_libres:
                threading.Timer(0.7, self.abrir_oido).start()

    def _finalizar_habla_programado(self):
        self.hablando = False
        self.marca_fin_habla = time.time()
        if self.cb_estado:
            self.cb_estado("reposo")
        if self.modo_manos_libres:
            threading.Timer(0.65, self.abrir_oido).start()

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
        except Exception:
            pass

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

    def _es_eco_propio(self, texto_captado):
        if not self.ultima_frase_dicha:
            return False
        if (time.time() - self.marca_fin_habla) > 2.5:
            return False
        cap = texto_captado.lower().strip()
        if cap in self.ultima_frase_dicha or self.ultima_frase_dicha in cap:
            return True
        pal_cap = set(cap.split())
        pal_mia = set(self.ultima_frase_dicha.split())
        if len(pal_cap) >= 2 and len(pal_cap & pal_mia) / float(len(pal_cap)) >= 0.65:
            return True
        return False

    def _on_reconocido(self, texto):
        self.escuchando = False
        limpio = texto.strip()
        if not limpio or self._es_eco_propio(limpio):
            if self.modo_manos_libres and not self.hablando:
                threading.Timer(0.5, self.abrir_oido).start()
            return
        if self.cb_estado:
            self.cb_estado("pensando")
        if self.cb_usuario_hablo:
            self.cb_usuario_hablo(limpio)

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
            self._timer_oido = threading.Timer(0.65, self.abrir_oido)
            self._timer_oido.start()

    @run_on_ui_thread
    def silenciar_todo(self):
        self.modo_manos_libres = False
        self._cancelar_habla = True
        self.cola.clear()
        self.cerrar_oido()
        try:
            if self.track_activo is not None:
                self.track_activo.stop()
            if self.tts is not None:
                self.tts.stop()
        except Exception:
            pass

liria_voz = CerebroVocalLiria()
