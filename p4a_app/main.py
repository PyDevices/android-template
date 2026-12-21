# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Open Home and every OmniPython app on Android, installed from PyPI.

The first launch installs ``omnipython-apps`` and everything it needs from
PyPI into the app's own storage, with a line on the screen for each package.
Every later launch asks PyPI whether anything has a newer release, installs
what does, then opens Home. With no network it opens what it already has.

This file is the whole app to start with, and you can grow it: put your own
modules and packages beside it, add PyPI projects to `PACKAGES`, or change
`launch` to start your own program instead of Home.

On a computer, ``python main.py`` skips the install and opens Home from the
packages already installed, and ``python main.py --plan`` prints what a phone
would install, without installing anything.
"""

import ctypes
import importlib
import json
import os
import shutil
import sys
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor

#: What the app installs from PyPI, with everything each one needs.
PACKAGES = ("omnipython-apps",)

#: Projects PyPI has no Android wheel for. The app leaves them out, and the
#: features that need them say they're missing.
LEFT_OUT = {"scipy", "zeroconf"}

#: Projects buildozer.spec's ``requirements`` builds into the APK. On a phone
#: the app asks Python which those are; ``--plan`` on a computer uses this.
IN_APK = {"numpy", "pillow", "freetype-py", "pip", "setuptools", "pyjnius", "android"}

#: The projects the app picks versions for itself, from their names: the
#: newest release that has a wheel for the phone, development releases too.
#: pip picks the rest, with what they need.
OURS = ("omnipython",)

#: What draws the progress screen, installed before everything else.
DISPLAY = ("omnipython", "omnipython-desktop", "omnipython-pygraphics")

PYPI = "https://pypi.org/pypi/%s/json"
PYPI_VERSION = "https://pypi.org/pypi/%s/%s/json"
MANIFEST = "installed.json"


def service():
    """Keep the ``mediaplayback`` foreground service alive.

    buildozer.spec runs this file as that service too. Android 14 and later
    lets the app play media only while it has one, so the service just waits.
    """
    while True:
        time.sleep(3600)


# -- what to install -----------------------------------------------------------


def _packaging():
    # pip carries its own copy of packaging; the APK has pip, not packaging.
    from pip._vendor.packaging import requirements, specifiers, tags, utils, version

    return requirements, specifiers, tags, utils, version


def android_tags(arch="arm64_v8a", api=34):
    """The wheel tags an Android phone of *arch* and *api* level takes, for ``--plan``."""
    _, _, tags, _, _ = _packaging()
    platforms = ["android_%d_%s" % (level, arch) for level in range(api, 20, -1)]
    return list(tags.cpython_tags((3, 14), platforms=platforms)) + list(
        tags.compatible_tags((3, 14), platforms=platforms)
    )


def built_in():
    """The projects already in the APK, which never need installing."""
    import importlib.metadata

    _, _, _, utils, _ = _packaging()
    return {utils.canonicalize_name(d.metadata["Name"]) for d in importlib.metadata.distributions()}


class Index:
    """PyPI's JSON API, with each answer fetched once, several at a time."""

    def __init__(self):
        self.answers = {}
        self.context = None
        try:
            import ssl

            from pip._vendor import certifi

            # Python on Android can't find the phone's certificates; pip's bundle has them.
            self.context = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            pass

    def get(self, url):
        if url not in self.answers:
            with urllib.request.urlopen(url, timeout=20, context=self.context) as r:
                self.answers[url] = json.load(r)
        return self.answers[url]

    def fetch(self, urls):
        """Fetch *urls* at once, so each step of `resolve` waits for one round trip."""
        urls = [u for u in set(urls) if u not in self.answers]
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(self.get, urls))


class NoWheel(Exception):
    """A project the install needs has no release with a wheel for this phone."""


