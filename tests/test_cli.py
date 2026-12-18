from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from qt_ship_doctor import __version__
from qt_ship_doctor.cli import main
from qt_ship_doctor.findings import RULES


def run(capsys, *args):
    code = main([str(a) for a in args])
    out, err = capsys.readouterr()
    return code, out, err


def test_exit_0_and_text_on_clean_folder(deploy, capsys):
    deploy.healthy()
    code, out, _ = run(capsys, "check", deploy.root)
    assert code == 0
    assert "No problem found." in out and "Summary: 0 errors, 0 warnings, 0 infos." in out


def test_exit_1_on_errors_with_text_report(deploy, capsys):
    deploy.healthy(exe_imports=["Qt6Svg.dll"])
    code, out, _ = run(capsys, "check", deploy.root)
    assert code == 1
    assert "ERROR   QSD001" in out and "fix:" in out and "1 error," in out


def test_fail_on_levels(deploy, capsys):
    deploy.healthy(modules=("Core", "Gui", "Widgets"))  # only QSD015 (info)
    assert run(capsys, "check", deploy.root)[0] == 0
    assert run(capsys, "check", deploy.root, "--fail-on", "warning")[0] == 0
    assert run(capsys, "check", deploy.root, "--fail-on", "info")[0] == 1
    deploy.healthy(exe_imports=["missing.dll"])
    assert run(capsys, "check", deploy.root, "--fail-on", "never")[0] == 0


def test_json_report(deploy, capsys):
    deploy.healthy(exe_imports=["Qt6Svg.dll"])
    code, out, _ = run(capsys, "check", deploy.root, "--json")
    doc = json.loads(out)
    assert code == 1
    assert doc["schema_version"] == 1 and doc["version"] == __version__
    assert doc["summary"] == {"error": 1, "warning": 0, "info": 0}
    f = doc["findings"][0]
    assert set(f) == {"id", "severity", "title", "message", "file", "fix", "details"}
    assert f["id"] == "QSD001" and f["severity"] == "error"
    exe = next(b for b in doc["binaries"] if b["path"] == "app.exe")
    assert exe["machine"] == "x64" and exe["signed"] is True and exe["kind"] == "exe"


def test_json_lists_invalid_binary(deploy, capsys):
    deploy.healthy()
    deploy.text("broken.dll", "not a pe")
    doc = json.loads(run(capsys, "check", deploy.root, "--json")[1])
    bad = next(b for b in doc["binaries"] if b["path"] == "broken.dll")
    assert bad["valid"] is False and bad["machine"] is None and bad["error"]


def test_markdown_report_escapes_pipes(deploy, capsys):
    deploy.healthy(exe_imports=["we|ird.dll"])
    code, out, _ = run(capsys, "check", deploy.root, "--markdown")
    assert code == 1
    assert out.startswith("## Qt Ship Doctor report")
    assert "| Severity | Rule | Where | Problem | Fix |" in out
    assert "we\\|ird.dll" in out


def test_markdown_clean(deploy, capsys):
    deploy.healthy()
    assert "No problem found." in run(capsys, "check", deploy.root, "--markdown")[1]


def test_output_file(deploy, capsys, tmp_path):
    deploy.healthy()
    out_file = tmp_path / "r.json"
    code, out, _ = run(capsys, "check", deploy.root, "--json", "-o", out_file)
    assert code == 0 and out == ""
    assert json.loads(out_file.read_text())["findings"] == []


def test_usage_errors_exit_2(deploy, capsys, tmp_path):
    deploy.healthy()
    assert run(capsys, "check", tmp_path / "missing")[0] == 2
    assert run(capsys, "check", deploy.root, "--qml-dir", tmp_path / "nope")[0] == 2
    code, _, err = run(capsys, "check", deploy.root, "--ignore", "QSD001,QSD777")
    assert code == 2 and "QSD777" in err
    assert run(capsys, "check", deploy.root, "--json", "--markdown")[0] == 2
    assert run(capsys, "frobnicate")[0] == 2
    assert run(capsys)[0] == 2


def test_help_and_version_exit_0(capsys):
    assert run(capsys, "--help")[0] == 0
    code, out, _ = run(capsys, "--version")
    assert code == 0 and __version__ in out


def test_options_are_forwarded(deploy, capsys, tmp_path):
    deploy.healthy(exe_imports=["nvcuda.dll", "Qt6Extra.dll"])
    devbin = tmp_path / "devbin"
    devbin.mkdir()
    (devbin / "Qt6Extra.dll").write_bytes(b"MZ")
    code, out, _ = run(
        capsys,
        "check",
        deploy.root,
        "--json",
        "--system-dll",
        "nvcuda.dll",
        "--search-path",
        devbin,
    )
    assert [f["id"] for f in json.loads(out)["findings"]] == ["QSD002"]
    code, out, _ = run(capsys, "check", deploy.root, "--ignore", "qsd001", "--ignore", "QSD002")
    assert code == 0


def test_use_env_path(deploy, capsys, tmp_path, monkeypatch):
    deploy.healthy(exe_imports=["Qt6Extra.dll"])
    devbin = tmp_path / "Qt" / "bin"
    devbin.mkdir(parents=True)
    (devbin / "Qt6Extra.dll").write_bytes(b"MZ")
    monkeypatch.setenv("PATH", os.pathsep.join([str(devbin), os.environ.get("PATH", "")]))
    out = run(capsys, "check", deploy.root, "--use-env-path", "--json")[1]
    assert json.loads(out)["findings"][0]["id"] == "QSD002"


def test_qml_and_source_dir_options(deploy, capsys, tmp_path):
    deploy.healthy(modules=("Core", "Gui", "Qml"))
    qml = tmp_path / "qml"
    qml.mkdir()
    (qml / "main.qml").write_text('import Missing.Module\nImage { source: "a.gif" }\n')
    src = tmp_path / "src"
    src.mkdir()
    out = run(
        capsys,
        "check",
        deploy.root,
        "--json",
        "--qml-dir",
        qml,
        "--source-dir",
        src,
        "--assume-vcredist",
        "--ignore-module",
        "Other",
    )[1]
    assert sorted(f["id"] for f in json.loads(out)["findings"]) == ["QSD014", "QSD020"]


def test_rules_and_system_dlls_commands(capsys):
    code, out, _ = run(capsys, "rules")
    assert code == 0 and all(r in out for r in RULES)
    code, out, _ = run(capsys, "system-dlls")
    assert code == 0 and "api-ms-win-*" in out and "kernel32.dll" in out


@pytest.mark.parametrize("module", ["qt_ship_doctor"])
def test_python_dash_m_entry_point(deploy, module):
    deploy.healthy()
    src = Path(__file__).resolve().parents[1] / "src"
    env = {**os.environ, "PYTHONPATH": str(src)}
    proc = subprocess.run(
        [sys.executable, "-m", module, "check", str(deploy.root)],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
