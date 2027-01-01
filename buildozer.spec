[app]

title = Liria
package.name = liriaviva
package.domain = org.liria.humana

source.dir = .
# Comentado para incluir los archivos sin extension de voz_offline/espeak-ng-data
# source.include_exts = py,png,jpg,kv,json,xml,onnx,txt,data
source.exclude_dirs = tests, bin, .git, .github, __pycache__
source.include_patterns = voz_offline/*,voz_offline/**/*

version = 1.0.0

requirements = python3==3.11.9,kivy==2.3.0,pyjnius,android,requests,urllib3,certifi,charset-normalizer,idna

services = heyliria:servicio_hey_liria.py:foreground

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE,RECORD_AUDIO,MODIFY_AUDIO_SETTINGS,VIBRATE,WAKE_LOCK,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MICROPHONE,POST_NOTIFICATIONS,CALL_PHONE,SEND_SMS,QUERY_ALL_PACKAGES,com.android.alarm.permission.SET_ALARM

android.api = 34
android.minapi = 24
android.ndk = 25b
android.accept_sdk_license = True
android.archs = arm64-v8a

android.add_jars = libs_java/sherpa-onnx.jar
android.add_libs_arm64_v8a = libs_arm64/*.so

p4a.hook = p4a_hook.py
android.allow_backup = True

p4a.branch = release-2024.01.21

[buildozer]

log_level = 2
warn_on_root = 1
