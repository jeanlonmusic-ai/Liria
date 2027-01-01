# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import time
import struct
import threading
import numpy as np

try:
    from jnius import autoclass
    _ANDROID_AUDIO = True
except Exception:
    _ANDROID_AUDIO = False


class OidoAmbientalLiria:
    def __init__(self, sample_rate=16000):
        self.sample_rate = sample_rate
        self.activo = False
        self.pausado = False
        self.ultimo_evento = None
        self.historial_eventos = []
        self._cb_evento = None
        self._ultimo_aviso = {}
        self._hilo = None
        self._racha_musica = 0

    def iniciar(self, cb_evento=None):
        self._cb_evento = cb_evento
        if self.activo:
            return
        self.activo = True
        self._hilo = threading.Thread(target=self._bucle_escucha, daemon=True)
        self._hilo.start()

    def detener(self):
        self.activo = False

    def pausar(self, estado=True):
        self.pausado = bool(estado)

    def _registrar_evento(self, tipo, descripcion, intensidad):
        ahora = time.time()
        self.ultimo_evento = {
            "tipo": tipo,
            "descripcion": descripcion,
            "intensidad": round(float(intensidad), 2),
            "ts": ahora,
        }
        self.historial_eventos.append(self.ultimo_evento)
        if len(self.historial_eventos) > 40:
            self.historial_eventos.pop(0)

        ultimo_t = self._ultimo_aviso.get(tipo, 0.0)
        if self._cb_evento and (ahora - ultimo_t) >= 15.0:
            self._ultimo_aviso[tipo] = ahora
            try:
                self._cb_evento(tipo, descripcion)
            except Exception:
                pass

    def analizar_bloque(self, muestras_np):
        if muestras_np.size < 512:
            return None

        rms = float(np.sqrt(np.mean(muestras_np ** 2)))
        pico = float(np.max(np.abs(muestras_np)))
        if rms < 0.025 and pico < 0.18:
            self._racha_musica = max(0, self._racha_musica - 1)
            return None

        crest_factor = pico / (rms + 1e-6)

        ventana = muestras_np * np.hanning(muestras_np.size)
        espectro = np.abs(np.fft.rfft(ventana))
        freqs = np.fft.rfftfreq(muestras_np.size, d=1.0 / self.sample_rate)

        total_e = float(np.sum(espectro)) + 1e-6
        e_sub = float(np.sum(espectro[(freqs >= 40) & (freqs < 160)])) / total_e
        e_grave = float(np.sum(espectro[(freqs >= 50) & (freqs < 400)])) / total_e
        e_media = float(np.sum(espectro[(freqs >= 400) & (freqs < 2200)])) / total_e
        e_aguda = float(np.sum(espectro[(freqs >= 2200) & (freqs <= 6000)])) / total_e

        # Planitud espectral (baja = tonos armónicos/música; alta = ruido plano)
        esp_pos = espectro[(freqs >= 80) & (freqs <= 5000)] + 1e-9
        planitud = float(np.exp(np.mean(np.log(esp_pos))) / np.mean(esp_pos))

        # 1. Explosión / Fosforito / Cohete: pico súbito y muy alto
        if pico >= 0.65 and crest_factor >= 5.2 and (e_grave + e_media) >= 0.65:
            self._racha_musica = 0
            self._registrar_evento(
                "explosion",
                "Escuché una explosión de fosforito o pirotecnia afuera.",
                pico,
            )
            return "explosion"

        # 2. Ladrido de perro: energía concentrada en banda media con golpe seco
        if 0.22 <= pico < 0.75 and 3.0 <= crest_factor < 5.5 and e_media >= 0.58 and e_grave < 0.35:
            self._registrar_evento(
                "ladrido",
                "Hay un perro ladrando cerca.",
                pico,
            )
            return "ladrido"

        # 3. Música: bajos presentes + armonía tonal (planitud baja) sostenida varios bloques
        if rms >= 0.045 and 1.8 <= crest_factor <= 4.6 and planitud < 0.32 and e_sub >= 0.14 and e_media >= 0.22:
            self._racha_musica += 1
            if self._racha_musica >= 4:
                self._registrar_evento(
                    "musica",
                    "Se escucha música sonando en el ambiente.",
                    rms,
                )
                return "musica"
        else:
            self._racha_musica = max(0, self._racha_musica - 1)

        # 4. Carro / Motor o Corneta
        if rms >= 0.06 and crest_factor < 3.0:
            if e_grave >= 0.62 and planitud >= 0.32:
                self._registrar_evento(
                    "carro",
                    "Se escucha el motor de un carro pasando.",
                    rms,
                )
                return "carro"
            if e_aguda >= 0.55 and pico >= 0.25:
                self._registrar_evento(
                    "corneta",
                    "Escuché la corneta de un vehículo.",
                    pico,
                )
                return "corneta"

        return None
    def _bucle_escucha(self):
        if not _ANDROID_AUDIO:
            return
        recorder = None
        try:
            AudioRecord = autoclass("android.media.AudioRecord")
            AudioFormat = autoclass("android.media.AudioFormat")
            AudioSource = autoclass("android.media.MediaRecorder$AudioSource")
            ByteBuffer = autoclass("java.nio.ByteBuffer")

            canal = AudioFormat.CHANNEL_IN_MONO
            codif = AudioFormat.ENCODING_PCM_16BIT
            min_buf = AudioRecord.getMinBufferSize(self.sample_rate, canal, codif)
            buf_size = max(int(min_buf) * 2, 4096)

            recorder = AudioRecord(
                AudioSource.MIC,
                self.sample_rate,
                canal,
                codif,
                buf_size,
            )
            if recorder.getState() != AudioRecord.STATE_INITIALIZED:
                return

            recorder.startRecording()
            chunk_bytes = 4096
            buf = ByteBuffer.allocateDirect(chunk_bytes)

            while self.activo:
                if self.pausado:
                    time.sleep(0.25)
                    continue
                buf.clear()
                leidos = recorder.read(buf, chunk_bytes)
                if leidos and leidos > 0:
                    raw = bytearray(leidos)
                    buf.rewind()
                    for i in range(leidos):
                        raw[i] = buf.get() & 0xFF
                    n_muestras = leidos // 2
                    if n_muestras >= 512:
                        enteros = struct.unpack(f"<{n_muestras}h", bytes(raw[:n_muestras * 2]))
                        muestras_np = np.array(enteros, dtype=np.float32) / 32768.0
                        self.analizar_bloque(muestras_np)
                time.sleep(0.05)
        except Exception:
            pass
        finally:
            if recorder is not None:
                try:
                    recorder.stop()
                    recorder.release()
                except Exception:
                    pass

    def resumen_entorno(self):
        ahora = time.time()
        recientes = [e for e in self.historial_eventos if (ahora - e["ts"]) <= 60.0]
        if not recientes:
            return "El entorno está tranquilo ahora mismo, Jean. No detecto música, ladridos, carros ni fosforitos recientes."
        conteo = {}
        for ev in recientes:
            t = ev["tipo"]
            conteo[t] = conteo.get(t, 0) + 1
        partes = []
        if "musica" in conteo:
            partes.append("música sonando")
        if "explosion" in conteo:
            partes.append(f"{conteo['explosion']} explosión(es) de fosforitos")
        if "ladrido" in conteo:
            partes.append(f"{conteo['ladrido']} ladrido(s) de perro")
        if "carro" in conteo:
            partes.append(f"{conteo['carro']} paso(s) de carro")
        if "corneta" in conteo:
            partes.append(f"{conteo['corneta']} corneta(s)")
        return "En el último minuto detecté: " + ", ".join(partes) + "."


oido_ambiental = OidoAmbientalLiria()
