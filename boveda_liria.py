# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI | Bóveda Cifrada .liria
import os
import json
import hmac
import time
import base64
import hashlib
import sqlite3


class BovedaLiria:
    def __init__(self, cerebro=None):
        self.cerebro = cerebro
        self.base_dir = self._obtener_base_dir()

    def _obtener_base_dir(self):
        try:
            from android.storage import app_storage_path
            return app_storage_path()
        except Exception:
            return os.path.dirname(os.path.abspath(__file__))

    def _derivar_clave(self, clave_maestra, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            clave_maestra.encode("utf-8"),
            salt,
            100000,
            dklen=64,
        )

    def _cifrar_bytes(self, datos_raw, clave_maestra):
        salt = os.urandom(16)
        llave = self._derivar_clave(clave_maestra, salt)
        k_enc, k_mac = llave[:32], llave[32:]
        salida = bytearray(len(datos_raw))
        bloque = b""
        idx_bloque = 0
        for i, b in enumerate(datos_raw):
            if i % 32 == 0:
                bloque = hashlib.sha256(k_enc + idx_bloque.to_bytes(4, "big")).digest()
                idx_bloque += 1
            salida[i] = b ^ bloque[i % 32]
        cifrado = bytes(salida)
        firma = hmac.new(k_mac, salt + cifrado, hashlib.sha256).digest()
        paquete = {
            "formato": "LIRIA_VAULT_V1",
            "salt": base64.b64encode(salt).decode("ascii"),
            "hmac": base64.b64encode(firma).decode("ascii"),
            "payload": base64.b64encode(cifrado).decode("ascii"),
        }
        return json.dumps(paquete).encode("utf-8")

    def _descifrar_bytes(self, paquete_bytes, clave_maestra):
        paquete = json.loads(paquete_bytes.decode("utf-8"))
        if paquete.get("formato") != "LIRIA_VAULT_V1":
            raise ValueError("Formato .liria inválido")
        salt = base64.b64decode(paquete["salt"])
        firma_esp = base64.b64decode(paquete["hmac"])
        cifrado = base64.b64decode(paquete["payload"])
        llave = self._derivar_clave(clave_maestra, salt)
        k_enc, k_mac = llave[:32], llave[32:]
        firma_real = hmac.new(k_mac, salt + cifrado, hashlib.sha256).digest()
        if not hmac.compare_digest(firma_esp, firma_real):
            raise ValueError("Clave maestra incorrecta o archivo alterado")
        salida = bytearray(len(cifrado))
        bloque = b""
        idx_bloque = 0
        for i, b in enumerate(cifrado):
            if i % 32 == 0:
                bloque = hashlib.sha256(k_enc + idx_bloque.to_bytes(4, "big")).digest()
                idx_bloque += 1
            salida[i] = b ^ bloque[i % 32]
        return bytes(salida)


    def exportar_boveda(self, clave_maestra="Liria2026Jean"):
        if not self.cerebro:
            return False, "No hay núcleo de memoria conectado.", ""
        datos_export = {
            "version": "1.0",
            "creado_en": time.time(),
            "contactos": [],
            "recuerdos": [],
            "conocimiento": [],
        }
        try:
            with self.cerebro._conectar() as conn:
                cur = conn.cursor()
                cur.execute("SELECT nombre, telefono, etiqueta FROM contactos")
                datos_export["contactos"] = cur.fetchall()
                cur.execute("SELECT tipo, contenido, emocion, fecha FROM recuerdos ORDER BY id DESC LIMIT 300")
                datos_export["recuerdos"] = cur.fetchall()
                try:
                    cur.execute("SELECT tema, resumen, relevancia, actualizado FROM conocimiento_consolidado")
                    datos_export["conocimiento"] = cur.fetchall()
                except Exception:
                    pass

            crudo = json.dumps(datos_export, ensure_ascii=False).encode("utf-8")
            cifrado = self._cifrar_bytes(crudo, clave_maestra)
            ruta_salida = os.path.join(self.base_dir, "respaldo_jean.liria")
            with open(ruta_salida, "wb") as f:
                f.write(cifrado)
            return True, f"Bóveda cifrada creada ({len(datos_export['contactos'])} contactos, {len(datos_export['recuerdos'])} recuerdos).", ruta_salida
        except Exception as e:
            return False, f"Error exportando bóveda: {e}", ""

    def importar_boveda(self, ruta_archivo=None, clave_maestra="Liria2026Jean"):
        if ruta_archivo is None:
            ruta_archivo = os.path.join(self.base_dir, "respaldo_jean.liria")
        if not os.path.exists(ruta_archivo):
            return False, "No encontré ningún archivo respaldo_jean.liria para restaurar."
        try:
            with open(ruta_archivo, "rb") as f:
                cifrado = f.read()
            crudo = self._descifrar_bytes(cifrado, clave_maestra)
            datos = json.loads(crudo.decode("utf-8"))
            with self.cerebro._conectar() as conn:
                cur = conn.cursor()
                for nombre, tel, etiq in datos.get("contactos", []):
                    cur.execute("""
                        INSERT INTO contactos (nombre, telefono, etiqueta)
                        VALUES (?, ?, ?)
                        ON CONFLICT(nombre) DO UPDATE SET telefono=excluded.telefono, etiqueta=excluded.etiqueta
                    """, (nombre, tel, etiq))
                for tipo, cont, emo, fecha in reversed(datos.get("recuerdos", [])):
                    cur.execute(
                        "INSERT INTO recuerdos (tipo, contenido, emocion, fecha) VALUES (?, ?, ?, ?)",
                        (tipo, cont, emo, fecha)
                    )
                conn.commit()
            return True, f"Bóveda .liria restaurada: {len(datos.get('contactos', []))} contactos y {len(datos.get('recuerdos', []))} recuerdos."
        except Exception as e:
            return False, f"No pude abrir la bóveda .liria: {e}"


