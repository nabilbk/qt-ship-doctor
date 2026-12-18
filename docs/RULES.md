# Rule catalogue

Ids are stable: an id is never renumbered or reused (they can be ignored in CI with `--ignore QSDnnn`). Default severity is the one in the table; the exit code is 1 as soon as a finding reaches the `--fail-on` threshold (default `error`). A test (`tests/test_project.py`) checks that this table matches the code.

| Id | Severity | Title (tool message) | What is checked |
|---|---|---|---|
| QSD000 | error | No Windows executable found in the folder | No valid PE `.exe` in the folder: the wrong folder was passed to the tool. |
| QSD001 | error | Imported DLL is missing from the deployment | A DLL from the import table of an `.exe`/`.dll` is neither in the application folder, nor next to the binary, nor provided by Windows (see [SYSTEM_DLLS.md](SYSTEM_DLLS.md)). |
| QSD002 | error | DLL only resolved through the developer PATH | Same as QSD001, but the DLL is found in a PATH folder of the development machine (`--use-env-path`, `--search-path`): "it works on my machine". |
| QSD003 | warning | Delay-loaded DLL is missing from the deployment | Delay-loaded DLL (`/DELAYLOAD`) missing: crash on first call. |
| QSD004 | error | Binary architecture differs from the application | A binary does not have the architecture (x86, x64, arm64) of the executables. |
| QSD005 | warning | File has a .exe/.dll name but is not a valid PE image | Truncated file, Git LFS pointer, fake binary. |
| QSD010 | error | Qt platform plugin qwindows.dll is missing | Qt6Gui imported but no `platforms/qwindows.dll`. |
| QSD011 | warning | No TLS backend plugin: HTTPS will fail | Qt6Network imported but neither `tls/qschannelbackend.dll` nor `tls/qopensslbackend.dll`. |
| QSD012 | warning | OpenSSL TLS backend shipped without OpenSSL libraries | Only the OpenSSL backend is shipped, without `libssl-3*.dll` and `libcrypto-3*.dll`. |
| QSD013 | warning | Qt SQL used but no SQL driver plugin shipped | Qt6Sql imported, `sqldrivers/` empty or missing. |
| QSD014 | warning | Image format used but its plugin is not shipped | `.svg`, `.jpg`, `.gif`, `.webp`, `.ico`, `.tiff`… files or references in the deployment or the sources (`--qml-dir`, `--source-dir`) without the matching `imageformats/` plugin. PNG is built into Qt. |
| QSD015 | info | Qt Widgets used but no native Windows style plugin | Qt6Widgets imported without `styles/qmodernwindowsstyle.dll` or `qwindowsvistastyle.dll`. |
| QSD020 | error | Imported QML module is not deployed | An `import X.Y` in QML files (`--qml-dir` sources or uncompressed QML embedded in a binary) has no `X/Y/qmldir` on the QML import paths. |
| QSD021 | error | QML module plugin listed in qmldir is missing | A `qmldir` declares `plugin name` (not optional) but `name.dll` is missing. |
| QSD022 | info | QML app but no QML sources found to check imports | QML application whose sources could not be read: rerun with `--qml-dir`. |
| QSD030 | error | MSVC runtime DLL is not shipped | vcruntime140, msvcp140… imported but neither shipped nor guaranteed (`--assume-vcredist`). |
| QSD031 | error | Debug build or debug runtime shipped | Imports of `Qt6*d.dll`, `VCRUNTIME140D.dll`, `ucrtbased.dll`: Debug build shipped. |
| QSD040 | warning | Executable has no Authenticode signature | Empty PE security directory for a `.exe` (the certificate chain is not validated in v0.1). |
| QSD041 | info | DLLs without Authenticode signature | Aggregated list of unsigned DLLs. |
| QSD050 | error | qt.conf points to a directory that does not exist | Relative `Prefix`, `Plugins`, `QmlImports`, `Qml2Imports` pointing to a missing folder. |
| QSD051 | error | qt.conf contains an absolute developer path | Any absolute `[Paths]` entry (`C:/Qt/...`). |
| QSD052 | warning | qt.conf cannot be parsed | `qt.conf` unreadable as an INI file. |

## Lookup model used

- **DLLs**: an import is resolved if it exists (case-insensitive) in a folder that contains a deployment `.exe`, or in the folder of the binary that imports it (plugin case).
- **Qt plugins**: looked up in the application folder and in `<app>/plugins`; with a `qt.conf`, in `Prefix/Plugins` (relative).
- **QML modules**: looked up in the application folder and `<app>/qml`; with a `qt.conf`, in `Prefix/QmlImports` (or `Qml2Imports`).
- Modules declared by a `qmldir` in the sources (`--qml-dir`) are treated as internal to the application (embedded as resources); `--ignore-module` covers the other cases.

This is an approximation of Qt 6 behaviour for a folder produced by `windeployqt`; known gaps are listed in [SPEC.md](SPEC.md) (risks).
