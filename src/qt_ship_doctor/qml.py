"""QML import extraction and qmldir parsing."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# Modules that never need a qmldir on disk.
BUILTIN_MODULES = frozenset({"QML"})

_IMPORT_RE = re.compile(
    r"^[ \t]*import[ \t]+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)"
    r"(?:[ \t]+\d+(?:\.\d+)?)?(?:[ \t]+as[ \t]+\w+)?[ \t]*;?[ \t]*$",
    re.MULTILINE,
)
_IMPORT_RE_BYTES = re.compile(_IMPORT_RE.pattern.encode("ascii"), re.MULTILINE)
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT = re.compile(r"//[^\n]*")


def imports_from_text(text: str) -> list[str]:
    """Return module URIs imported by a QML document (directory/JS imports skipped)."""
    text = _BLOCK_COMMENT.sub("", text)
    text = _LINE_COMMENT.sub("", text)
    return list(dict.fromkeys(m.group(1) for m in _IMPORT_RE.finditer(text)))


def imports_from_binary(data: bytes) -> list[str]:
    """Best effort: find QML sources stored *uncompressed* inside a binary.

    Qt's resource compiler may compress files (zlib/zstd) and qmlcachegen may
    replace sources by bytecode; in those cases nothing is found and the user
    should pass ``--qml-dir``.
    """
    if b"import" not in data:
        return []
    found = []
    for m in _IMPORT_RE_BYTES.finditer(data):
        uri = m.group(1).decode("ascii")
        # Heuristic guard against random strings: QML module URIs start with
        # an upper-case letter in practice (QtQuick, Qt.labs, MyCompany...).
        if uri[0].isupper():
            found.append(uri)
    return list(dict.fromkeys(found))


def uri_to_path(uri: str) -> Path:
    return Path(*uri.split("."))


@dataclass
class Qmldir:
    path: Path
    module: str | None = None
    plugins: list[tuple[str, bool]] = field(default_factory=list)  # (name, optional)


def parse_qmldir(path: Path) -> Qmldir:
    q = Qmldir(path=path)
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = raw.split("#", 1)[0].split()
        if not parts:
            continue
        if parts[0] == "module" and len(parts) >= 2:
            q.module = parts[1]
        elif parts[0] == "plugin" and len(parts) >= 2:
            q.plugins.append((parts[1], False))
        elif parts[:2] == ["optional", "plugin"] and len(parts) >= 3:
            q.plugins.append((parts[2], True))
    return q
