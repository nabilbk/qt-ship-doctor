"""Cross-check the parser against binaries produced by a real linker.

Uses clang + lld-link + llvm-dlltool (no Windows SDK, no CRT: /nodefaultlib)
to build genuine PE files importing Qt6 DLL names. Skipped when the LLVM
tools are not installed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from qt_ship_doctor.analyzer import Options, analyze
from qt_ship_doctor.pe import parse_file

TOOLS = ("clang", "lld-link", "llvm-dlltool")
pytestmark = pytest.mark.skipif(
    any(shutil.which(t) is None for t in TOOLS), reason="LLVM cross tools not installed"
)

TARGETS = {
    "x64": ("x86_64-pc-windows-msvc", "i386:x86-64"),
    "x86": ("i686-pc-windows-msvc", "i386"),
    "arm64": ("aarch64-pc-windows-msvc", "arm64"),
}

APP_C = """
__declspec(dllimport) const char *qVersion(void);
__declspec(dllimport) int qt_gui_symbol(void);
__declspec(dllimport) int qt_net_symbol(void);
void *__stdcall __delayLoadHelper2(void *d, void **f) { (void)d; return *f; }
int mainCRTStartup(void) { return qVersion() != 0 && qt_gui_symbol() && qt_net_symbol(); }
"""
DLL_C = """
__declspec(dllexport) int qt_gui_symbol(void) { return 1; }
int _DllMainCRTStartup(void *h, unsigned r, void *p) { (void)h; (void)r; (void)p; return 1; }
"""


def _run(*cmd: str, cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


def _implib(work: Path, dll: str, symbol: str, dm: str) -> str:
    stem = dll[:-4]
    (work / f"{stem}.def").write_text(f"LIBRARY {dll}\nEXPORTS\n  {symbol}\n")
    _run("llvm-dlltool", "-m", dm, "-d", f"{stem}.def", "-l", f"{stem}.lib", cwd=work)
    return f"{stem}.lib"


def _build_app(work: Path, arch: str, out: Path) -> Path:
    triple, dm = TARGETS[arch]
    work.mkdir(parents=True, exist_ok=True)
    libs = [
        _implib(work, "Qt6Core.dll", "qVersion", dm),
        _implib(work, "Qt6Gui.dll", "qt_gui_symbol", dm),
        _implib(work, "Qt6Network.dll", "qt_net_symbol", dm),
    ]
    (work / "app.c").write_text(APP_C)
    _run("clang", f"--target={triple}", "-c", "app.c", "-o", "app.obj", cwd=work)
    _run(
        "lld-link",
        "/nologo",
        "/entry:mainCRTStartup",
        "/subsystem:console",
        "/nodefaultlib",
        "/delayload:Qt6Network.dll",
        "app.obj",
        *libs,
        f"/out:{out}",
        cwd=work,
    )
    return out


def _build_dll(work: Path, arch: str, out: Path) -> Path:
    triple, _ = TARGETS[arch]
    work.mkdir(parents=True, exist_ok=True)
    (work / "gui.c").write_text(DLL_C)
    _run("clang", f"--target={triple}", "-c", "gui.c", "-o", "gui.obj", cwd=work)
    _run(
        "lld-link",
        "/nologo",
        "/dll",
        "/noentry",
        "/nodefaultlib",
        "gui.obj",
        f"/out:{out}",
        cwd=work,
    )
    return out


@pytest.mark.parametrize("arch", sorted(TARGETS))
def test_parser_matches_linker_output(tmp_path, arch):
    exe = _build_app(tmp_path / "work", arch, tmp_path / "app.exe")
    info = parse_file(exe)
    assert info.machine == arch
    assert not info.is_dll
    assert [n.lower() for n in info.imports] == ["qt6core.dll", "qt6gui.dll"]
    assert [n.lower() for n in info.delay_imports] == ["qt6network.dll"]
    assert not info.signed
    dll = parse_file(_build_dll(tmp_path / "work", arch, tmp_path / "Qt6Gui.dll"))
    assert dll.is_dll and dll.machine == arch and dll.imports == []


def test_analyzer_on_linker_output_mixed_arch(tmp_path):
    app = tmp_path / "deploy"
    app.mkdir()
    _build_app(tmp_path / "w1", "x64", app / "app.exe")
    _build_dll(tmp_path / "w2", "x86", app / "Qt6Gui.dll")
    result = analyze(app, Options())
    found = {(f.id, f.details.get("dll")) for f in result.findings}
    assert ("QSD001", "Qt6Core.dll") in found
    assert ("QSD003", "Qt6Network.dll") in found
    assert any(f.id == "QSD004" and f.file == "Qt6Gui.dll" for f in result.findings)
    assert any(f.id == "QSD010" for f in result.findings)
