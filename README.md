# android-template

android-template is a starter for your own Android app made with OmniPython.
As it comes, it's OmniPython Apps: one [`p4a_app/main.py`](p4a_app/main.py)
that installs Home and every app from PyPI the first time it opens, updates
them each time after, and opens Home.

To put OmniPython Apps on a phone without building anything, install the APK
from the newest entry on the
[releases page](https://github.com/PyDevices/android-template/releases).
If you only want to run a script on a phone, use `android.py`, which installs a
prebuilt Runner
([how](https://github.com/PyDevices/omnipython/blob/main/docs/guides/run-on-android.md#staging-a-script-with-androidpy)).

On GitHub, press **Use this template**, or clone it, then run `main.py` on your
desktop before you build anything for Android:

```bash
git clone https://github.com/PyDevices/android-template my-app
cd my-app
./scripts/test_desktop.sh
```

```text
== main.py --plan: what a phone would install ==
{
  "others": [
    "requests",
...
== main.py: Home for 20 s ==
Home stayed open for 20 s
```

That makes a virtual environment, installs `omnipython-apps` from PyPI, prints
the packages a phone would install, and opens Home under Xvfb. The APK is one
more command, which needs the Android SDK, NDK and a JDK:

```bash
./build_android.sh -y
```

Prerequisites, installing on an emulator or phone, and how to make the app your
own are in the docs.

[Docs](https://github.com/PyDevices/android-template/blob/main/docs/index.md) · [Examples](https://gallery.omnipython.org/) · [Roadmap](ROADMAP.md)

Made by [PyDevices](https://pydevices.com).
