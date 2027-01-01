# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import math
import time
import threading
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Ellipse
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.slider import Slider
from kivy.uix.popup import Popup

from voz_humana import liria_voz
from mente_humana import mente_liria
from oido_ambiental import oido_ambiental

Window.clearcolor = (0.03, 0.04, 0.08, 1)

class AuraLiria(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.estado = "reposo"
        self.nivel_voz = 0.0
        self.fase = 0.0
        self.es_creador = True

        with self.canvas:
            self.c_halo_ext = Color(0.0, 0.85, 0.95, 0.14)
            self.halo_ext = Ellipse(pos=self.pos, size=(dp(220), dp(220)))

            self.c_halo_int = Color(0.45, 0.25, 0.95, 0.28)
            self.halo_int = Ellipse(pos=self.pos, size=(dp(160), dp(160)))

            self.c_nucleo = Color(0.0, 0.90, 1.0, 0.92)
            self.nucleo = Ellipse(pos=self.pos, size=(dp(110), dp(110)))

        self.bind(pos=self._redibujar, size=self._redibujar)
        Clock.schedule_interval(self._animar, 0.04)

    def _animar(self, dt):
        vel = 0.22 if self.estado in ("hablando", "escuchando") else 0.06
        self.fase = (self.fase + vel) % (2 * math.pi)
        self.nivel_voz *= 0.85
        self._redibujar()

    def _redibujar(self, *args):
        cx, cy = self.center_x, self.center_y
        onda = math.sin(self.fase)
        impulso = min(dp(35), max(0, self.nivel_voz * dp(2.2)))

        if self.estado == "escuchando":
            self.c_nucleo.rgba = (0.10, 0.92, 0.62, 0.95)
            self.c_halo_int.rgba = (0.10, 0.92, 0.62, 0.30)
        elif self.estado == "hablando":
            self.c_nucleo.rgba = (0.0, 0.88, 1.0, 0.98) if self.es_creador else (0.95, 0.68, 0.15, 0.98)
            self.c_halo_int.rgba = (0.55, 0.25, 0.98, 0.35)
        else:
            self.c_nucleo.rgba = (0.0, 0.78, 0.92, 0.85) if self.es_creador else (0.90, 0.62, 0.15, 0.85)
            self.c_halo_int.rgba = (0.40, 0.20, 0.85, 0.22)

        r_nuc = dp(52) + dp(4) * onda + impulso * 0.5
        r_int = dp(78) + dp(7) * onda + impulso * 0.8
        r_ext = dp(108) + dp(10) * onda + impulso * 1.1

        self.nucleo.pos = (cx - r_nuc, cy - r_nuc)
        self.nucleo.size = (r_nuc * 2, r_nuc * 2)
        self.halo_int.pos = (cx - r_int, cy - r_int)
        self.halo_int.size = (r_int * 2, r_int * 2)
        self.halo_ext.pos = (cx - r_ext, cy - r_ext)
        self.halo_ext.size = (r_ext * 2, r_ext * 2)
class LiriaHumanaApp(App):
    def build(self):
        self.title = "Liria"
        self.es_creador = True
        self.nombre_creador = "Jean"

        raiz = BoxLayout(orientation="vertical", padding=[dp(18), dp(24), dp(18), dp(14)], spacing=dp(10))

        barra_sup = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(42), spacing=dp(8))
        self.btn_modo = Button(
            text="Modo: Creador (Jean)",
            background_normal="",
            background_color=(0.10, 0.16, 0.28, 1),
            color=(0.0, 0.92, 1.0, 1),
            font_size=dp(13),
            bold=True
        )
        self.btn_modo.bind(on_release=self.alternar_modo_persona)

        btn_config = Button(
            text="Voz / Ajustes",
            size_hint_x=None,
            width=dp(110),
            background_normal="",
            background_color=(0.16, 0.12, 0.28, 1),
            color=(0.95, 0.97, 1.0, 1),
            font_size=dp(13)
        )
        btn_config.bind(on_release=self.abrir_ajustes_voz)

        barra_sup.add_widget(self.btn_modo)
        barra_sup.add_widget(btn_config)
        raiz.add_widget(barra_sup)

        self.aura = AuraLiria(size_hint=(1, 0.55))
        raiz.add_widget(self.aura)

        self.lbl_estado = Label(
            text="Escuchando...",
            font_size=dp(13),
            color=(0.45, 0.85, 0.75, 1),
            size_hint_y=None,
            height=dp(24)
        )
        raiz.add_widget(self.lbl_estado)

        self.lbl_voz_liria = Label(
            text="Hola Jean, ya estoy aquí contigo.",
            font_size=dp(17),
            color=(0.95, 0.97, 1.0, 1),
            halign="center",
            valign="middle",
            size_hint=(1, 0.25)
        )
        self.lbl_voz_liria.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - dp(16), None)))
        raiz.add_widget(self.lbl_voz_liria)

        fila_texto = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
        self.inp_texto = TextInput(
            hint_text="O escribe aquí si estás en silencio...",
            multiline=False,
            font_size=dp(14),
            foreground_color=(1, 1, 1, 1),
            background_color=(0.08, 0.11, 0.19, 1),
            cursor_color=(0.0, 0.9, 1.0, 1),
            padding=[dp(12), dp(12)]
        )
        self.inp_texto.bind(on_text_validate=self.enviar_desde_teclado)

        btn_hablar = Button(
            text="Enviar",
            size_hint_x=None,
            width=dp(78),
            background_normal="",
            background_color=(0.0, 0.82, 0.95, 1),
            color=(0.02, 0.05, 0.08, 1),
            bold=True
        )
        btn_hablar.bind(on_release=self.enviar_desde_teclado)

        fila_texto.add_widget(self.inp_texto)
        fila_texto.add_widget(btn_hablar)
        raiz.add_widget(fila_texto)

        lbl_copy = Label(
            text="© 2026 Jean — Liria AI",
            font_size=dp(11),
            color=(0.45, 0.52, 0.65, 1),
            size_hint_y=None,
            height=dp(18)
        )
        raiz.add_widget(lbl_copy)

        return raiz
    def on_start(self):
        self._controlar_servicio_segundo_plano(False)
        oido_ambiental.iniciar(
            cb_evento=lambda tipo, desc: Clock.schedule_once(lambda dt: self._notificar_entorno(tipo, desc), 0)
        )
        liria_voz.iniciar(
            cb_estado=lambda est: Clock.schedule_once(lambda dt: self._actualizar_estado_ui(est), 0),
            cb_usuario_hablo=lambda txt: Clock.schedule_once(lambda dt: self._procesar_entrada_humana(txt), 0),
            cb_nivel_voz=lambda rms: setattr(self.aura, "nivel_voz", max(0.0, rms))
        )
        Clock.schedule_once(lambda dt: self._responder_y_hablar("Hola Jean, ya estoy aquí contigo. Dime, ¿qué hacemos hoy?"), 1.0)

    def _notificar_entorno(self, tipo, desc):
        if not liria_voz.hablando and tipo == "explosion":
            self.lbl_estado.text = "Alerta acústica: fosforito detectado"

    def _actualizar_estado_ui(self, estado):
        self.aura.estado = estado
        oido_ambiental.pausar(estado in ("escuchando", "hablando"))
        textos = {
            "escuchando": "Te escucho...",
            "hablando": "Liria hablando...",
            "pensando": "Pensando...",
            "reposo": "En línea"
        }
        self.lbl_estado.text = textos.get(estado, "En línea")

    def alternar_modo_persona(self, *args):
        self.es_creador = not self.es_creador
        self.aura.es_creador = self.es_creador
        if self.es_creador:
            self.btn_modo.text = f"Modo: Creador ({self.nombre_creador})"
            self.btn_modo.color = (0.0, 0.92, 1.0, 1)
            self._responder_y_hablar(f"Listo {self.nombre_creador}, volvimos a nuestro espacio privado.")
        else:
            self.btn_modo.text = "Modo: Atención al Cliente"
            self.btn_modo.color = (0.98, 0.72, 0.20, 1)
            self._responder_y_hablar("Modo cliente activado. Hola, bienvenido, soy Liria. ¿En qué puedo ayudarte hoy?")

    def enviar_desde_teclado(self, *args):
        txt = self.inp_texto.text.strip()
        if txt:
            self.inp_texto.text = ""
            self._procesar_entrada_humana(txt)

    def _procesar_entrada_humana(self, texto):
        low = texto.lower()
        if any(p in low for p in ("silencio", "cállate", "callate", "detente")):
            liria_voz.silenciar_todo()
            self.lbl_voz_liria.text = "Me quedo en silencio. Toca Voz / Ajustes si quieres volver a hablar."
            self.lbl_estado.text = "Silenciada"
            return

        if "modo cliente" in low:
            if self.es_creador:
                self.alternar_modo_persona()
            return

        if any(p in low for p in ("soy jean", "modo creador", "soy tu creador")):
            if not self.es_creador:
                self.alternar_modo_persona()
            return

        threading.Thread(target=self._pensar_y_responder_hilo, args=(texto,), daemon=True).start()

    def _pensar_y_responder_hilo(self, texto):
        resp = mente_liria.responder(texto, es_creador=self.es_creador, nombre_creador=self.nombre_creador)
        Clock.schedule_once(lambda dt: self._responder_y_hablar(resp), 0)

    def _responder_y_hablar(self, respuesta):
        self.lbl_voz_liria.text = respuesta
        liria_voz.decir(respuesta, interrumpir=True)
    def abrir_ajustes_voz(self, *args):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(8))
        lbl_diag = Label(
            text=f"Estado: {liria_voz.diagnostico}",
            font_size=dp(12),
            color=(0.4, 0.9, 1.0, 1),
            size_hint_y=None,
            height=dp(26)
        )

        lbl_t = Label(text=f"Tono de voz: {liria_voz.tono:.2f}", size_hint_y=None, height=dp(22))
        sld_t = Slider(min=0.75, max=1.35, value=liria_voz.tono, size_hint_y=None, height=dp(32))
        sld_t.bind(value=lambda i, v: (setattr(lbl_t, "text", f"Tono de voz: {v:.2f}"), liria_voz.configurar_voz(tono=v)))

        lbl_v = Label(text=f"Velocidad: {liria_voz.velocidad:.2f}", size_hint_y=None, height=dp(22))
        sld_v = Slider(min=0.75, max=1.35, value=liria_voz.velocidad, size_hint_y=None, height=dp(32))
        sld_v.bind(value=lambda i, v: (setattr(lbl_v, "text", f"Velocidad: {v:.2f}"), liria_voz.configurar_voz(velocidad=v)))

        btn_cambiar_voz = Button(
            text="Cambiar Voz Humana HD",
            size_hint_y=None,
            height=dp(40),
            background_normal="",
            background_color=(0.42, 0.22, 0.78, 1),
            color=(1, 1, 1, 1)
        )

        def _rotar_voz(inst):
            liria_voz.cambiar_siguiente_voz()
            lbl_diag.text = f"Estado: {liria_voz.diagnostico}"
            liria_voz.decir("Hola Jean, prueba cómo suena mi voz ahora.")

        btn_cambiar_voz.bind(on_release=_rotar_voz)

        btn_manos = Button(
            text="Micrófono Continuo: ON" if liria_voz.modo_manos_libres else "Micrófono Continuo: OFF",
            size_hint_y=None,
            height=dp(40),
            background_normal="",
            background_color=(0.0, 0.75, 0.55, 1)
        )

        def _toggle_ml(inst):
            nuevo = not liria_voz.modo_manos_libres
            liria_voz.configurar_voz(manos_libres=nuevo)
            inst.text = "Micrófono Continuo: ON" if nuevo else "Micrófono Continuo: OFF"
            if nuevo:
                liria_voz.abrir_oido()

        btn_manos.bind(on_release=_toggle_ml)

        btn_probar = Button(
            text="Probar Voz Ahora",
            size_hint_y=None,
            height=dp(40),
            background_normal="",
            background_color=(0.0, 0.80, 0.95, 1),
            color=(0, 0, 0, 1)
        )

        def _probar_y_ver(inst):
            liria_voz.decir("Así suena mi voz con esta configuración, Jean.")
            Clock.schedule_once(lambda dt: setattr(lbl_diag, "text", f"Estado: {liria_voz.diagnostico}"), 0.4)

        btn_probar.bind(on_release=_probar_y_ver)

        box.add_widget(lbl_diag)
        box.add_widget(lbl_t)
        box.add_widget(sld_t)
        box.add_widget(lbl_v)
        box.add_widget(sld_v)
        box.add_widget(btn_cambiar_voz)
        box.add_widget(btn_manos)
        box.add_widget(btn_probar)

        Popup(title="Configurar a Liria — © 2026 Jean", content=box, size_hint=(0.90, 0.78)).open()
    def _controlar_servicio_segundo_plano(self, activar):
        try:
            from kivy.utils import platform
            if platform != 'android':
                return
            from android.permissions import request_permissions
            try:
                request_permissions(["android.permission.POST_NOTIFICATIONS", "android.permission.RECORD_AUDIO"])
            except Exception:
                pass
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            servicio = autoclass('org.liria.humana.liriaviva.ServiceHeyliria')
            actividad = PythonActivity.mActivity
            if actividad is None:
                return
            if activar:
                servicio.start(actividad, "", "Liria Activa", "Di 'Hey Liria' para hablar conmigo")
            else:
                servicio.stop(actividad)
        except Exception as e:
            print(f"[SERVICIO_HEY_LIRIA] {e}")

    def on_pause(self):
        liria_voz.cerrar_oido()
        oido_ambiental.pausar(True)
        self._controlar_servicio_segundo_plano(True)
        return True

    def on_resume(self):
        self._controlar_servicio_segundo_plano(False)
        if liria_voz.modo_manos_libres:
            Clock.schedule_once(lambda dt: liria_voz.abrir_oido(), 0.6)

if __name__ == "__main__":
    LiriaHumanaApp().run()
