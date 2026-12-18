# Qt Ship Doctor

*"It works on my machine."* Qt Ship Doctor statically checks a **Windows Qt 6 deployment folder** (the output of `windeployqt`, an installer staging folder, a CI artifact) and tells you, before your customer does, why the application will not start or will misbehave on a clean machine.

[Rules](docs/RULES.md) · [Specification](docs/SPEC.md) · [Architecture](docs/ARCHITECTURE.md) · [ADR 0001](docs/adr/0001-language-and-pe-parsing.md) · [Test plan](docs/TEST_PLAN.md) · [System DLLs](docs/SYSTEM_DLLS.md)

Status: **v0.1, alpha**. Static analysis only: no binary is executed.

## What it checks

| Problem on the customer machine | Rule |
|---|---|
| "The code execution cannot proceed because Qt6Quick.dll was not found" | QSD001, QSD003 |
| Works only because the DLL is on the developer's `PATH` | QSD002 |
| x86 DLL inside an x64 application (or the reverse) | QSD004 |
| "no Qt platform plugin could be initialized" (`platforms/qwindows.dll`) | QSD010 |
| HTTPS silently fails (no `tls/` backend, or OpenSSL missing) | QSD011, QSD012 |
| "Driver not loaded" (`sqldrivers/`), invisible SVG/JPEG (`imageformats/`), non-native widget style | QSD013, QSD014, QSD015 |
| Empty QML window: imported module not deployed, or its plugin missing | QSD020, QSD021, QSD022 |
| `vcruntime140.dll` / `msvcp140.dll` missing, or Debug build shipped | QSD030, QSD031 |
| Unsigned executables and DLLs (Authenticode blob absent) | QSD040, QSD041 |
| `qt.conf` pointing to `C:/Qt/...` or to a missing folder | QSD050, QSD051, QSD052 |

Each finding has a stable id, a severity (`error`, `warning`, `info`), a message, a location and a proposed fix. Known Windows DLLs and API sets (`api-ms-win-*`) are never reported: see [the documented list](docs/SYSTEM_DLLS.md).

## Install

Python 3.10 or later, no runtime dependency. Tested on Linux; the CI matrix also covers Windows. Windows binaries are read from any OS.

```sh
pip install .            # from a clone; PyPI publication is planned for v0.3
pip install git+https://github.com/nabilbk/qt-ship-doctor.git@v0.1.0
qt-ship-doctor --version
```

## Usage

```sh
qt-ship-doctor check dist/MyApp                      # human-readable report
qt-ship-doctor check dist/MyApp --qml-dir src/qml    # also check QML imports from your sources
qt-ship-doctor check dist/MyApp --use-env-path       # flag DLLs found only through your PATH
qt-ship-doctor check dist/MyApp --json -o report.json
qt-ship-doctor check dist/MyApp --markdown           # for a pull-request comment
qt-ship-doctor rules                                 # list rule ids
```

Useful options: `--source-dir` (assets scanned for image formats), `--search-path DIR` (simulate a developer PATH entry), `--system-dll NAME`, `--ignore QSD040,QSD041`, `--ignore-module URI`, `--assume-vcredist`, `--fail-on error|warning|info|never`.

**Exit codes:** `0` no finding at or above `--fail-on` (default `error`), `1` at least one such finding, `2` usage error, unreadable folder or internal error.

## Example

`examples/make_broken_demo.py` generates a deliberately broken deployment (fake, non-runnable PE files). Excerpt of [`examples/report.txt`](examples/report.txt):

```text
ERROR   QSD004  Qt6Network.dll is x86 but InvoiceViewer.exe is x64; Windows will refuse to load it.
                at:  Qt6Network.dll
                fix: Replace Qt6Network.dll with the x64 build from the same Qt kit/compiler as the
                     application.

ERROR   QSD010  Qt6Gui is used but platforms/qwindows.dll was not found; the application will stop
                with "no Qt platform plugin could be initialized".
                at:  platforms/qwindows.dll
                fix: Copy plugins/platforms/qwindows.dll from your Qt kit to platforms/ (windeployqt
                     does it).
...
Summary: 8 errors, 3 warnings, 1 info.
```

Reproduce it:

```sh
python examples/make_broken_demo.py
qt-ship-doctor check examples/broken-app --qml-dir examples/broken-app-src/qml \
    --search-path examples/dev-machine-path
```

## GitHub Action

```yaml
- uses: actions/checkout@v4
# ... build and run windeployqt into dist/MyApp ...
- uses: nabilbk/qt-ship-doctor@v0.1.0   # or a local path: ./
  with:
    path: dist/MyApp
    qml-dir: src/qml            # optional
    fail-on: error              # optional
    args: --assume-vcredist     # optional extra arguments
```

The Markdown report is appended to the job summary; the `exit-code` and `report` outputs are available to later steps.

## Limitations (v0.1)

- Static only: the application is not launched (planned for v0.2: clean VM / Windows Sandbox run).
- Authenticode: only the *presence* of a signature blob is checked; the certificate chain is not validated.
- QML embedded in resources is found only when stored uncompressed; otherwise pass `--qml-dir`.
- Plugin and QML lookup follows a documented approximation of Qt 6 rules ([RULES.md](docs/RULES.md)).
- Windows / Qt 6 only. Tested on synthetic PE files, on PE files produced by clang + lld-link, and on the deployment folder of a real Qt 6 Widgets application.

## Development

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest --cov=qt_ship_doctor --cov-branch --cov-fail-under=85
python tools/stdlib_coverage.py --fail-under 85   # line coverage without pytest-cov (Python >= 3.12)
```

Tests build their own PE fixtures (`src/qt_ship_doctor/pewriter.py`); no Qt or Windows toolchain is needed. When `clang`, `lld-link` and `llvm-dlltool` are installed, `tests/test_real_linker.py` also cross-checks the parser on real linker output.

## License

MIT, see [LICENSE](LICENSE). Made by IDEV (Belgium).
