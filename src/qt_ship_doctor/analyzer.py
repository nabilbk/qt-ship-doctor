"""Static analysis of a Windows Qt 6 deployment folder."""

from __future__ import annotations

import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .findings import RULES, Finding, Severity
from .pe import PEError, PEInfo, parse_file
from .qml import BUILTIN_MODULES, imports_from_binary, imports_from_text, parse_qmldir, uri_to_path
from .qtconf import CHECKED_KEYS, QtConf, is_absolute, read_qtconf, resolve_roots
from .sysdlls import is_system_dll

PE_SUFFIXES = (".exe", ".dll")

MSVC_RUNTIME = frozenset(
    {
        "vcruntime140.dll",
        "vcruntime140_1.dll",
        "msvcp140.dll",
        "msvcp140_1.dll",
        "msvcp140_2.dll",
        "msvcp140_atomic_wait.dll",
        "msvcp140_codecvt_ids.dll",
        "concrt140.dll",
        "vccorlib140.dll",
        "vcomp140.dll",
    }
)
DEBUG_RUNTIME = frozenset(
    {
        "vcruntime140d.dll",
        "vcruntime140_1d.dll",
        "msvcp140d.dll",
        "msvcp140_1d.dll",
        "msvcp140_2d.dll",
        "ucrtbased.dll",
        "concrt140d.dll",
        "vcomp140d.dll",
    }
)
# Qt 6 module names (lower case) used to recognise "Qt6<Module>d.dll" debug builds.
QT_MODULES = frozenset(
    {
        "core",
        "gui",
        "widgets",
        "network",
        "qml",
        "qmlmodels",
        "qmlworkerscript",
        "quick",
        "quickcontrols2",
        "quicktemplates2",
        "quicklayouts",
        "quickwidgets",
        "quick3d",
        "sql",
        "svg",
        "svgwidgets",
        "opengl",
        "openglwidgets",
        "multimedia",
        "printsupport",
        "xml",
        "concurrent",
        "charts",
        "serialport",
        "websockets",
        "positioning",
        "location",
        "pdf",
        "shadertools",
        "test",
        "core5compat",
    }
)
_QT_DLL = re.compile(r"^qt6(\w+?)\.dll$")

IMAGE_PLUGINS = {
    "svg": "qsvg",
    "svgz": "qsvg",
    "jpg": "qjpeg",
    "jpeg": "qjpeg",
    "gif": "qgif",
    "webp": "qwebp",
    "ico": "qico",
    "tif": "qtiff",
    "tiff": "qtiff",
    "tga": "qtga",
    "wbmp": "qwbmp",
    "icns": "qicns",
}
_IMAGE_REF = re.compile(r"[\w\-./]+\.(svgz?|jpe?g|gif|webp|ico|tiff?|tga|wbmp|icns)\b", re.I)
_TEXT_SOURCES = (".qml", ".js", ".mjs", ".cpp", ".cc", ".cxx", ".h", ".hpp", ".ui", ".qrc")

VCREDIST_DIR = {
    "x64": "x64",
    "x86": "x86",
    "arm64": "arm64",
}


@dataclass
class Options:
    qml_dirs: list[Path] = field(default_factory=list)
    source_dirs: list[Path] = field(default_factory=list)
    search_path: list[Path] = field(default_factory=list)
    extra_system_dlls: frozenset[str] = frozenset()
    ignore_rules: frozenset[str] = frozenset()
    ignore_modules: frozenset[str] = frozenset()
    assume_vcredist: bool = False


@dataclass
class Binary:
    rel: str
    path: Path
    info: PEInfo | None
    error: str | None = None

    @property
    def is_exe(self) -> bool:
        return self.path.suffix.lower() == ".exe"

    @property
    def name(self) -> str:
        return self.path.name


@dataclass
class Result:
    root: Path
    binaries: list[Binary]
    findings: list[Finding]
    app_machine: str | None
    qt_conf: QtConf | None

    def count(self, severity: Severity) -> int:
        return sum(1 for f in self.findings if f.severity == severity)


