"""Docs/code consistency, demo reproducibility and the performance requirement."""

from __future__ import annotations

import importlib.util
import os
import re
import time
from pathlib import Path

from qt_ship_doctor.analyzer import Options, analyze
from qt_ship_doctor.cli import main
from qt_ship_doctor.findings import RULES
from qt_ship_doctor.pewriter import write_pe
from qt_ship_doctor.sysdlls import API_SET_PREFIXES, SYSTEM_DLLS

ROOT = Path(__file__).resolve().parents[1]


def test_rules_doc_matches_catalogue():
    doc = (ROOT / "docs" / "RULES.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| (QSD\d{3}) \| (\w+) \|", doc, re.MULTILINE))
    assert rows == {r.id: r.severity.label for r in RULES.values()}


def test_system_dll_doc_matches_code():
    doc = (ROOT / "docs" / "SYSTEM_DLLS.md").read_text(encoding="utf-8").lower()
    listed = set(re.findall(r"`([\w.-]+\.(?:dll|drv))`", doc))
    assert listed == set(SYSTEM_DLLS)
    assert all(p in doc for p in API_SET_PREFIXES)


def _load_demo():
    spec = importlib.util.spec_from_file_location("demo", ROOT / "examples" / "make_broken_demo.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_demo_is_reproducible_and_report_is_current(tmp_path, capsys, monkeypatch):
    base = tmp_path / "examples"
    _load_demo().generate(base)
    committed = ROOT / "examples"
    for f in sorted(p for p in (base / "broken-app").rglob("*") if p.is_file()):
        rel = f.relative_to(base)
        assert (committed / rel).read_bytes() == f.read_bytes(), rel
    monkeypatch.chdir(tmp_path)
    code = main(
        [
            "check",
            "examples/broken-app",
            "--qml-dir",
            "examples/broken-app-src/qml",
            "--search-path",
            "examples/dev-machine-path",
        ]
    )
    out = capsys.readouterr().out
    assert code == 1
    expected = (committed / "report.txt").read_text(encoding="utf-8")
    assert out == expected
    for rule in ("QSD002", "QSD004", "QSD010", "QSD011", "QSD020", "QSD030", "QSD040", "QSD051"):
        assert rule in out


def test_300_files_analysed_in_under_5_seconds(tmp_path):
    """NFR-1 of docs/SPEC.md."""
    root = tmp_path / "big"
    write_pe(root / "app.exe", signed=True, imports=[f"lib{i:03}.dll" for i in range(150)])
    for i in range(150):
        write_pe(
            root / f"lib{i:03}.dll",
            dll=True,
            signed=True,
            imports=["KERNEL32.dll", f"lib{(i + 1) % 150:03}.dll"],
        )
    for i in range(149):
        (root / "data").mkdir(exist_ok=True)
        (root / "data" / f"file{i}.txt").write_text("x")
    assert sum(len(f) for _, _, f in os.walk(root)) == 300
    start = time.perf_counter()
    result = analyze(root, Options())
    elapsed = time.perf_counter() - start
    assert result.findings == []
    assert elapsed < 5.0, elapsed


def test_test_plan_references_existing_tests():
    plan = (ROOT / "docs" / "TEST_PLAN.md").read_text(encoding="utf-8")
    referenced = set(re.findall(r"`(test_\w+)", plan))
    defined = set()
    for f in (ROOT / "tests").glob("test_*.py"):
        defined |= set(re.findall(r"^def (test_\w+)", f.read_text(encoding="utf-8"), re.M))
    assert referenced and referenced <= defined, referenced - defined
