# Qt Ship Doctor — Specification v0.1

| | |
|---|---|
| Author | Sofia (business analysis), IDEV |
| Sponsor / validator | Nabil (IDEV) |
| Status | **Proposal, to be validated** before the v0.2 milestone |
| Date | 18/11/2026 |
| Type | Internal product, open source (MIT licence proposed) |

## 1. Context

A Qt 6 application for Windows works on the developer's machine but not on the customer's. The Qt forum thread cited by the sponsor (https://forum.qt.io/post/840768, 04/11/2026) summarises the usual causes:

1. missing platform plugin `platforms/qwindows.dll`: the application stops at startup ("no Qt platform plugin could be initialized");
2. empty QML window because an imported QML module was not deployed;
3. HTTPS that fails silently, for lack of a `tls/` plugin or of OpenSSL;
4. MSVC runtime (`vcruntime140.dll`, `msvcp140.dll`) missing on a clean Windows install;
5. DLL of the wrong architecture (x86 inside an x64 application);
6. DLLs found only thanks to the developer's `PATH` (Qt or compiler `bin` folder);
7. unsigned binaries, blocked or flagged by SmartScreen and antivirus products.

`windeployqt` covers some of these cases, but nothing checks the final folder, especially when it is edited by hand, assembled by an installer script, or produced in CI. **Need**: know, before shipping, whether a deployment folder will work on a clean machine, and know what to fix.

## 2. Actors

| Actor | Need |
|---|---|
| Qt developer (IDEV, customers, community) | Diagnose a folder locally before sending it. |
| CI pipeline (GitHub Actions) | Block a PR or a release whose deployment folder is broken; publish a readable report. |
| Integrator / support | Understand a folder received from a customer ("it does not start on our side"). |

## 3. Prioritisation (MoSCoW, v0.1 scope)

- **Must**: PE import graph and missing DLLs; architecture; `qwindows`; `tls/`; QML modules; MSVC runtime; text, JSON and Markdown output; exit codes; run on Linux and Windows.
- **Should**: DLLs resolved through PATH; `sqldrivers`, `imageformats`, `styles`; signature present or not; `qt.conf`; GitHub Action.
- **Could**: uncompressed embedded QML; Debug build shipped.
- **Won't (v0.1)**: see §6.

## 4. User stories and acceptance criteria

Each criterion is covered by at least one automated test (mapping in [TEST_PLAN.md](TEST_PLAN.md)).

### US-1 — Missing DLLs
*As a developer, I want to know which DLLs imported by my binaries are not shipped, so that I avoid the "DLL not found" error on the customer's machine.*

- **AC-1.1** Given a folder where `app.exe` imports missing `Qt6Network.dll`, when I run `qt-ship-doctor check <folder>`, then a **QSD001** finding (error) names `Qt6Network.dll` and **all** the binaries that import it, and the exit code is 1.
- **AC-1.2** Given that imports target only known Windows system DLLs or API sets `api-ms-win-*` / `ext-ms-win-*`, when I analyse, then no import finding is emitted.
- **AC-1.3** Given that a plugin (`imageformats/qsvg.dll`) imports `Qt6Svg.dll` present in the executable's folder, when I analyse, then the import is resolved.
- **AC-1.4** Given a missing delay-loaded DLL, then the finding is **QSD003** (warning), not QSD001.
- **AC-1.5** Given a `.dll` file that is not a valid PE (Git LFS pointer, truncated file), then **QSD005** is emitted and analysis continues.

### US-2 — "It works on my machine" (developer PATH)
*As a developer, I want to know which DLLs are found only thanks to my PATH.*

- **AC-2.1** Given a DLL missing from the folder but present in a folder passed with `--search-path` (or in PATH with `--use-env-path`), then the finding is **QSD002** with the location found, not QSD001.

### US-3 — Architecture
- **AC-3.1** Given `app.exe` x64 and `Qt6Gui.dll` x86, then **QSD004** is emitted on `Qt6Gui.dll` with both architectures.
- **AC-3.2** Given an application that is entirely x86 or entirely arm64, then no architecture finding is emitted.

### US-4 — Qt plugins
- **AC-4.1** Given that Qt6Gui is imported and `platforms/qwindows.dll` is missing (including under `plugins/`), then **QSD010** (error).
- **AC-4.2** Given that Qt6Network is imported without `tls/qschannelbackend.dll` or `tls/qopensslbackend.dll`, then **QSD011**; with only the OpenSSL backend and without `libssl-3*.dll` + `libcrypto-3*.dll`, then **QSD012**.
- **AC-4.3** Given that Qt6Sql is imported and `sqldrivers/` is empty, then **QSD013**.
- **AC-4.4** Given a `.svg`/`.jpg`/`.gif`/`.webp`/`.ico`/`.tiff` file or reference in the deployment or the provided sources, and the matching `imageformats/` plugin missing, then **QSD014**; images internal to QML modules do not count.
- **AC-4.5** Given that Qt6Widgets is imported without a native Windows style, then **QSD015** (info).
- **AC-4.6** Given a console application (Qt6Core only), then no plugin is required.

### US-5 — QML modules
*As a developer, I want to know which imported QML modules are not deployed, so that I avoid the empty window.*

- **AC-5.1** Given `--qml-dir src/qml` containing `import QtQuick.Controls` and no `qml/QtQuick/Controls/qmldir`, then **QSD020** names the module and the importing file; directory imports (`import "components"`), JavaScript imports and commented imports are ignored.
- **AC-5.2** Given uncompressed QML embedded in the executable, when I do not pass `--qml-dir`, then its imports are checked in the same way.
- **AC-5.3** Given a `qmldir` that declares `plugin X` (not optional) without `X.dll`, then **QSD021**.
- **AC-5.4** Given a Qt Quick application whose QML sources cannot be read, then **QSD022** (info) recommends `--qml-dir`.
- **AC-5.5** Given an application module declared by a `qmldir` in the sources, or passed with `--ignore-module`, then it is not required on disk.

### US-6 — MSVC runtime
- **AC-6.1** Given unshipped imports of `VCRUNTIME140.dll`/`MSVCP140.dll`, then a single **QSD030** finding lists those DLLs and proposes `vc_redist.<arch>.exe` of the right architecture; `--assume-vcredist` suppresses it.
- **AC-6.2** Given a binary linked to `Qt6Cored.dll`, `VCRUNTIME140D.dll` or `ucrtbased.dll`, then **QSD031** (Debug build shipped); `Qt6Quick3D.dll` is not mistaken for a debug DLL.

### US-7 — Signature
- **AC-7.1** Given a `.exe` whose PE security directory is empty, then **QSD040** (warning); unsigned DLLs are grouped into a single **QSD041** (info).
- **AC-7.2** Given a binary that carries an Authenticode blob, then it is treated as signed (the chain is **not** validated in v0.1; this is stated in the report and the documentation).

### US-8 — qt.conf
- **AC-8.1** Given a `qt.conf` with an absolute path (`Prefix=C:/Qt/6.8.3/msvc2022_64`), then **QSD051**.
- **AC-8.2** Given a relative path to a folder that does not exist, then **QSD050**; an unreadable `qt.conf` yields **QSD052**.
- **AC-8.3** Given `Prefix=lib/qt` and `Plugins=plugins`, then plugins are looked up in `lib/qt/plugins` in addition to the application folder.

### US-9 — Reports and CI integration
- **AC-9.1** Given a folder with no finding at the `--fail-on` threshold (default `error`), then the exit code is 0; with at least one finding at the threshold, 1; usage error, missing folder, unknown rule id or internal error, 2.
- **AC-9.2** Each finding carries a stable id `QSDnnn`, a severity, a message, a location and a proposed fix, in all three formats.
- **AC-9.3** `--json` produces a versioned document (`schema_version`); `--markdown` produces a table whose `|` characters are escaped, usable as a PR comment.
- **AC-9.4** The GitHub Action publishes the Markdown report in the job summary and exposes the exit code.
- **AC-9.5** Two analyses of the same folder produce a byte-identical report (no timestamp).

## 5. Non-functional requirements

| Id | Requirement | Measure / verification |
|---|---|---|
| NFR-1 | Analyse a 300-file folder (151 PE files) in **under 5 s** on a standard GitHub runner. | `test_300_files_analysed_in_under_5_seconds` |
| NFR-2 | Python **≥ 3.10**, **no runtime dependency** outside the standard library; `pip install`. | `pyproject.toml` (`dependencies = []`), CI on 3.10 and 3.13 |
| NFR-3 | Runs on **Linux and Windows** (analyse Windows binaries from Linux). | CI matrix ubuntu + windows |
| NFR-4 | **Static analysis only**: no analysed binary is executed or loaded. | Code review (byte reads only) |
| NFR-5 | Malformed PE file: never a crash or an infinite loop; QSD005 finding. | `test_pe.py` (truncated headers, RVA outside a section, unterminated strings) |
| NFR-6 | Test coverage ≥ **85%** (lines and branches) on the package. | `--cov-fail-under=85` in CI |
| NFR-7 | Text report ≤ 100 columns; messages and code in English. | `report.py` |

## 6. Out of scope for v0.1

- Launching the application (VM, Windows Sandbox) or observing actual DLL loading.
- Validating the Authenticode certificate chain, timestamp or revocation.
- Resolving compressed Qt resources (zlib/zstd) or qmlcachegen bytecode to extract QML imports.
- Recursively following `import`/`depends` in `qmldir` files.
- Linux (ELF, `.so`), macOS (Mach-O, `.app`), Android, WebAssembly.
- Automatically fixing the folder (copying DLLs, calling `windeployqt`).
- Component licences (LGPL/GPL), SBOM.
- Qt 5 (`Qt5*` DLL names are not recognised).

## 7. Milestones

Internal product: no payment; each milestone ends with a demonstration to Nabil.

| Milestone | Content | Exit criterion |
|---|---|---|
| **v0.1** (this deliverable) | Static analysis, rules QSD000–QSD052, 3 formats, CLI, GitHub Action, broken demo. | All §4 criteria tested, CI green, demo reproduced. |
| **v0.2** | Launch in a clean VM / Windows Sandbox (DLL load log, first-screen capture); signature validation (chain, timestamp); trial on a real Qt 6.8 msvc2022_64 `windeployqt` deployment; decompress Qt resources (zlib, zstd) to read embedded QML; follow `qmldir` files. | Demo on 3 real Qt applications (including one QML app); zero false positives on a correct `windeployqt` deployment. |
| **v0.3** | Linux (ELF, AppImage) and macOS (`.app`, notarisation); licence rules (GPL modules) and CycloneDX SBOM; PyPI and GitHub Marketplace publication. | Package published, documentation of each rule with an example. |

## 8. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Approximate Qt lookup model (plugins, QML imports, `qt.conf`) | False positives or negatives | Model documented in [RULES.md](RULES.md); trial on real deployments in v0.2; `--ignore`. |
| Incomplete system DLL list | False "missing DLL" | Documented, conservative list; `--system-dll`. |
| QML compressed in resources | Imports not checked | QSD022 asks the user to pass `--qml-dir`. |
| Synthetic fixtures (no real Qt) | Gap with reality | Cross-check with PE files produced by a real linker (clang + lld-link); real Qt in v0.2. |

## 9. Open questions

1. Licence: MIT proposed; to be confirmed by Nabil.
2. QSD030 as `error` by default: does this suit customers whose installer always ships `vc_redist`? (`--assume-vcredist` in the meantime.)
3. Repository name and GitHub organisation for publication.
4. Default severity threshold of the Action (`error`): should releases also fail on `warning`?
