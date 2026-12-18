"""Command line interface: ``qt-ship-doctor check <folder>``.

Exit codes: 0 = nothing at or above --fail-on, 1 = findings at or above
--fail-on, 2 = usage error, unreadable folder or internal error.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .analyzer import Options, analyze
from .findings import RULES, Severity
from .report import render_json, render_markdown, render_text
from .sysdlls import API_SET_PREFIXES, SYSTEM_DLLS

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="qt-ship-doctor",
        description="Static checks for Windows Qt 6 deployment folders.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="analyse a deployment folder")
    c.add_argument("folder", type=Path, help="folder produced by windeployqt (contains the .exe)")
    fmt = c.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="print a JSON report")
    fmt.add_argument("--markdown", action="store_true", help="print a Markdown report (PR comment)")
    c.add_argument("-o", "--output", type=Path, help="write the report to a file instead of stdout")
    c.add_argument(
        "--qml-dir",
        type=Path,
        action="append",
        default=[],
        help="QML source folder to scan for imports (repeatable)",
    )
    c.add_argument(
        "--source-dir",
        type=Path,
        action="append",
        default=[],
        help="source/asset folder scanned for image formats (repeatable)",
    )
    c.add_argument(
        "--search-path",
        type=Path,
        action="append",
        default=[],
        help="extra folder treated like an entry of the developer PATH (repeatable)",
    )
    c.add_argument(
        "--use-env-path",
        action="store_true",
        help="also look up missing DLLs in this machine's PATH to report QSD002",
    )
    c.add_argument(
        "--system-dll",
        action="append",
        default=[],
        metavar="NAME",
        help="treat NAME as provided by the target system (repeatable)",
    )
    c.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="QSDnnn",
        help="ignore a rule id (repeatable or comma separated)",
    )
    c.add_argument(
        "--ignore-module",
        action="append",
        default=[],
        metavar="URI",
        help="QML module provided by the application itself (repeatable)",
    )
    c.add_argument(
        "--assume-vcredist",
        action="store_true",
        help="the installer guarantees the MSVC redistributable (disables QSD030)",
    )
    c.add_argument(
        "--fail-on",
        choices=["error", "warning", "info", "never"],
        default="error",
        help="lowest severity that makes the exit code 1 (default: error)",
    )

    sub.add_parser("rules", help="list rule ids")
    sub.add_parser("system-dlls", help="list DLLs assumed to be provided by Windows")
    return p


def _split(values: list[str]) -> list[str]:
    return [v.strip() for item in values for v in item.split(",") if v.strip()]


def _check(args: argparse.Namespace) -> int:
    folder: Path = args.folder
    if not folder.is_dir():
        print(f"qt-ship-doctor: error: '{folder}' is not a directory", file=sys.stderr)
        return EXIT_USAGE
    for d in [*args.qml_dir, *args.source_dir]:
        if not d.is_dir():
            print(f"qt-ship-doctor: error: '{d}' is not a directory", file=sys.stderr)
            return EXIT_USAGE
    ignore = {i.upper() for i in _split(args.ignore)}
    unknown = sorted(ignore - RULES.keys())
    if unknown:
        print(f"qt-ship-doctor: error: unknown rule id(s): {', '.join(unknown)}", file=sys.stderr)
        return EXIT_USAGE
    search = list(args.search_path)
    if args.use_env_path:
        search += [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    opts = Options(
        qml_dirs=list(args.qml_dir),
        source_dirs=list(args.source_dir),
        search_path=search,
        extra_system_dlls=frozenset(n.lower() for n in _split(args.system_dll)),
        ignore_rules=frozenset(ignore),
        ignore_modules=frozenset(_split(args.ignore_module)),
        assume_vcredist=args.assume_vcredist,
    )
    result = analyze(folder, opts)
    target = folder.as_posix()
    render = render_json if args.json else render_markdown if args.markdown else render_text
    text = render(result, target)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        reconfigure = getattr(sys.stdout, "reconfigure", None)
        if reconfigure is not None:  # legacy Windows consoles cannot print the emojis
            reconfigure(errors="replace")
        sys.stdout.write(text)
    if args.fail_on == "never":
        return EXIT_OK
    threshold = Severity.parse(args.fail_on)
    failing = any(f.severity is not None and f.severity >= threshold for f in result.findings)
    return EXIT_FINDINGS if failing else EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse uses 2 for usage errors, 0 for --help
        return int(exc.code or 0)
    if args.command == "rules":
        for r in RULES.values():
            print(f"{r.id}  {r.severity.label:<8} {r.title}")
        return EXIT_OK
    if args.command == "system-dlls":
        for prefix in API_SET_PREFIXES:
            print(f"{prefix}*")
        for name in sorted(SYSTEM_DLLS):
            print(name)
        return EXIT_OK
    try:
        return _check(args)
    except Exception as exc:  # pragma: no cover - last-resort guard
        print(f"qt-ship-doctor: internal error: {exc!r}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
