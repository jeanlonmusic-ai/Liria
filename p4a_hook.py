# -*- coding: utf-8 -*-
# © 2026 Jean — Liria AI (jeanlonmusic-ai)
import os
import re
import glob

def before_apk_build(toolchain):
    patrones = [
        ".buildozer/android/platform/build-*/dists/*/src/main/AndroidManifest.xml",
        ".buildozer/android/platform/build-*/dists/*/AndroidManifest.xml",
    ]
    manifest_files = []
    for pat in patrones:
        manifest_files.extend(glob.glob(pat))

    bloque_queries = (
        "\n    <queries>\n"
        "        <intent>\n"
        '            <action android:name="android.intent.action.MAIN" />\n'
        '            <category android:name="android.intent.category.LAUNCHER" />\n'
        "        </intent>\n"
        "        <intent>\n"
        '            <action android:name="android.intent.action.TTS_SERVICE" />\n'
        "        </intent>\n"
        "        <intent>\n"
        '            <action android:name="android.speech.RecognitionService" />\n'
        "        </intent>\n"
        '        <package android:name="com.whatsapp" />\n'
        '        <package android:name="com.whatsapp.w4b" />\n'
        '        <package android:name="com.google.android.youtube" />\n'
        '        <package android:name="com.google.android.googlequicksearchbox" />\n'
        '        <package android:name="com.android.chrome" />\n'
        '        <package android:name="com.instagram.android" />\n'
        '        <package android:name="com.zhiliaoapp.musically" />\n'
        '        <package android:name="com.facebook.katana" />\n'
        '        <package android:name="com.spotify.music" />\n'
        "    </queries>\n"
    )

    filtro_assist = (
        "\n            <intent-filter>\n"
        '                <action android:name="android.intent.action.ASSIST" />\n'
        '                <category android:name="android.intent.category.DEFAULT" />\n'
        "            </intent-filter>\n"
        "            <intent-filter>\n"
        '                <action android:name="android.intent.action.VOICE_COMMAND" />\n'
        '                <category android:name="android.intent.category.DEFAULT" />\n'
        "            </intent-filter>\n"
    )

    for manifest_path in set(manifest_files):
        if not os.path.exists(manifest_path):
            continue
        with open(manifest_path, "r", encoding="utf-8") as f:
            xml = f.read()

        if "android.intent.category.LAUNCHER" not in xml and "<application" in xml:
            xml = xml.replace("<application", bloque_queries + "    <application", 1)

        if "android.intent.action.ASSIST" not in xml and "android.intent.action.MAIN" in xml:
            xml = xml.replace(
                '<category android:name="android.intent.category.LAUNCHER" />',
                '<category android:name="android.intent.category.LAUNCHER" />\n            </intent-filter>' + filtro_assist + '            <intent-filter>',
                1
            )

        if "ServiceHeyliria" in xml and "foregroundServiceType" not in xml:
            xml = re.sub(
                r'(<service[^>]*ServiceHeyliria[^>]*)>',
                r'\1 android:foregroundServiceType="microphone">',
                xml,
                count=1
            )

        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write(xml)