def resolve(index, wanted, tags, have, known=None):
    """What to install: ({project: version}, [requirement]).

    The first part is `OURS`: *wanted* and what it needs, newest first. The
    second is everything else they need, for pip to resolve. Projects in
    *have* (the APK's own) and in `LEFT_OUT` are skipped. *known* is
    {"project==version": [requirements]} from the last install, filled in as
    it goes, so a launch with nothing new asks PyPI only for release lists.
    """
    requirements, specifiers, _, utils, version = _packaging()
    tags = set(tags)
    known = {} if known is None else known
    specs, chosen, others = {}, {}, set()
    todo = [requirements.Requirement(r) for r in wanted]
    while todo:
        wave, todo = todo, []
        names = set()
        for req in wave:
            name = utils.canonicalize_name(req.name)
            if name in LEFT_OUT or name in have:
                continue
            if name.startswith(OURS):
                names.add(name)
            else:
                others.add(str(req))
        index.fetch(PYPI % name for name in names)
        picked = []
        for req in wave:
            name = utils.canonicalize_name(req.name)
            if name not in names:
                continue
            spec = specs.get(name, specifiers.SpecifierSet()) & req.specifier
            if name in chosen and spec == specs[name]:
                continue
            specs[name] = spec
            found = _pick(index.get(PYPI % name), name, spec, tags, utils, version)
            if chosen.get(name) != found:
                chosen[name] = found
                picked.append("%s==%s" % (name, found))
        index.fetch(PYPI_VERSION % tuple(k.split("==")) for k in picked if k not in known)
        for key in picked:
            if key not in known:
                info = index.get(PYPI_VERSION % tuple(key.split("==")))["info"]
                known[key] = info.get("requires_dist") or []
            for line in known[key]:
                r = requirements.Requirement(line)
                if r.marker is None or r.marker.evaluate({"extra": ""}):
                    todo.append(r)
    return chosen, sorted(others)


def _pick(project, name, spec, tags, utils, version):
    candidates = []
    for text, files in project["releases"].items():
        try:
            v = version.Version(text)
        except version.InvalidVersion:
            continue
        if spec.contains(v, prereleases=True) and any(_fits(f, tags, utils) for f in files):
            candidates.append(v)
    if not candidates:
        raise NoWheel("PyPI has no wheel of %s%s for this phone" % (name, spec))
    return str(max(candidates))


def _fits(f, tags, utils):
    if f.get("yanked") or not f["filename"].endswith(".whl"):
        return False
    return not tags.isdisjoint(utils.parse_wheel_filename(f["filename"])[3])


# -- where it goes -------------------------------------------------------------


class Store:
    """The installed packages: one folder per install, a pointer to the one in use.

    An update installs into a new folder and moves the pointer only when the
    install is complete, so one cut off half way leaves the last one working.
    """

    def __init__(self, root):
        self.root = root
        self.pointer = os.path.join(root, "current")
        os.makedirs(root, exist_ok=True)

    def current(self):
        try:
            with open(self.pointer) as f:
                path = os.path.join(self.root, f.read().strip())
        except OSError:
            return None
        return path if os.path.isfile(os.path.join(path, MANIFEST)) else None

    def manifest(self):
        path = self.current()
        if path is None:
            return {"packages": {}, "others": [], "requires": {}}
        with open(os.path.join(path, MANIFEST)) as f:
            return json.load(f)

    def new_folder(self):
        path = os.path.join(self.root, "site-%d" % int(time.time()))
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(path)
        return path

    def commit(self, path, manifest):
        """Make *path* the folder in use, and remove every older one but the last."""
        with open(os.path.join(path, MANIFEST), "w") as f:
            json.dump(manifest, f)
        last = self.current()
        with open(self.pointer + ".tmp", "w") as f:
            f.write(os.path.basename(path))
        os.replace(self.pointer + ".tmp", self.pointer)
        for name in os.listdir(self.root):
            full = os.path.join(self.root, name)
            # The last one goes next launch: modules may still be open from it.
            if name.startswith("site-") and full not in (path, last):
                shutil.rmtree(full, ignore_errors=True)


def use(path):
    """Put the packages in *path* first on the import path."""
    if path not in sys.path:
        sys.path.insert(0, path)
    importlib.invalidate_caches()


