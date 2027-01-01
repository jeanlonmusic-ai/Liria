# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Todos los derechos reservados.
import os

try:
    from jnius import autoclass
    _ANDROID_STT = True
except Exception:
    _ANDROID_STT = False


class MotorSTTOffline:
    def __init__(self):
        self.recognizer_sherpa = None
        self.modo = "Android Offline-First"
        self._inicializar_sherpa_stt()

    def _buscar_modelo_stt(self):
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
            carpeta_stt = os.path.join(base, "voz_offline", "stt")
            if os.path.isdir(carpeta_stt):
                archivos = os.listdir(carpeta_stt)
                encoder = [f for f in archivos if "encoder" in f and f.endswith(".onnx")]
                decoder = [f for f in archivos if "decoder" in f and f.endswith(".onnx")]
                joiner = [f for f in archivos if "joiner" in f and f.endswith(".onnx")]
                tokens = os.path.join(carpeta_stt, "tokens.txt")
                if encoder and decoder and joiner and os.path.exists(tokens):
                    return (
                        os.path.join(carpeta_stt, encoder[0]),
                        os.path.join(carpeta_stt, decoder[0]),
                        os.path.join(carpeta_stt, joiner[0]),
                        tokens,
                    )
        return None, None, None, None

    def _inicializar_sherpa_stt(self):
        if not _ANDROID_STT:
            return
        enc, dec, joi, tok = self._buscar_modelo_stt()
        if not enc:
            self.modo = "Android STT Offline-First"
            return
        try:
            OnlineTransducerModelConfig = autoclass("com.k2fsa.sherpa.onnx.OnlineTransducerModelConfig")
            OnlineModelConfig = autoclass("com.k2fsa.sherpa.onnx.OnlineModelConfig")
            OnlineRecognizerConfig = autoclass("com.k2fsa.sherpa.onnx.OnlineRecognizerConfig")
            OnlineRecognizer = autoclass("com.k2fsa.sherpa.onnx.OnlineRecognizer")

            trans = OnlineTransducerModelConfig(encoder=enc, decoder=dec, joiner=joi)
            m_cfg = OnlineModelConfig(transducer=trans, tokens=tok, numThreads=2, debug=False)
            r_cfg = OnlineRecognizerConfig(modelConfig=m_cfg)
            self.recognizer_sherpa = OnlineRecognizer(r_cfg)
            self.modo = "Sherpa-ONNX STT 100% Offline"
        except Exception:
            self.recognizer_sherpa = None
            self.modo = "Android STT Offline-First"

    def configurar_intent_android(self, intent, RecognizerIntent):
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "es-VE")
        intent.putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, True)
        intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, False)
        try:
            intent.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, True)
        except Exception:
            intent.putExtra("android.speech.extra.PREFER_OFFLINE", True)
        return intent

    def estado_stt(self):
        return self.modo


stt_offline = MotorSTTOffline()

