# ADR 0001 — Implementation language and PE binary parsing

- Status: **accepted** (v0.1), to be revisited at the v0.2 milestone
- Date: 18/11/2026
- Author: Viktor (architecture), IDEV
- Decision maker: Nabil

## Context

Qt Ship Doctor must read Windows binaries (PE/COFF format): import table, delay imports, machine type, Authenticode security directory. Constraints from the [specification](../SPEC.md):

- run **on Linux in CI** against Windows binaries produced elsewhere, and also on Windows on the developer machine (NFR-3);
- install with a single command and run in a **composite GitHub Action** with no compile step;
- 300 files in under 5 s (NFR-1): the work is I/O and reading a few headers, not computation;
- open-source tool, contributions expected from Qt/C++ developers who are not necessarily Python developers.

## Options considered

| Option | For | Against |
|---|---|---|
| **A. Python ≥ 3.10 + `pefile`** | Proven, complete PE library; Python present on every runner; `pip install`. | Third-party dependency for 3 of 16 data directories; `pefile` parses much more than needed; one more dependency to pin and audit. |
| **B. Python ≥ 3.10, minimal PE reader on the standard library (`struct`)** | Zero runtime dependency: trivial install, including offline or behind a corporate proxy; short code (≈ 240 lines) and fully testable; same distribution and CLI as A. | PE code we must maintain ourselves; robustness against malformed files must be proven by our tests. |
| C. C++17 + Qt (or LIEF) | Agency language; Qt dogfooding. | Binary to compile and sign for each OS; heavier GitHub Action (artifact download); slower iteration. |
| D. Go (`debug/pe`) or Rust (`goblin`) | Single static binary, fast; standard PE parser (Go). | Language outside the team's core skills; shipping signed multi-platform binaries from v0.1. |

## Decision

**Option B: Python ≥ 3.10, a minimal PE reader written on the standard library**, with an internal interface (`qt_ship_doctor.pe.parse_file` → `PEInfo`) that allows switching to `pefile` without touching the rules if the need grows (resources, signature validation in v0.2).

Decisive arguments:

1. We only read the COFF header, the optional header and directories 1 (imports), 4 (security) and 13 (delay imports): Microsoft's PE specification is enough and the code stays small.
2. A GitHub Action and a diagnostic tool must work everywhere, including isolated build machines. Concrete finding during v0.1 development: the build machine had no PyPI access; `pefile` could not be installed, and option B could still be developed, tested and packaged.
3. The expected CLI shape is `qt-ship-doctor check <folder>`, installable with `pip`, `console_scripts` entry point: identical for A and B.

## Consequences

- **Positive**: `dependencies = []`; the Action installs in a few seconds; analysed binaries are never executed (byte reads only).
- **Negative / to watch**: PE reader robustness is our responsibility. Mitigations: bounds checked on every read, descriptor count limited, `PEError` instead of arbitrary exceptions, tests on corrupted files, and a **cross-check against PE files produced by a real linker** (clang + lld-link, x86/x64/arm64) in `tests/test_real_linker.py`.
- Test fixtures are produced by a small PE writer (`pewriter.py`), which avoids requiring mingw-w64 or a Qt install in CI.
- Authenticode chain validation (v0.2) will need cryptography (PKCS#7, X.509): we will then reassess `pefile` + `cryptography`, or `signtool verify` on a Windows runner. This ADR will be superseded if the option changes.
