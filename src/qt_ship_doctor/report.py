"""Text, JSON and Markdown renderers. Output is deterministic (no timings)."""

from __future__ import annotations

import json
import textwrap

from . import __version__
from .analyzer import Result
from .findings import Severity

SCHEMA_VERSION = 1


def _summary(result: Result) -> dict[str, int]:
    return {s.label: result.count(s) for s in (Severity.ERROR, Severity.WARNING, Severity.INFO)}


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(text, width, break_on_hyphens=False, break_long_words=False)


def render_text(result: Result, target: str) -> str:
    s = _summary(result)
    lines = [
        f"Qt Ship Doctor {__version__}",
        f"Target:   {target}",
        f"Binaries: {len(result.binaries)} PE file(s), application architecture: "
        f"{result.app_machine or 'unknown'}",
        "",
    ]
    if not result.findings:
        lines.append("No problem found.")
    for f in result.findings:
        assert f.severity is not None
        head = f"{f.severity.label.upper():<8}{f.id}  "
        body = _wrap(f.message, 100 - len(head)) or [""]
        lines.append(head + body[0])
        pad = " " * len(head)
        lines += [pad + b for b in body[1:]]
        if f.file:
            lines.append(f"{pad}at:  {f.file}")
        fix = _wrap(f.fix, 100 - len(pad) - 5)
        lines.append(f"{pad}fix: {fix[0]}")
        lines += [pad + "     " + x for x in fix[1:]]
        lines.append("")
    lines.append(
        f"Summary: {_plural(s['error'], 'error')}, {_plural(s['warning'], 'warning')}, "
        f"{_plural(s['info'], 'info')}."
    )
    return "\n".join(lines) + "\n"


def render_json(result: Result, target: str) -> str:
    doc = {
        "schema_version": SCHEMA_VERSION,
        "tool": "qt-ship-doctor",
        "version": __version__,
        "target": target,
        "application_architecture": result.app_machine,
        "summary": _summary(result),
        "binaries": [
            {
                "path": b.rel,
                "valid": b.info is not None,
                "error": b.error,
                "machine": b.info.machine if b.info else None,
                "kind": ("exe" if b.is_exe else "dll"),
                "signed": b.info.signed if b.info else None,
                "imports": b.info.imports if b.info else [],
                "delay_imports": b.info.delay_imports if b.info else [],
            }
            for b in result.binaries
        ],
        "findings": [f.to_dict() for f in result.findings],
    }
    return json.dumps(doc, indent=2) + "\n"


_ICON = {
    Severity.ERROR: "\u274c error",
    Severity.WARNING: "\u26a0\ufe0f warning",
    Severity.INFO: "\u2139\ufe0f info",
}


def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(result: Result, target: str) -> str:
    s = _summary(result)
    out = [
        f"## Qt Ship Doctor report: `{_md(target)}`",
        "",
        f"**{_plural(s['error'], 'error')}**, {_plural(s['warning'], 'warning')}, "
        f"{_plural(s['info'], 'info')} on {len(result.binaries)} PE file(s) "
        f"(application: {result.app_machine or 'unknown'}).",
        "",
    ]
    if not result.findings:
        out.append("No problem found. :tada:")
    else:
        out += ["| Severity | Rule | Where | Problem | Fix |", "|---|---|---|---|---|"]
        for f in result.findings:
            assert f.severity is not None
            where = f"`{_md(f.file)}`" if f.file else ""
            out.append(
                f"| {_ICON[f.severity]} | {f.id} | {where} | {_md(f.message)} | {_md(f.fix)} |"
            )
    out += ["", f"<sub>qt-ship-doctor {__version__}, static analysis only.</sub>"]
    return "\n".join(out) + "\n"
