# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Check that an update finishes whatever the new packages lack.

The app updates its packages without a new APK, so ``main.py`` can be older
than what it installs. Each test runs a phone's update with PyPI, pip and SDL
faked, over an install that's already there.
"""

import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "p4a_app"))
import main

OLD = {"packages": {"omnipython-apps": "1"}, "others": [], "requires": {}}


class SDL:
    """An SDL library with *events* waiting, given by type."""

    def __init__(self, events=()):
        self.events = list(events)

    def SDL_PollEvent(self, event):
        if not self.events:
            return 0
        event[0] = self.events.pop(0)
        return 1


class Update(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.store = main.Store(self.root.name)
        self.old = os.path.join(self.root.name, "site-1")
        os.makedirs(self.old)
        self.store.commit(self.old, OLD)

        display = mock.Mock(width=320, height=240)
        self.modules = {
            "pygraphics": mock.Mock(),
            "board_config": types.SimpleNamespace(display_drv=display),
            # Private to omnipython-desktop, so an update may take them away.
            "usdl2": None,
            "_sdl2": None,
        }

    def update(self, sdl=None):
        pins = {"omnipython-apps": "2"}
        tags = types.SimpleNamespace(sys_tags=lambda: [])
        path = list(sys.path)
        try:
            with (
                mock.patch.dict(sys.modules, self.modules),
                mock.patch.object(main, "_packaging", lambda: (None, None, tags, None, None)),
                mock.patch.object(main, "built_in", lambda: set()),
                mock.patch.object(main, "resolve", lambda *a: (pins, [])),
                mock.patch.object(main, "pip_install", lambda *a, **k: None),
                mock.patch.object(main.ctypes, "CDLL", lambda name: sdl or SDL()),
            ):
                main.update(self.store)
        finally:
            sys.path[:] = path

    def assertUpdated(self):
        self.assertNotEqual(self.store.current(), self.old)
        self.assertEqual(self.store.manifest()["packages"], {"omnipython-apps": "2"})

    def test_without_the_private_sdl_module(self):
        self.update()
        self.assertUpdated()
        self.assertTrue(self.modules["pygraphics"].text.called)

    def test_without_the_display_packages(self):
        self.modules["pygraphics"] = None
        self.update()
        self.assertUpdated()

    def test_when_drawing_fails(self):
        self.modules["pygraphics"].text.side_effect = TypeError("text() takes 4 arguments")
        self.update()
        self.assertUpdated()

    def test_closing_the_app_keeps_the_last_install(self):
        with self.assertRaises(SystemExit):
            self.update(SDL([0x200, 0x100]))
        self.assertEqual(self.store.current(), self.old)


if __name__ == "__main__":
    unittest.main()