def pip_install(folder, wanted, say, deps=False):
    """Install the requirements in *wanted* into *folder*, passing *say* a line per package.

    With *deps* False, pip installs exactly those and nothing they need.
    """
    if not wanted:
        return
    from pip._internal.cli.main import main as pip_main

    args = ["install", "--target", folder, "--only-binary=:all:", "--upgrade",
            "--disable-pip-version-check", "--no-warn-conflicts", "--progress-bar", "off", "--no-input"]
    args += [] if deps else ["--no-deps"]
    args += list(wanted)
    real = sys.stdout

    class Lines:
        def write(self, text):
            real.write(text)
            for line in text.splitlines():
                if line.startswith("Collecting "):
                    say("Getting %s" % line.split()[1].replace("==", " "))
            return len(text)

        def flush(self):
            real.flush()

    sys.stdout = Lines()
    try:
        code = pip_main(args)
    finally:
        sys.stdout = real
    if code:
        raise RuntimeError("pip couldn't install %s (exit %s)" % (", ".join(wanted), code))
    importlib.invalidate_caches()


# -- what the phone shows ------------------------------------------------------


class Screen:
    """Lines of text on the display while packages install.

    The packages it draws with are newer than this file after an update, so it
    may find something it used gone from them. It then stops drawing, and the
    install goes on without it.
    """

    SCALE = 2
    #: SDL_QUIT and SDL_APP_TERMINATING.
    CLOSING = (0x100, 0x101)

    def __init__(self):
        self.lines = []
        self.display = None
        self.sdl = None
        self.dirty = False
        self.main = threading.current_thread()

    def open(self):
        """Start drawing, once the display packages are importable."""
        try:
            import pygraphics
            from board_config import display_drv

            # The APK's own SDL, so its events don't depend on what's installed.
            self.sdl = ctypes.CDLL("libSDL2.so")
        except Exception:
            traceback.print_exc()
            return
        self.pygraphics = pygraphics
        self.display = display_drv
        self.draw()

    def say(self, text):
        print("main.py:", text)
        self.lines.append(text)
        self.dirty = True
        if threading.current_thread() is self.main:
            self.draw()

    def stop(self, text):
        """Say *text*, the last thing the user will see, in a toast if nothing draws."""
        self.say(text)
        if self.display is None:
            toast(text)

    def draw(self):
        self.dirty = False
        if self.display is None:
            return
        try:
            self._paint(self.display)
        except Exception:
            traceback.print_exc()
            self.display = None

    def _paint(self, d):
        row = 10 * self.SCALE
        per_line = max(8, (d.width - 2 * row) // (8 * self.SCALE))
        shown = []
        for line in self.lines:
            while len(line) > per_line:
                shown.append(line[:per_line])
                line = "  " + line[per_line:]
            shown.append(line)
        shown = shown[-max(1, (d.height - 2 * row) // row):]
        d.fill(0x0000)
        for i, line in enumerate(shown):
            self.pygraphics.text(d, line, row, row + i * row, 0xFFFF, self.SCALE)
        d.show()

    def poll(self):
        """Draw what's new and answer Android's window events."""
        if self.dirty:
            self.draw()
        if self.sdl is None:
            return
        # An SDL_Event is 56 bytes, and starts with its type.
        event = (ctypes.c_uint32 * 32)()
        while self.sdl.SDL_PollEvent(event):
            if event[0] in self.CLOSING:
                raise SystemExit(0)

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.poll()
            time.sleep(0.05)

    def run(self, work):
        """Run *work* on a thread while the screen keeps answering; return its result."""
        box = {}

        def run():
            try:
                box["result"] = work()
            except BaseException as e:
                box["error"] = e

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        while thread.is_alive():
            self.poll()
            thread.join(0.05)
        self.poll()
        if "error" in box:
            raise box["error"]
        return box.get("result")


_toasts = []


def toast(text):
    """Show *text* in an Android toast, for before the display can draw."""
    print("main.py:", text)
    try:
        from jnius import PythonJavaClass, autoclass, cast, java_method
    except ImportError:
        return

    class Show(PythonJavaClass):
        __javainterfaces__ = ["java/lang/Runnable"]

        @java_method("()V")
        def run(self):
            Toast = autoclass("android.widget.Toast")
            message = cast("java.lang.CharSequence", autoclass("java.lang.String")(text))
            Toast.makeText(activity, message, Toast.LENGTH_LONG).show()

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    show = Show()
    _toasts.append(show)  # Java holds it only weakly until it runs.
    activity.runOnUiThread(show)


# -- the steps -----------------------------------------------------------------


def setup_android(files):
    """Point the OmniPython stack at this app's storage, and size a TV's screen."""
    os.environ.setdefault("APPKIT_DATA", os.path.join(files, "data"))
    os.makedirs(os.environ["APPKIT_DATA"], exist_ok=True)
    try:
        from jnius import autoclass

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        tv = activity.getPackageManager().hasSystemFeature("android.software.leanback")
    except Exception:
        tv = False
    if tv:
        # A 10-foot screen: landscape, at a size the apps lay out well.
        os.environ.setdefault("OMNIPYTHON_WIDTH", "1280")
        os.environ.setdefault("OMNIPYTHON_HEIGHT", "720")
        os.environ.setdefault("OMNIPYTHON_SCALE", "1.0")
        os.environ.setdefault("OMNIPYTHON_ROTATION", "0")


def update(store):
    """Install or update `PACKAGES`, and put them on the import path.

    Nothing is imported from the installed packages until it's known which
    install Home will run from, so one launch never mixes two of them.
    """
    _, _, tags, _, _ = _packaging()
    phone = list(tags.sys_tags())
    # Ours always come from PyPI, even if an older build left a copy in the APK.
    have = {name for name in built_in() if not name.startswith(OURS)}
    screen = Screen()
    while True:
        current = store.current()
        manifest = store.manifest()
        requires = dict(manifest["requires"])
        index = Index()
        try:
            pins, others = resolve(index, PACKAGES, phone, have, requires)
        except NoWheel as e:
            return _stop(current, screen, str(e))
        except Exception as e:
            if current:
                print("main.py: can't reach PyPI (%r), so opening what's installed" % (e,))
                return use(current)
            toast("Opening for the first time needs the internet. Trying again in 10 seconds.")
            time.sleep(10)
            continue
        if pins == manifest["packages"] and others == manifest["others"]:
            return use(current)
        folder = store.new_folder()
        first = ["%s==%s" % (p, pins[p]) for p in DISPLAY if p in pins]
        try:
            pip_install(folder, first, print)
            use(folder)
            screen.open()
        except Exception as e:
            traceback.print_exc()
            shutil.rmtree(folder, ignore_errors=True)
            return _stop(current, screen, "The install stopped: %s" % (e,))
        if current:
            changed = sorted(p for p in pins if manifest["packages"].get(p) != pins[p])
            screen.say("Updating " + ", ".join(changed or others))
        else:
            screen.say("Installing " + ", ".join(PACKAGES))
        rest = ["%s==%s" % (p, v) for p, v in sorted(pins.items()) if p not in DISPLAY]

        def install():
            pip_install(folder, rest, screen.say)
            pip_install(folder, others, screen.say, deps=True)

        try:
            screen.run(install)
        except Exception as e:
            traceback.print_exc()
            screen.stop("The install stopped: %s" % (e,))
            screen.stop("Close the app and open it again to try again.")
            while True:
                screen.wait(3600)
        kept = {k: v for k, v in requires.items() if pins.get(k.split("==")[0]) == k.split("==")[1]}
        store.commit(folder, {"packages": pins, "others": others, "requires": kept})
        screen.say("Opening Home")
        return


def _stop(current, screen, why):
    if current:
        toast(why)
        return use(current)
    screen.stop(why)
    while True:
        screen.wait(3600)


def launch():
    """Open Home. Change this to start your own program instead."""
    from apps.desktop import main as home

    home([])


def main():
    if "PYTHON_SERVICE_ARGUMENT" in os.environ:
        service()
    if "--plan" in sys.argv:
        pins, others = resolve(Index(), PACKAGES, android_tags(), IN_APK)
        print(json.dumps({"packages": pins, "others": others}, indent=2, sort_keys=True))
        return
    if sys.platform == "android":
        files = os.environ.get("ANDROID_PRIVATE") or os.getcwd()
        setup_android(files)
        update(Store(os.path.join(files, "pypi")))
        try:
            launch()
        except Exception:
            show_error(traceback.format_exc())
        return
    launch()


def show_error(text):
    """Leave *text* on the screen, where a phone with no terminal can read it."""
    print(text)
    screen = Screen()
    screen.open()
    if screen.display is None:
        toast(text.strip().splitlines()[-1])
    screen.say("Home couldn't start:")
    for line in text.strip().splitlines()[-12:]:
        screen.say(line)
    while True:
        screen.wait(3600)


if __name__ == "__main__":
    main()
