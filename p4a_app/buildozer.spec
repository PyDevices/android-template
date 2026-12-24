[app]
title = PyDevices App
package.name = myapp
package.domain = org.pydevices
source.dir = .
source.include_exts = py,xml
source.main = main.py
# App icon and presplash
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/icon.png
version = 0.1.0
# Only what pip can't install on the phone: Python, SDL2 (libSDL2.so for
# main.py and omnipython-desktop), pip itself, pyjnius, and the packages PyPI has no Android wheel
# of: numpy, Pillow and freetype-py (ttfio, so Home's icons), with p4a's
# android module, which freetype-py finds its library through. main.py
# installs omnipython-apps and the rest from PyPI when the app opens.
# Add a package here to build it into the APK instead; main.py then leaves
# it alone.
requirements = python3,sdl2,setuptools,pip,pyjnius,android,numpy,Pillow,freetype-py
# Both aspects allowed in the manifest; AndroidSDLDisplay then locks to fixed
# LANDSCAPE or PORTRAIT from logical size (tilt does nothing).
orientation = portrait,landscape
fullscreen = 0
# API 34+: FOREGROUND_SERVICE_MEDIA_PLAYBACK + typed FGS required for audio.
android.api = 34
android.minapi = 24
# Phones/TVs: arm64-v8a. PC AVD (Pixel 9 x86_64): x86_64. The PyPI native
# wheels cover both; cibuildwheel has no armeabi_v7a.
android.archs = arm64-v8a,x86_64
# Prefer p4a.bootstrap (android.bootstrap is deprecated in newer buildozer).
p4a.bootstrap = sdl2
android.bootstrap = sdl2
# mediaPlayback FGS + notifications (Android 14+/17 AudioHardening).
android.permissions = INTERNET,FOREGROUND_SERVICE,FOREGROUND_SERVICE_MEDIA_PLAYBACK,POST_NOTIFICATIONS,WAKE_LOCK,RECORD_AUDIO,MODIFY_AUDIO_SETTINGS
# Keep-alive service so USAGE_MEDIA OpenSL is not silenced when hardened.
# main.py is the service too: started as one, it only waits.
services = mediaplayback:./main.py:foreground:foregroundServiceType=mediaPlayback
# Keep local SDK/NDK; do not re-run sdkmanager updates every build.
android.skip_update = True

# Why LEANBACK_LAUNCHER: Android TV / Fire OS launcher visibility (phone
# LAUNCHER filter remains from p4a defaults).
android.manifest.intent_filters = %(source.dir)s/intent_filters_tv.xml
# Why extra_manifest_xml: leanback + optional touchscreen uses-feature tags
# (android.features alone forces required=true).
android.extra_manifest_xml = %(source.dir)s/tv_features.xml

# pip from its PyPI wheel, for main.py's installs on the phone.
p4a.local_recipes = ../p4a_recipes
# Java beside p4a's: the MidiTap that receives a USB or Bluetooth MIDI device's
# notes for midiports.android.
android.add_src = ../p4a_java

[buildozer]
log_level = 2
warn_on_root = 0