def _rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def _walk(root: Path) -> list[Path]:
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for fn in sorted(filenames):
            out.append(Path(dirpath) / fn)
    return out


def _qt_module(name: str) -> tuple[str, bool] | None:
    """'qt6cored.dll' -> ('core', True); 'qt6quick3d.dll' -> ('quick3d', False)."""
    m = _QT_DLL.match(name.lower())
    if not m:
        return None
    mod = m.group(1)
    if mod in QT_MODULES:
        return mod, False
    if mod.endswith("d") and mod[:-1] in QT_MODULES:
        return mod[:-1], True
    return mod, False


class _Analyzer:
    def __init__(self, root: Path, opts: Options) -> None:
        self.root = root.resolve()
        self.opts = opts
        self.findings: list[Finding] = []
        self.files = _walk(self.root)
        self.names_by_dir: dict[Path, set[str]] = defaultdict(set)
        for f in self.files:
            self.names_by_dir[f.parent].add(f.name.lower())
        self.binaries: list[Binary] = []
        for f in self.files:
            if f.suffix.lower() not in PE_SUFFIXES:
                continue
            rel = _rel(self.root, f)
            try:
                self.binaries.append(Binary(rel, f, parse_file(f)))
            except (PEError, OSError) as exc:
                self.binaries.append(Binary(rel, f, None, str(exc)))
        self.valid = [b for b in self.binaries if b.info is not None]
        exes = [b for b in self.valid if b.is_exe]
        exes.sort(key=lambda b: (b.rel.count("/"), b.rel.lower()))
        self.exes = exes
        self.app_dirs = list(dict.fromkeys(b.path.parent for b in exes)) or [self.root]
        self.app_dir = self.app_dirs[0]
        self.all_imports: set[str] = set()
        for b in self.valid:
            assert b.info is not None
            self.all_imports.update(n.lower() for n in b.info.imports + b.info.delay_imports)
        self.qt_conf = read_qtconf(self.app_dir)
        self.plugin_roots, self.qml_roots = resolve_roots(self.app_dir, self.qt_conf)
        self.app_machine: str | None = None

    # -- helpers ----------------------------------------------------------
    def add(self, rule: str, message: str, fix: str, file: str | None = None, **details) -> None:
        if rule not in self.opts.ignore_rules:
            self.findings.append(Finding(rule, message, fix, file, details))

    def has(self, directory: Path, name: str) -> bool:
        return name.lower() in self.names_by_dir.get(directory, set())

    def resolves(self, binary: Binary, dll: str) -> bool:
        dirs = [*self.app_dirs, binary.path.parent]
        return any(self.has(d, dll) for d in dirs)

    def on_search_path(self, dll: str) -> Path | None:
        for d in self.opts.search_path:
            try:
                for entry in d.iterdir():
                    if entry.name.lower() == dll.lower():
                        return entry
            except OSError:
                continue
        return None

    def uses(self, module: str) -> bool:
        return f"qt6{module}.dll" in self.all_imports or f"qt6{module}d.dll" in self.all_imports

    def plugin_files(self, category: str) -> list[Path]:
        out: list[Path] = []
        for root in self.plugin_roots:
            d = root / category
            out += [d / n for n in sorted(self.names_by_dir.get(d, ())) if n.endswith(".dll")]
        return out

    def has_plugin(self, category: str, base: str) -> bool:
        names = {p.name.lower() for p in self.plugin_files(category)}
        return f"{base}.dll" in names or f"{base}d.dll" in names

    def where(self, category: str) -> str:
        return _rel(self.root, self.plugin_roots[0] / category) + "/"

    # -- rules ------------------------------------------------------------
    def run(self) -> Result:
        if not self.exes:
            self.add(
                "QSD000",
                f"No valid .exe found under '{self.root.name}' "
                f"({len(self.binaries)} PE candidates).",
                "Point qt-ship-doctor at the folder produced by windeployqt (the one that "
                "contains your .exe).",
            )
        else:
            self.check_invalid()
            self.check_architecture()
            self.check_imports()
            self.check_debug()
            self.check_plugins()
            self.check_qml()
            self.check_signatures()
            self.check_qtconf()
        self.findings.sort(key=Finding.sort_key)
        return Result(self.root, self.binaries, self.findings, self.app_machine, self.qt_conf)

    def check_invalid(self) -> None:
        for b in self.binaries:
            if b.info is None:
                self.add(
                    "QSD005",
                    f"{b.rel} is not a valid PE image ({b.error}).",
                    "Re-copy the file from the Qt/compiler installation; it may be truncated, "
                    "a placeholder or a Git LFS pointer.",
                    b.rel,
                    error=b.error,
                )

    def check_architecture(self) -> None:
        machines = Counter(b.info.machine for b in self.exes if b.info)
        expected = machines.most_common(1)[0][0]
        self.app_machine = expected
        ref = next(b for b in self.exes if b.info and b.info.machine == expected)
        for b in self.valid:
            assert b.info is not None
            if b.info.machine != expected:
                self.add(
                    "QSD004",
                    f"{b.rel} is {b.info.machine} but {ref.rel} is {expected}; Windows will "
                    f"refuse to load it.",
                    f"Replace {b.name} with the {expected} build from the same Qt kit/compiler "
                    f"as the application.",
                    b.rel,
                    machine=b.info.machine,
                    expected=expected,
                )

    def check_imports(self) -> None:
        missing: dict[str, list[str]] = defaultdict(list)
        missing_delay: dict[str, list[str]] = defaultdict(list)
        for b in self.valid:
            assert b.info is not None
            for target, names in ((missing, b.info.imports), (missing_delay, b.info.delay_imports)):
                for dll in names:
                    low = dll.lower()
                    if is_system_dll(low, self.opts.extra_system_dlls) or low in DEBUG_RUNTIME:
                        continue
                    if not self.resolves(b, dll):
                        target[dll].append(b.rel)
        runtime: dict[str, list[str]] = {}
        for dll, importers in sorted(missing.items(), key=lambda kv: kv[0].lower()):
            if dll.lower() in MSVC_RUNTIME:
                runtime[dll] = importers
                continue
            by = _importers_text(importers)
            found = self.on_search_path(dll)
            if found is not None:
                self.add(
                    "QSD002",
                    f"{dll} is imported by {by} and is not in the deployment; on this machine it "
                    f"is only found through PATH ({found.parent.as_posix()}), so it will be "
                    f"missing on a clean machine.",
                    f"Copy {dll} next to the executable (windeployqt does this for Qt DLLs) and "
                    f"re-test with a PATH that does not contain your Qt or compiler bin folders.",
                    importers[0],
                    dll=dll,
                    importers=importers,
                    found_at=found.as_posix(),
                )
            else:
                self.add(
                    "QSD001",
                    f"{dll} is imported by {by} but is not in the deployment.",
                    _missing_fix(dll),
                    importers[0],
                    dll=dll,
                    importers=importers,
                )
        for dll, importers in sorted(missing_delay.items(), key=lambda kv: kv[0].lower()):
            self.add(
                "QSD003",
                f"{dll} is delay-loaded by {_importers_text(importers)} but is not in the "
                f"deployment; the application will crash when that code path is first used.",
                f"Ship {dll} next to the executable, or make sure the feature using it is "
                f"never reached.",
                importers[0],
                dll=dll,
                importers=importers,
            )
        if runtime and not self.opts.assume_vcredist:
            arch = VCREDIST_DIR.get(self.app_machine or "x64", "x64")
            names = sorted(runtime, key=str.lower)
            importers = sorted({i for v in runtime.values() for i in v})
            self.add(
                "QSD030",
                f"MSVC runtime DLL(s) {', '.join(names)} are imported by "
                f"{_importers_text(importers)} but not shipped; a clean Windows install does "
                f"not provide them.",
                f"Run vc_redist.{arch}.exe from your installer (windeployqt copies it with "
                f"--compiler-runtime), or copy the app-local DLLs from "
                f"VC\\Redist\\MSVC\\<version>\\{arch}\\Microsoft.VC143.CRT. If your installer "
                f"already guarantees the redistributable, use --assume-vcredist.",
                importers[0],
                dlls=names,
                importers=importers,
            )

    def check_debug(self) -> None:
        for b in self.valid:
            assert b.info is not None
            bad = []
            for dll in b.info.imports + b.info.delay_imports:
                mod = _qt_module(dll)
                if dll.lower() in DEBUG_RUNTIME or (mod is not None and mod[1]):
                    bad.append(dll)
            if bad:
                self.add(
                    "QSD031",
                    f"{b.rel} is linked against debug libraries ({', '.join(bad)}); the debug "
                    f"MSVC runtime is not redistributable and is absent on client machines.",
                    "Build and deploy the Release (or RelWithDebInfo) configuration.",
                    b.rel,
                    debug_imports=bad,
                )

    def check_plugins(self) -> None:
        if self.uses("gui") and not self.has_plugin("platforms", "qwindows"):
            self.add(
                "QSD010",
                "Qt6Gui is used but platforms/qwindows.dll was not found; the application "
                'will stop with "no Qt platform plugin could be initialized".',
                "Copy plugins/platforms/qwindows.dll from your Qt kit to "
                f"{self.where('platforms')} "
                "(windeployqt does it).",
                "platforms/qwindows.dll",
                searched=[_rel(self.root, r / "platforms") for r in self.plugin_roots],
            )
        if self.uses("network"):
            schannel = self.has_plugin("tls", "qschannelbackend")
            openssl = self.has_plugin("tls", "qopensslbackend")
            if not (schannel or openssl):
                self.add(
                    "QSD011",
                    "Qt6Network is used but no TLS backend (tls/qschannelbackend.dll or "
                    "tls/qopensslbackend.dll) is shipped; HTTPS requests will fail, often "
                    "without a visible error.",
                    f"Copy plugins/tls/qschannelbackend.dll to {self.where('tls')} "
                    "(Schannel uses the Windows certificate store, no OpenSSL needed).",
                    "tls/",
                )
            elif openssl and not schannel and not self._has_openssl_libs():
                self.add(
                    "QSD012",
                    "tls/qopensslbackend.dll is the only TLS backend but OpenSSL 3 "
                    "(libssl-3*.dll, libcrypto-3*.dll) is not shipped.",
                    "Ship libssl-3-x64.dll and libcrypto-3-x64.dll next to the executable, or "
                    "also ship tls/qschannelbackend.dll.",
                    "tls/qopensslbackend.dll",
                )
        if self.uses("sql") and not self.plugin_files("sqldrivers"):
            self.add(
                "QSD013",
                "Qt6Sql is used but sqldrivers/ contains no driver; QSqlDatabase::addDatabase() "
                'will report "Driver not loaded".',
                f"Copy the driver you use (e.g. plugins/sqldrivers/qsqlite.dll) to "
                f"{self.where('sqldrivers')}.",
                "sqldrivers/",
            )
        if self.uses("gui"):
            self.check_imageformats()
        if self.uses("widgets") and not (
            self.has_plugin("styles", "qmodernwindowsstyle")
            or self.has_plugin("styles", "qwindowsvistastyle")
        ):
            self.add(
                "QSD015",
                "Qt6Widgets is used but no native Windows style plugin is shipped; widgets will "
                "use a different look than on the developer machine.",
                f"Copy plugins/styles/qmodernwindowsstyle.dll (Qt >= 6.7) or "
                f"qwindowsvistastyle.dll to {self.where('styles')}.",
                "styles/",
            )

    def _has_openssl_libs(self) -> bool:
        names = set().union(*(self.names_by_dir.get(d, set()) for d in self.app_dirs))
        ssl = any(n.startswith("libssl-3") and n.endswith(".dll") for n in names)
        crypto = any(n.startswith("libcrypto-3") and n.endswith(".dll") for n in names)
        return ssl and crypto

    def check_imageformats(self) -> None:
        module_dirs = {f.parent for f in self.files if f.name.lower() == "qmldir"}
        evidence: dict[str, list[str]] = defaultdict(list)
        plugin_dirs = {r / c for r in self.plugin_roots for c in ("imageformats", "iconengines")}

        def note(ext: str, where: str) -> None:
            plugin = IMAGE_PLUGINS[ext.lower()]
            if len(evidence[plugin]) < 3 and where not in evidence[plugin]:
                evidence[plugin].append(where)

        for f in self.files:
            ext = f.suffix.lower().lstrip(".")
            if ext in IMAGE_PLUGINS and not (set(f.parents) & (module_dirs | plugin_dirs)):
                note(ext, _rel(self.root, f))
        for src_root in [*self.opts.source_dirs, *self.opts.qml_dirs]:
            for f in _walk(src_root):
                ext = f.suffix.lower().lstrip(".")
                where = f"{src_root.as_posix()}/{_rel(src_root, f)}"
                if ext in IMAGE_PLUGINS:
                    note(ext, where)
                elif f.suffix.lower() in _TEXT_SOURCES:
                    text = f.read_text(encoding="utf-8", errors="replace")
                    for m in _IMAGE_REF.finditer(text):
                        note(m.group(1), f"{where} ({m.group(0)})")
        for plugin, where in sorted(evidence.items()):
            if not self.has_plugin("imageformats", plugin):
                self.add(
                    "QSD014",
                    f"Images needing imageformats/{plugin}.dll are used ({', '.join(where)}) "
                    f"but the plugin is not shipped; they will not be displayed.",
                    f"Copy plugins/imageformats/{plugin}.dll to {self.where('imageformats')}"
                    + (" (it also needs Qt6Svg.dll)." if plugin == "qsvg" else "."),
                    f"imageformats/{plugin}.dll",
                    evidence=where,
                )

    def check_qml(self) -> None:
        if not (self.uses("qml") or self.uses("quick")):
            return
        local_modules: set[str] = set(self.opts.ignore_modules)
        importers: dict[str, list[str]] = defaultdict(list)
        for qroot in self.opts.qml_dirs:
            for f in _walk(qroot):
                if f.name == "qmldir":
                    mod = parse_qmldir(f).module
                    if mod:
                        local_modules.add(mod)
                elif f.suffix.lower() == ".qml":
                    text = f.read_text(encoding="utf-8", errors="replace")
                    for uri in imports_from_text(text):
                        importers[uri].append(f"{qroot.as_posix()}/{_rel(qroot, f)}")
        for b in self.valid:
            if _qt_module(b.name) is not None:
                continue  # Qt's own DLLs embed no application QML
            for uri in imports_from_binary(b.path.read_bytes()):
                importers[uri].append(f"{b.rel} (embedded)")
        if not importers:
            self.add(
                "QSD022",
                "The application uses Qt QML/Quick but no QML source was found to check its "
                "imports (sources are probably compiled or compressed in resources).",
                "Run again with --qml-dir <your QML source folder>.",
                self.exes[0].rel,
            )
        for uri in sorted(importers):
            if uri in BUILTIN_MODULES or uri in local_modules:
                continue
            rel_dir = uri_to_path(uri)
            if any((r / rel_dir / "qmldir").is_file() for r in self.qml_roots):
                continue
            who = importers[uri]
            self.add(
                "QSD020",
                f"QML module {uri} is imported by {_importers_text(who)} but "
                f"{rel_dir.as_posix()}/qmldir is not deployed; the window will stay empty "
                f"(\"module '{uri}' is not installed\").",
                f"Run windeployqt with --qmldir <your QML sources> or copy "
                f"qml/{rel_dir.as_posix()}/ from your Qt kit to "
                f"{_rel(self.root, self.qml_roots[-1]) or '.'}/.",
                who[0],
                module=uri,
                importers=who,
            )
        self.check_qmldir_plugins()

    def check_qmldir_plugins(self) -> None:
        for f in self.files:
            if f.name.lower() != "qmldir":
                continue
            q = parse_qmldir(f)
            for name, optional in q.plugins:
                if optional:
                    continue
                if any(self.has(f.parent, n) for n in (f"{name}.dll", f"{name}d.dll")):
                    continue
                rel = _rel(self.root, f)
                self.add(
                    "QSD021",
                    f"{rel} declares plugin {name} but {name}.dll is not next to it; importing "
                    f"{q.module or 'this module'} will fail.",
                    f"Copy {name}.dll from the same module folder of your Qt kit.",
                    rel,
                    module=q.module,
                    plugin=name,
                )

    def check_signatures(self) -> None:
        unsigned_dlls = []
        for b in self.valid:
            assert b.info is not None
            if b.info.signed:
                continue
            if b.is_exe:
                self.add(
                    "QSD040",
                    f"{b.rel} has no Authenticode signature; SmartScreen and some antivirus "
                    f"products will warn or block it on client machines.",
                    "Sign it with signtool sign /fd SHA256 /tr <timestamp-url> /td SHA256 "
                    "(an Authenticode code-signing certificate is required).",
                    b.rel,
                )
            else:
                unsigned_dlls.append(b.rel)
        if unsigned_dlls:
            self.add(
                "QSD041",
                f"{len(unsigned_dlls)} DLL(s) have no Authenticode signature "
                f"({_importers_text(unsigned_dlls)}).",
                "Sign your own DLLs; for third-party DLLs, prefer the vendor's signed builds.",
                unsigned_dlls[0],
                files=unsigned_dlls,
            )

    def check_qtconf(self) -> None:
        conf = self.qt_conf
        if conf is None or conf.path is None:
            return
        rel = _rel(self.root, conf.path)
        if conf.error:
            self.add(
                "QSD052",
                f"{rel} cannot be parsed: {conf.error}.",
                "qt.conf is an INI file; start it with a [Paths] section.",
                rel,
            )
            return
        prefix_v = conf.paths.get("Prefix", ".")
        for key, value in conf.paths.items():
            if is_absolute(value):
                self.add(
                    "QSD051",
                    f"{rel}: {key}={value} is an absolute path; it only exists on the build "
                    f"machine.",
                    f"Use a path relative to the executable (e.g. {_relative_hint(key)}) and "
                    f"ship that folder, or remove the {key} entry.",
                    rel,
                    key=key,
                    value=value,
                )
                continue
            if key not in CHECKED_KEYS:
                continue
            base = (
                self.app_dir
                if key == "Prefix" or is_absolute(prefix_v)
                else (self.app_dir.joinpath(*Path(prefix_v.replace("\\", "/")).parts))
            )
            target = base.joinpath(*Path(value.replace("\\", "/")).parts)
            if not target.is_dir():
                self.add(
                    "QSD050",
                    f"{rel}: {key}={value} resolves to {_rel_or_abs(self.root, target)}, which "
                    f"does not exist in the deployment.",
                    f"Create that folder with the expected content or fix {key} in qt.conf.",
                    rel,
                    key=key,
                    value=value,
                )


def _relative_hint(key: str) -> str:
    return {
        "Prefix": "Prefix=.",
        "Plugins": "Plugins=plugins",
        "QmlImports": "QmlImports=qml",
        "Qml2Imports": "Qml2Imports=qml",
    }.get(key, f"{key}={key.lower()}")


def _rel_or_abs(root: Path, p: Path) -> str:
    try:
        return p.resolve().relative_to(root).as_posix() or "."
    except ValueError:
        return str(p)


def _importers_text(items: list[str], limit: int = 3) -> str:
    shown = ", ".join(items[:limit])
    return shown + (f" (+{len(items) - limit} more)" if len(items) > limit else "")


def _missing_fix(dll: str) -> str:
    mod = _qt_module(dll)
    if mod is not None:
        return (
            f"Copy {dll} from your Qt kit's bin folder next to the executable, or run "
            f"windeployqt on the executable."
        )
    return f"Ship {dll} next to the executable (check the vendor's redistribution terms)."


def analyze(root: Path | str, options: Options | None = None) -> Result:
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    return _Analyzer(root, options or Options()).run()


__all__ = ["RULES", "Options", "Result", "analyze"]
