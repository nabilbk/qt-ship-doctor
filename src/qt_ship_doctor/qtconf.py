"""qt.conf reading and Qt 6 path resolution (approximation).

Model used by Qt Ship Doctor, close to what Qt 6 does for a
windeployqt-style deployment (QtCore DLL next to the executable):

* the application directory is always searched for plugins and QML modules;
* without qt.conf, ``<app>/plugins`` and ``<app>/qml`` are searched too;
* with qt.conf, ``[Paths] Prefix`` (default: app dir) is the base for
  ``Plugins`` (default ``plugins``) and ``QmlImports``/``Qml2Imports``
  (default ``qml``).
"""

from __future__ import annotations

import configparser
import re
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

_ABSOLUTE = re.compile(r"^(?:[A-Za-z]:[\\/]|[\\/])")
CHECKED_KEYS = ("Prefix", "Plugins", "QmlImports", "Qml2Imports")


def is_absolute(value: str) -> bool:
    return bool(_ABSOLUTE.match(value.strip()))


@dataclass
class QtConf:
    path: Path | None
    paths: dict[str, str] = field(default_factory=dict)
    error: str | None = None

    @property
    def present(self) -> bool:
        return self.path is not None


def read_qtconf(app_dir: Path) -> QtConf:
    path = next((p for p in app_dir.iterdir() if p.name.lower() == "qt.conf"), None)
    if path is None:
        return QtConf(path=None)
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        parser.read_string(path.read_text(encoding="utf-8", errors="replace"))
    except configparser.Error as exc:
        return QtConf(path=path, error=str(exc).splitlines()[0])
    paths = dict(parser.items("Paths")) if parser.has_section("Paths") else {}
    return QtConf(path=path, paths=paths)


def _rel(base: Path, value: str) -> Path:
    return base.joinpath(*PureWindowsPath(value.strip()).parts)


def resolve_roots(app_dir: Path, conf: QtConf) -> tuple[list[Path], list[Path]]:
    """Return (plugin roots, QML import roots) that exist or may exist."""
    if not conf.present:
        return [app_dir, app_dir / "plugins"], [app_dir, app_dir / "qml"]
    prefix_v = conf.paths.get("Prefix", ".")
    plugin_roots, qml_roots = [app_dir], [app_dir]
    if is_absolute(prefix_v):
        return plugin_roots, qml_roots
    prefix = _rel(app_dir, prefix_v)
    plugins_v = conf.paths.get("Plugins", "plugins")
    if not is_absolute(plugins_v):
        plugin_roots.append(_rel(prefix, plugins_v))
    qml_v = conf.paths.get("QmlImports", conf.paths.get("Qml2Imports", "qml"))
    if not is_absolute(qml_v):
        qml_roots.append(_rel(prefix, qml_v))
    return plugin_roots, qml_roots
