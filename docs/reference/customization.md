# What to change, and where

Almost everything you customize for your APK lives under **`p4a_app/`**:

| Customize | Where |
|-----------|--------|
| What opens, and what's installed from PyPI | [`p4a_app/main.py`](../../p4a_app/main.py): `launch()` and `PACKAGES` |
| Title, package id, orientation, version, permissions, `requirements` | [`p4a_app/buildozer.spec`](../../p4a_app/buildozer.spec) |
| Icon / presplash | [`p4a_app/icon.png`](../../p4a_app/icon.png) (paths in the spec) |
| Display size, rotation, scale | The panel fills the screen less its system bars, at `OMNIPYTHON_SCALE` (2 by default). For a fixed size set `OMNIPYTHON_WIDTH` and `OMNIPYTHON_HEIGHT` in `os.environ` in `main.py` before anything draws; `OMNIPYTHON_ROTATION` turns it |

## Your own code

The template starts as one file, but nothing keeps it that way.

- **Your own modules and packages** go beside `main.py` in `p4a_app/`. They're
  built into the APK and import as usual. `source.include_exts` in
  `buildozer.spec` says which file types are packed; add yours to it, such as
  `png` or `json`.
- **More packages from PyPI**: add them to `PACKAGES` at the top of `main.py`.
  The app installs them, and what they need, at the first launch and updates
  them at every launch, as it does `omnipython-apps`. A package needs a wheel
  for Android on PyPI, or a pure-Python one.
- **A package built into the APK**: add it to `requirements` in
  `buildozer.spec`. python-for-android builds it, from its own recipe if it has
  one, and `main.py` then never installs it. That's the way for a package with
  no Android wheel, as numpy, Pillow and freetype-py are here. It updates only when you build again.
- **Your own program instead of Home**: change `launch()` in `main.py` to start
  it. Remove `omnipython-apps` from `PACKAGES` too if your program doesn't need
  the apps.

## `build_android.sh`

| Option or variable | Effect |
|---|---|
| `-y`, `--yes`, `--no-prompt` | Keep the current `title` in `buildozer.spec` instead of asking. A non-interactive stdin does the same. |
| `--title NAME` | Set the launcher title without asking. |
| `ALLOW_CLEAN=1` | Let a `clean` or `distclean` argument through. Without it the script refuses, so a build keeps its caches. |
| `VENV_DIR`, `REQUIREMENTS` | The host build virtual environment (default `.venv`) and its requirements file (default [`requirements-dev.txt`](../../requirements-dev.txt)). |
| `ANDROID_HOME`, `ANDROID_NDK_HOME`, `JAVA_HOME` | The SDK, NDK and JDK to build with. Unset values are detected. |
