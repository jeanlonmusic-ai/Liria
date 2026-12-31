# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os
import re
import queue
import threading


class VozHumana:
    def __init__(self):
        self.tts = None
        self.audio_track = None
        self.sample_rate = 22050
        self.hablando = False
        self._cancelar = False
        self._cola_oraciones = queue.Queue()
        self._cola_audio = queue.Queue(maxsize=4)
        self._inicializar_motor()
        self._iniciar_hilos()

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
                    ruta_onnx = os.path.join(raiz, onnx[0])
                    ruta_tokens = os.path.join(raiz, "tokens.txt")
                    ruta_espeak = os.path.join(raiz, "espeak-ng-data")
                    if os.path.exists(ruta_tokens):
                        return ruta_onnx, ruta_tokens, ruta_espeak
        return None, None, None

    def _inicializar_motor(self):
        try:
            from jnius import autoclass
            OfflineTtsConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsConfig")
            OfflineTtsModelConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsModelConfig")
            OfflineTtsVitsModelConfig = autoclass("com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig")
            OfflineTts = autoclass("com.k2fsa.sherpa.onnx.OfflineTts")

            modelo, tokens, espeak = self._buscar_modelo()
            if not modelo:
                return

            vits = OfflineTtsVitsModelConfig(
                model=modelo,
                lexicon="",
                tokens=tokens,
                dataDir=espeak if os.path.isdir(espeak) else ""
            )
            model_cfg = OfflineTtsModelConfig(vits=vits, numThreads=2, debug=False)
            cfg = OfflineTtsConfig(model=model_cfg)
            self.tts = OfflineTts(cfg)
            self.sample_rate = self.tts.getSampleRate()
        except Exception:
            self.tts = None

    def _iniciar_hilos(self):
        threading.Thread(target=self._hilo_sintesis, daemon=True).start()
        threading.Thread(target=self._hilo_reproduccion, daemon=True).start()


    def _dividir_oraciones(self, texto):
        partes = re.split(r"(?<=[.!?;:])\s+", texto.strip())
        return [p.strip() for p in partes if p.strip()]

    def hablar(self, texto, velocidad=1.0):
        if not texto or not texto.strip():
            return
        self.detener()
        self._cancelar = False
        oraciones = self._dividir_oraciones(texto)
        for oracion in oraciones:
            self._cola_oraciones.put((oracion, float(velocidad)))

    def detener(self):
        self._cancelar = True
        while not self._cola_oraciones.empty():
            try:
                self._cola_oraciones.get_nowait()
            except Exception:
                break
        while not self._cola_audio.empty():
            try:
                self._cola_audio.get_nowait()
            except Exception:
                break
        if self.audio_track is not None:
            try:
                self.audio_track.pause()
                self.audio_track.flush()
            except Exception:
                pass
        self.hablando = False

    def _hilo_sintesis(self):
        while True:
            oracion, velocidad = self._cola_oraciones.get()
            if self._cancelar or self.tts is None:
                continue
            try:
                audio_obj = self.tts.generate(oracion, sid=0, speed=velocidad)
                muestras = audio_obj.getSamples()
                if muestras and not self._cancelar:
                    self._cola_audio.put(muestras)
            except Exception:
                pass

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
                AudioManager.STREAM_MUSIC,
                self.sample_rate,
                canal,
                codif,
                max(min_buf, 4096),
                AudioTrack.MODE_STREAM
            )
            self.audio_track.play()
        except Exception:
            self.audio_track = None

        while True:
            muestras = self._cola_audio.get()
            if self._cancelar or self.audio_track is None:
                self.hablando = False
                continue
            try:
                self.hablando = True
                self.audio_track.write(muestras, 0, len(muestras), 0)
            except Exception:
                pass
            finally:
                if self._cola_audio.empty() and self._cola_oraciones.empty():
                    self.hablando = False


