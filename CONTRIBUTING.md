# Contributing

Bug reports and fixes are welcome; open an
[issue](https://github.com/PyDevices/android-template/issues) first for
anything larger than a fix.

## Where a change goes

[`build_android.sh`](build_android.sh), [`p4a_recipes/pip`](p4a_recipes/pip/), most of [`scripts/`](scripts/) and
[`p4a_java/org/pydevices/runner/MidiTap.java`](p4a_java/org/pydevices/runner/MidiTap.java) (the class `midiports.android`
loads, so it keeps its name and package) are shared with
[android-runner](https://github.com/PyDevices/android-runner), which builds the
generic Runner APK. Change the shared files there first, then copy the change
here. They are copies, not links, and they are not identical: this
repository's `build_android.sh` has no gallery sync or local-module shadows,
and `scripts/test_desktop.sh` is its own. Compare the two trees before you copy.

`p4a_app/` is this repository's own.

## Checks

CI runs shellcheck on `build_android.sh` and `scripts/*.sh`, checks that
[`p4a_app/buildozer.spec`](p4a_app/buildozer.spec) parses and has `title`, `package.name`,
`package.domain` and `version`, and runs `main.py --plan`, which fails when a
package the app installs has no wheel a phone can use. It also runs
[`tests/test_update.py`](tests/test_update.py), which updates to packages that
lack what `main.py` draws with. It doesn't build an
APK. Run the same checks yourself:

```bash
shellcheck build_android.sh scripts/*.sh
python3 p4a_app/main.py --plan
python3 tests/test_update.py
./scripts/test_desktop.sh
```

A change to `main.py` or the packaging layer also needs a real build on a
phone or emulator: see [Build an APK](docs/guides/build-an-apk.md).

## Releases

A `v*` tag builds the APK as OmniPython Apps, signs it with the project key and
attaches it to a GitHub Release ([`release.yml`](.github/workflows/release.yml)).
The version code comes from the tag, so each release installs over the last.

## Docs

The pages are plain Markdown under `docs/`, starting at
[docs/index.md](docs/index.md). There is no docs build; check that links you add
resolve.
