# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import re
import queue
import threading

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
        self._cola_oraciones = queue.Queue()
        self._cola_audio = queue.Queue(maxsize=6)
        self._cb_estado = None
        self._cb_usuario = None
        self._cb_nivel = None
        self._inicializar_sherpa()
        if self.tts is None:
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
        try:
            from jnius import autoclass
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
            self.sample_rate = self.tts.getSampleRate()
            self.diagnostico = "Sherpa-ONNX Neuronal Activo"
        except Exception as e:
            self.diagnostico = f"Sherpa fallo: {e}"

    def _inicializar_tts_android(self):
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            self.tts_android = TextToSpeech(PythonActivity.mActivity, None)
            self.tts_android.setLanguage(Locale("es", "MX"))
            self.diagnostico += " | Respaldo TTS Android listo"
        except Exception as e:
            self.diagnostico += f" | Sin TTS: {e}"

    def iniciar(self, cb_estado=None, cb_usuario_hablo=None, cb_nivel_voz=None):
        self._cb_estado = cb_estado
        self._cb_usuario = cb_usuario_hablo
        self._cb_nivel = cb_nivel_voz
        if self.modo_manos_libres:
            self.abrir_oido()

    def configurar_voz(self, tono=None, velocidad=None, manos_libres=None):
        if tono is not None:
            self.tono = float(tono)
        if velocidad is not None:
            self.velocidad = float(velocidad)
        if manos_libres is not None:
            self.modo_manos_libres = bool(manos_libres)

    def cambiar_siguiente_voz(self):
        if self.tts is not None:
            self.diagnostico = "Voz Neuronal Claude HD (es_MX)"
        else:
            self.diagnostico = "Voz Respaldo Sistema Android"

    def _iniciar_hilos_audio(self):
        threading.Thread(target=self._hilo_sintesis, daemon=True).start()
        threading.Thread(target=self._hilo_reproduccion, daemon=True).start()

    def decir(self, texto, interrumpir=True):
        if not texto or not texto.strip():
            return
        if interrumpir:
            self.detener_audio()
        self._cancelar = False
        if self.audio_track is not None:
            try:
                self.audio_track.play()
            except Exception:
                pass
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

    def _hilo_sintesis(self):
        while True:
            oracion = self._cola_oraciones.get()
            if self._cancelar:
                continue
            if self.tts is not None:
                try:
                    audio_obj = self.tts.generate(oracion, sid=0, speed=self.velocidad)
                    muestras = audio_obj.getSamples()
                    if muestras and not self._cancelar:
                        self._cola_audio.put(muestras)
                except Exception as e:
                    self.diagnostico = f"Error sintesis: {e}"
            elif self.tts_android is not None:
                try:
                    self.hablando = True
                    if self._cb_estado:
                        self._cb_estado("hablando")
                    self.tts_android.speak(oracion, 1, None, "liria_tts")
                except Exception as e:
                    self.diagnostico = f"Error TTS Android: {e}"
                finally:
                    self.hablando = False
                    if self._cb_estado:
                        self._cb_estado("escuchando" if self.modo_manos_libres else "reposo")

    def _hilo_reproduccion(self):
        try:
            from jnius import autoclass
            AudioTrack = autoclass("android.media.AudioTrack")
            AudioFormat = autoclass("android.media.AudioFormat")
            AudioManager = autoclass("android.media.AudioManager")
            canal = AudioFormat.CHANNEL_OUT_MONO
            codif = AudioFormat.ENCODING_PCM_FLOAT
            min_buf = AudioTrack.getMinBufferSize(self.sample_rate, canal, codif)
            self.audio_track = AudioTrack(
                AudioManager.STREAM_MUSIC, self.sample_rate, canal, codif,
                max(min_buf, 4096), AudioTrack.MODE_STREAM
            )
            self.audio_track.play()
        except Exception as e:
            self.diagnostico = f"Error AudioTrack: {e}"
            self.audio_track = None

        while True:
            muestras = self._cola_audio.get()
            if self._cancelar or self.audio_track is None:
                self.hablando = False
                continue
            try:
                self.hablando = True
                if self._cb_estado:
                    self._cb_estado("hablando")
                self.audio_track.play()
                self.audio_track.write(muestras, 0, len(muestras), 0)
            except Exception as e:
                self.diagnostico = f"Error write: {e}"
            finally:
                if self._cola_audio.empty() and self._cola_oraciones.empty():
                    self.hablando = False
                    if self._cb_estado:
                        self._cb_estado("escuchando" if self.modo_manos_libres else "reposo")

    def abrir_oido(self):
        if self._cb_estado and not self.hablando:
            self._cb_estado("escuchando")

    def cerrar_oido(self):
        if self._cb_estado:
            self._cb_estado("reposo")

liria_voz = MotorVozLiria()
