# How android-template builds an APK

The APK carries only what pip can't install on a phone: CPython, SDL2,
pip, pyjnius, and numpy, Pillow and freetype-py, which have no Android wheel
on PyPI. python-for-android builds them with its SDL2 bootstrap.
Everything else comes from PyPI when the app opens, so the same APK keeps
running the newest apps without a rebuild.

```text
p4a_app/main.py + buildozer.spec
             |
      build_android.sh
             |
 Buildozer / python-for-android
             |-- CPython, SDL2, pip, pyjnius,
             |   numpy, Pillow, freetype-py
             v
            APK  ---- first launch ---->  PyPI: omnipython-apps
                                          and what it needs
```

## What happens when the app opens

[`p4a_app/main.py`](../../p4a_app/main.py) asks PyPI for the newest release of
each package `omnipython-apps` needs that has a wheel for the phone,
development releases included, the same set
[apps.omnipython.org/pyodide](https://apps.omnipython.org/pyodide/) installs
in a browser. It picks the versions of the `omnipython` packages itself, and
lets pip pick the rest, such as `requests`.

If the set differs from what's installed, it installs the display packages
first, draws a line per package while pip installs the rest, then opens Home.
Each install goes into a folder of its own under the app's storage, and
becomes the one in use only when it's complete, so an install cut off half way
leaves the last one working. The packages can be newer than the APK, so if the
progress lines can't be drawn with them, the install finishes without the
lines. With no network, the app opens what it has; the
very first launch waits for one, and says so.

Two packages the apps can use have no Android wheel and no python-for-android
build here, so the app leaves them out: scipy, so Wake says it can't run, and
zeroconf, so media links find each other by SSDP rather than mDNS.

## The one file

`main.py` is also the `mediaplayback` foreground service that `buildozer.spec`
declares. Android 14 and later let the app play media only while one runs, so
when Android starts the file as that service, it only waits. On an Android TV
it sets a landscape 1280x720 screen before anything draws.

The template has no `boot.py`, stdio sidecar or REPL: that's the
[android-runner](https://github.com/PyDevices/android-runner) repository,
which builds the Runner APK that `android.py` stages scripts onto.

## The build

[`build_android.sh`](../../build_android.sh) creates a host virtual
environment, finds the Android SDK, NDK and JDK, and runs Buildozer. It keeps
Buildozer's caches between builds and refuses `clean` or `distclean` unless
`ALLOW_CLEAN=1` says a cold rebuild is wanted. The APK lands in
`p4a_app/bin/`. [Build an APK](../guides/build-an-apk.md) has the commands.
