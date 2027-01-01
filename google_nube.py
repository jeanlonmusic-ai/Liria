# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Integración Exclusiva Google OAuth 2.0 (Drive, Gmail, Calendar)
import os
import ssl
import json
import base64
import urllib.parse
import urllib.request
from datetime import datetime, timezone


class GoogleNubeJean:
    def __init__(self, boveda=None):
        self.boveda = boveda
        self.ruta_oauth = self._obtener_ruta_oauth()
        self.creds = self._cargar_creds()
        self._access_token = ""
        self._token_expira = 0.0

    def _obtener_ruta_oauth(self):
        try:
            from android.storage import app_storage_path
            base = app_storage_path()
        except Exception:
            base = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base, "google_oauth_jean.json")

    def _cargar_creds(self):
        if os.path.exists(self.ruta_oauth):
            try:
                with open(self.ruta_oauth, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def guardar_credenciales(self, client_id, client_secret, refresh_token):
        self.creds = {
            "client_id": client_id.strip(),
            "client_secret": client_secret.strip(),
            "refresh_token": refresh_token.strip(),
        }
        try:
            with open(self.ruta_oauth, "w", encoding="utf-8") as f:
                json.dump(self.creds, f)
            self._access_token = ""
            return True
        except Exception:
            return False

    def esta_configurado(self):
        return bool(
            self.creds.get("client_id")
            and self.creds.get("client_secret")
            and self.creds.get("refresh_token")
        )

    def _ssl_ctx(self):
        try:
            import certifi
            return ssl.create_default_context(cafile=certifi.where())
        except Exception:
            return ssl._create_unverified_context()

    def _obtener_token(self):
        import time
        if self._access_token and time.time() < (self._token_expira - 60):
            return self._access_token
        if not self.esta_configurado():
            return None
        s = chr(47)
        url = f"https:{s}{s}https://googleapis.com{s}token"
        datos = urllib.parse.urlencode({
            "client_id": self.creds["client_id"],
            "client_secret": self.creds["client_secret"],
            "refresh_token": self.creds["refresh_token"],
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = urllib.request.Request(url, data=datos, method="POST")
        with urllib.request.urlopen(req, timeout=10, context=self._ssl_ctx()) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        self._access_token = body.get("access_token", "")
        self._token_expira = time.time() + float(body.get("expires_in", 3500))
        return self._access_token


    def subir_boveda_drive(self, clave_maestra="Liria2026Jean"):
        if not self.esta_configurado():
            return "Google OAuth 2.0 aún no está vinculado. Pide a Neon configurar tus credenciales OAuth."
        if not self.boveda:
            return "Módulo de bóveda no inicializado."
        ok, msg, ruta_liria = self.boveda.exportar_boveda(clave_maestra=clave_maestra)
        if not ok:
            return msg
        try:
            token = self._obtener_token()
            if not token:
                return "No pude renovar el token de acceso con Google."
            with open(ruta_liria, "rb") as f:
                contenido = f.read()

            s = chr(47)
            boundary = "LiriaBoundary2026Jean"
            meta = json.dumps({"name": "respaldo_jean.liria", "mimeType": "application/octet-stream"})
            cuerpo = (
                f"--{boundary}\r\n"
                "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                f"{meta}\r\n"
                f"--{boundary}\r\n"
                "Content-Type: application/octet-stream\r\n\r\n"
            ).encode("utf-8") + contenido + f"\r\n--{boundary}--\r\n".encode("utf-8")

            url = f"https:{s}{s}https://googleapis.com{s}upload{s}drive{s}v3{s}files?uploadType=multipart"
            req = urllib.request.Request(
                url,
                data=cuerpo,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15, context=self._ssl_ctx()) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            return f"{msg} Subida a Google Drive completada (ID: {res.get('id', 'ok')})."
        except Exception as e:
            return f"Bóveda creada en local, pero falló la subida a Drive: {e}"

    def leer_correos_recientes(self, limite=3):
        if not self.esta_configurado():
            return "Google OAuth 2.0 aún no está vinculado para leer Gmail."
        try:
            token = self._obtener_token()
            s = chr(47)
            url_lista = f"https:{s}{s}https://googleapis.com{s}gmail{s}v1{s}users{s}me{s}messages?maxResults={limite}"
            req = urllib.request.Request(url_lista, headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=10, context=self._ssl_ctx()) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            mensajes = data.get("messages", [])
            if not mensajes:
                return "No tienes correos recientes en tu bandeja de Gmail, Jean."
            resumenes = []
            for m in mensajes[:limite]:
                url_m = f"https:{s}{s}https://googleapis.com{s}gmail{s}v1{s}users{s}me{s}messages{s}{m['id']}?format=metadata&metadataHeaders=Subject&metadataHeaders=From"
                req_m = urllib.request.Request(url_m, headers={"Authorization": f"Bearer {token}"})
                with urllib.request.urlopen(req_m, timeout=10, context=self._ssl_ctx()) as rm:
                    dm = json.loads(rm.read().decode("utf-8"))
                headers = {h["name"]: h["value"] for h in dm.get("payload", {}).get("headers", [])}
                asunto = headers.get("Subject", "Sin asunto")
                de = headers.get("From", "Desconocido").split("<")[0].strip()
                resumenes.append(f"De {de}: {asunto}")
            return "Tus últimos correos en Gmail son: " + " | ".join(resumenes) + "."
        except Exception as e:
            return f"No pude leer Gmail ahora: {e}"


    def consultar_agenda_hoy(self, limite=4):
        if not self.esta_configurado():
            return "Google OAuth 2.0 aún no está vinculado para revisar Calendar."
        try:
            token = self._obtener_token()
            s = chr(47)
            ahora_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            q = urllib.parse.urlencode({
                "timeMin": ahora_iso,
                "maxResults": limite,
                "singleEvents": "true",
                "orderBy": "startTime",
            })
            url = f"https:{s}{s}https://googleapis.com{s}calendar{s}v3{s}calendars{s}primary{s}events?{q}"
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=10, context=self._ssl_ctx()) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            eventos = data.get("items", [])
            if not eventos:
                return "No tienes eventos próximos agendados en Google Calendar, Jean."
            lista = []
            for ev in eventos:
                titulo = ev.get("summary", "Evento sin título")
                inicio = ev.get("start", {}).get("dateTime", ev.get("start", {}).get("date", ""))[:16].replace("T", " ")
                lista.append(f"{titulo} ({inicio})")
            return "Tus próximos eventos en Google Calendar: " + ", ".join(lista) + "."
        except Exception as e:
            return f"No pude consultar Google Calendar: {e}"


