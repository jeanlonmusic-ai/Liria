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

    class TTSUtteranceListener(PythonJavaClass):
        __javainterfaces__ = ['android/speech/tts/UtteranceProgressListener']
        __javacontext__ = 'app'

        def __init__(self, on_inicio, on_fin):
            super().__init__()
            self.on_inicio = on_inicio
            self.on_fin = on_fin

        @java_method('(Ljava/lang/String;)V')
        def onStart(self, utteranceId):
            if self.on_inicio:
                self.on_inicio()

        @java_method('(Ljava/lang/String;)V')
        def onDone(self, utteranceId):
            if self.on_fin:
                self.on_fin()

        @java_method('(Ljava/lang/String;)V')
        def onError(self, utteranceId):
            if self.on_fin:
                self.on_fin()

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
