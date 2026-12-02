# Build an APK

Prerequisites: [Android SDK + NDK](https://python-for-android.readthedocs.io/en/latest/quickstart.html), Ubuntu/WSL build tools (`git`, `zip`, `openjdk-17-jdk`, `autoconf`, …). Tooling already downloaded by buildozer lives under `~/.buildozer/android/platform/` by default.

```bash
./build_android.sh              # prompts for app title (Enter = current)
./build_android.sh -y           # keep current title (CI / automation)
./build_android.sh --title MyApp
# APK: p4a_app/bin/myapp-0.1.0-*-debug.apk (name may vary)
./scripts/emulator.sh
```

[`build_android.sh`](../../build_android.sh) creates `.venv/`, installs the host tools from [`requirements-dev.txt`](../../requirements-dev.txt), and runs Buildozer. The APK carries CPython, SDL2, pip, pyjnius, numpy, Pillow and freetype-py; `main.py` installs the rest from PyPI when the app opens, so you build again only when you change `p4a_app/` or `buildozer.spec`, not when a package has a new release. Package id: **`org.pydevices.myapp`**. App label comes from `title` in `p4a_app/buildozer.spec` (`PyDevices App` by default).

The first build compiles CPython, SDL2, numpy and Pillow for two architectures and takes a while; later builds reuse them.

## Building from a second checkout

Build from a checkout whose path has no directory starting with `.`. buildozer leaves out every source file under such a directory, so a git worktree in `.worktrees/<name>` would package an APK with no app in it; `build_android.sh` refuses to start there.

Copying `p4a_app/.buildozer` from another checkout saves the full recipe build, but p4a records that checkout's absolute `hostpython` path in the dist's `dist_info.json`, and packaging then fails in `make_tar` with `TypeError: expected str, bytes or os.PathLike object, not NoneType`. Point the path at the new checkout and the build goes through:

```bash
sed -i "s#<old checkout>#<new checkout>#g" p4a_app/.buildozer/android/platform/build-arm64-v8a/dists/<dist>/dist_info.json
```

To see what an APK carries, list the dist-info folders in its bundle:

```bash
unzip -p p4a_app/bin/<apk> lib/arm64-v8a/libpybundle.so | tar -tz | grep 'dist-info/$'
```
