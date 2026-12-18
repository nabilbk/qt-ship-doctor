#!/usr/bin/env python3
"""Line coverage with the standard library only (Python >= 3.12, sys.monitoring).

Fallback for environments where coverage.py / pytest-cov cannot be installed.
CI uses pytest-cov; this tool gives a comparable *line* coverage figure
(no branch coverage). Lines marked ``# pragma: no cover`` and the block they
open are excluded, like coverage.py does.

Usage: python tools/stdlib_coverage.py [--fail-under N] [pytest args...]
"""

from __future__ import annotations

import sys
import types
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "qt_ship_doctor"


def executable_lines(path: Path) -> set[int]:
    source = path.read_text(encoding="utf-8")
    lines: set[int] = set()
    todo = [compile(source, str(path), "exec")]
    while todo:
        code = todo.pop()
        lines.update(ln for _, _, ln in code.co_lines() if ln)
        todo.extend(c for c in code.co_consts if isinstance(c, types.CodeType))
    return lines - excluded_lines(source)


def excluded_lines(source: str) -> set[int]:
    out: set[int] = set()
    rows = source.splitlines()
    i = 0
    while i < len(rows):
        if "pragma: no cover" in rows[i]:
            indent = len(rows[i]) - len(rows[i].lstrip())
            out.add(i + 1)
            j = i + 1
            while j < len(rows) and (
                not rows[j].strip() or len(rows[j]) - len(rows[j].lstrip()) > indent
            ):
                out.add(j + 1)
                j += 1
            i = j
        else:
            i += 1
    return out


def main(argv: list[str]) -> int:
    fail_under = 0.0
    if argv[:1] == ["--fail-under"]:
        fail_under, argv = float(argv[1]), argv[2:]
    sys.path.insert(0, str(ROOT / "src"))
    import pytest

    mon = sys.monitoring
    tool = mon.COVERAGE_ID
    hits: dict[str, set[int]] = defaultdict(set)
    prefix = str(PKG)

    def on_line(code: types.CodeType, line: int) -> object:
        if code.co_filename.startswith(prefix):
            hits[code.co_filename].add(line)
        return mon.DISABLE

    mon.use_tool_id(tool, "stdlib-coverage")
    mon.register_callback(tool, mon.events.LINE, on_line)
    mon.set_events(tool, mon.events.LINE)
    try:
        rc = pytest.main(["-p", "no:cacheprovider", *argv])
    finally:
        mon.set_events(tool, 0)
        mon.free_tool_id(tool)

    total_exec = total_hit = 0
    print(f"\n{'file':<42}{'lines':>7}{'miss':>7}{'cover':>8}")
    for path in sorted(PKG.glob("*.py")):
        exe = executable_lines(path)
        hit = exe & hits.get(str(path), set())
        total_exec += len(exe)
        total_hit += len(hit)
        pct = 100.0 * len(hit) / len(exe) if exe else 100.0
        missing = sorted(exe - hit)
        print(f"{path.relative_to(ROOT).as_posix():<42}{len(exe):>7}{len(missing):>7}{pct:>7.1f}%")
        if missing:
            print(f"    missing lines: {', '.join(map(str, missing))}")
    pct = 100.0 * total_hit / total_exec
    print(f"{'TOTAL':<42}{total_exec:>7}{total_exec - total_hit:>7}{pct:>7.1f}%")
    if rc == 0 and pct < fail_under:
        print(f"coverage {pct:.1f}% is below --fail-under {fail_under}")
        return 2
    return int(rc)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
