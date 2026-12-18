from __future__ import annotations

from pathlib import Path

import pytest

from qt_ship_doctor.analyzer import Options, Result, analyze
from qt_ship_doctor.pewriter import write_pe

KERNEL = ["KERNEL32.dll", "api-ms-win-crt-runtime-l1-1-0.dll"]


class Deploy:
    """Builds a fake Windows deployment folder under a temporary directory."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def pe(self, rel: str, **kw) -> Path:
        kw.setdefault("dll", rel.lower().endswith(".dll"))
        return write_pe(self.root / rel, **kw)

    def text(self, rel: str, content: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def healthy(self, modules: tuple[str, ...] = ("Core", "Gui"), *, exe_imports=()) -> Deploy:
        """A deployment with no finding: signed exe, Qt DLLs, runtime, qwindows."""
        qt = [f"Qt6{m}.dll" for m in modules]
        self.pe(
            "app.exe",
            signed=True,
            imports=[*qt, "VCRUNTIME140.dll", "MSVCP140.dll", *KERNEL, *exe_imports],
        )
        for m in qt:
            deps = ["Qt6Core.dll"] if m != "Qt6Core.dll" else []
            self.pe(m, signed=True, imports=[*deps, "VCRUNTIME140.dll", *KERNEL])
        self.pe("vcruntime140.dll", signed=True, imports=KERNEL)
        self.pe("msvcp140.dll", signed=True, imports=["vcruntime140.dll", *KERNEL])
        if "Gui" in modules:
            self.pe("platforms/qwindows.dll", signed=True, imports=["Qt6Core.dll", "Qt6Gui.dll"])
        return self

    def analyze(self, **opts) -> Result:
        return analyze(self.root, Options(**opts))


def ids(result: Result) -> list[str]:
    return [f.id for f in result.findings]


@pytest.fixture
def deploy(tmp_path: Path) -> Deploy:
    return Deploy(tmp_path / "app")
