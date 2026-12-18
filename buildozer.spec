[app]
title = Olivia: Спасаем котиков
package.name = oliviarescue
package.domain = org.babai
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,wav,ogg,mp3,txt
version = 1.0.0
requirements = python3,kivy
orientation = portrait
fullscreen = 1
# Разрешения не нужны: игра работает офлайн.
android.permissions =
android.api = 34
android.build_tools_version = 35.0.0
android.minapi = 23
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = False

[buildozer]
log_level = 2
warn_on_root = 1
