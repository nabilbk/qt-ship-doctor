# Architecture (v0.1)

Foundational decisions: [ADR 0001](adr/0001-language-and-pe-parsing.md) (language and PE parsing).

## C4 level 1 — context

```mermaid
flowchart LR
    dev([Qt developer]) -- "qt-ship-doctor check dist/" --> qsd[Qt Ship Doctor]
    ci([GitHub Actions]) -- "action.yml" --> qsd
    qsd -- reads, does not execute --> deploy[(Windows deployment folder<br/>.exe, .dll, plugins/, qml/, qt.conf)]
    qsd -- reads --> src[(QML sources / assets<br/>--qml-dir, --source-dir)]
    qsd -- text / JSON / Markdown report<br/>exit code 0/1/2 --> dev
    qsd -- job summary --> ci
```

## C4 level 2 — containers and modules

A single container: a Python package (`qt_ship_doctor`) with no runtime dependency.

```mermaid
flowchart TB
    cli[cli.py<br/>argparse, exit codes] --> analyzer[analyzer.py<br/>inventory + QSDnnn rules]
    analyzer --> pe[pe.py<br/>PE reader: machine, imports,<br/>delay imports, security]
    analyzer --> qml[qml.py<br/>QML imports, qmldir]
    analyzer --> qtconf[qtconf.py<br/>qt.conf, Qt 6 paths]
    analyzer --> sys[sysdlls.py<br/>system DLLs, API sets]
    analyzer --> findings[findings.py<br/>rule catalogue, Finding]
    cli --> report[report.py<br/>text, JSON, Markdown]
    tests[[tests + examples]] --> pewriter[pewriter.py<br/>fixture PE writer]
```

Flow: `cli` validates the arguments → `analyzer` walks the folder, reads each PE once, builds a per-folder filename index (case-insensitive), applies the rules in a fixed order → list of `Finding` objects sorted (severity, id, file) → `report` renders the requested format. Rules are pure functions of the inventory: no global state, no I/O beyond reading.

## Performance budget

| Step | Budget (300 files) | Note |
|---|---|---|
| Folder walk | < 0.2 s | `os.walk`, a single pass |
| PE reading | < 2 s | whole-file read, decode of a few headers |
| Rules | < 0.5 s | in-memory index, no I/O except embedded-QML search |
| Total | **< 5 s** (NFR-1) | measured by a test; locally ≈ 0.1 s |

## Technical risks and prototypes

| Risk | Prototype / evidence in v0.1 |
|---|---|
| Home-grown PE reader wrong on real binaries | `tests/test_real_linker.py`: x86, x64, arm64 PE files produced by clang + lld-link, with imports and delay imports, compared with the reader's result. |
| Malformed files (crash, loop) | Corruption tests in `tests/test_pe.py`. |
| Qt 6 plugin / QML module lookup model | Documented in `docs/RULES.md`; to be checked against a real `windeployqt` in v0.2 (not testable here: no Windows Qt). |
| Compressed embedded QML | Heuristic limited to uncompressed QML; QSD022 otherwise. Decompression planned for v0.2. |
