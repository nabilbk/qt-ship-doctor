"""One nominal and at least one failing case per rule (see docs/TEST_PLAN.md)."""

from __future__ import annotations

import pytest
from conftest import KERNEL, ids

from qt_ship_doctor.analyzer import analyze
from qt_ship_doctor.findings import RULES, Finding, Severity


def by_id(result, rule):
    return [f for f in result.findings if f.id == rule]


# --- baseline ------------------------------------------------------------------


def test_healthy_deployment_has_no_finding(deploy):
    result = deploy.healthy().analyze()
    assert result.findings == []
    assert result.app_machine == "x64"


def test_not_a_directory_raises(tmp_path):
    with pytest.raises(NotADirectoryError):
        analyze(tmp_path / "nope")


def test_finding_rejects_unknown_rule():
    with pytest.raises(KeyError):
        Finding("QSD999", "m", "f")


def test_findings_sorted_by_severity(deploy):
    deploy.pe("app.exe", imports=["Qt6Core.dll"])  # unsigned + missing
    sev = [f.severity for f in deploy.analyze().findings]
    assert sev == sorted(sev, reverse=True)


# --- QSD000 / QSD005 -------------------------------------------------------------


def test_qsd000_no_executable(deploy):
    deploy.pe("Qt6Core.dll", imports=KERNEL)
    assert ids(deploy.analyze()) == ["QSD000"]


def test_qsd005_invalid_pe(deploy):
    deploy.healthy()
    deploy.text("Qt6Svg.dll", "version https://git-lfs.github.com/spec/v1\n")
    f = by_id(deploy.analyze(), "QSD005")
    assert len(f) == 1 and f[0].file == "Qt6Svg.dll"


# --- QSD001 / QSD002 / QSD003 : import graph ----------------------------------------


def test_qsd001_missing_qt_dll_reports_all_importers(deploy):
    deploy.healthy(exe_imports=["Qt6Network.dll"])
    deploy.pe("platforms/qwindows.dll", signed=True, imports=["Qt6Core.dll", "Qt6Network.dll"])
    f = by_id(deploy.analyze(), "QSD001")
    assert len(f) == 1
    assert f[0].details["dll"] == "Qt6Network.dll"
    assert f[0].details["importers"] == ["app.exe", "platforms/qwindows.dll"]
    assert "windeployqt" in f[0].fix


def test_qsd001_non_qt_dll_has_generic_fix(deploy):
    deploy.healthy(exe_imports=["libfoo.dll"])
    f = by_id(deploy.analyze(), "QSD001")[0]
    assert f.details["dll"] == "libfoo.dll" and "vendor" in f.fix


def test_import_resolution_is_case_insensitive(deploy):
    deploy.healthy(exe_imports=["QT6CORE.DLL"])
    assert deploy.analyze().findings == []


def test_plugin_dependencies_resolve_from_app_dir(deploy):
    deploy.healthy()
    deploy.pe("imageformats/qsvg.dll", signed=True, imports=["Qt6Svg.dll", "Qt6Gui.dll"])
    deploy.pe("Qt6Svg.dll", signed=True, imports=["Qt6Core.dll"])
    assert deploy.analyze().findings == []


def test_system_and_api_set_dlls_are_never_missing(deploy):
    deploy.healthy(
        exe_imports=[
            "USER32.dll",
            "d3d11.dll",
            "api-ms-win-core-synch-l1-2-0.dll",
            "ext-ms-win-ntuser-window-l1-1-0.dll",
            "winspool.drv",
        ]
    )
    assert deploy.analyze().findings == []


def test_extra_system_dll_option(deploy):
    deploy.healthy(exe_imports=["nvcuda.dll"])
    assert "QSD001" in ids(deploy.analyze())
    assert deploy.analyze(extra_system_dlls=frozenset({"nvcuda.dll"})).findings == []


def test_qsd002_dll_only_on_developer_path(deploy, tmp_path):
    deploy.healthy(exe_imports=["Qt6Quick.dll"])
    devbin = tmp_path / "Qt" / "bin"
    devbin.mkdir(parents=True)
    (devbin / "Qt6Quick.dll").write_bytes(b"MZ")
    result = deploy.analyze(search_path=[tmp_path / "does-not-exist", devbin])
    f = by_id(result, "QSD002")
    assert len(f) == 1 and "QSD001" not in ids(result)
    assert f[0].details["found_at"].endswith("Qt6Quick.dll")


def test_qsd003_missing_delay_loaded_dll_is_a_warning(deploy):
    deploy.healthy()
    deploy.pe(
        "app.exe",
        signed=True,
        imports=["Qt6Core.dll", "Qt6Gui.dll", "VCRUNTIME140.dll"],
        delay_imports=["Qt6Network.dll", "WS2_32.dll"],
    )
    f = by_id(deploy.analyze(), "QSD003")
    assert len(f) == 1 and f[0].severity is Severity.WARNING
    assert f[0].details["dll"] == "Qt6Network.dll"


# --- QSD004 : architecture ----------------------------------------------------------


def test_qsd004_dll_of_other_architecture(deploy):
    deploy.healthy()
    deploy.pe("Qt6Gui.dll", machine="x86", signed=True, imports=["Qt6Core.dll"])
    f = by_id(deploy.analyze(), "QSD004")
    assert [x.file for x in f] == ["Qt6Gui.dll"]
    assert f[0].details == {"machine": "x86", "expected": "x64"}


@pytest.mark.parametrize("arch", ["x86", "arm64"])
def test_consistent_non_x64_app_is_fine(deploy, arch):
    deploy.pe("app.exe", machine=arch, signed=True, imports=["Qt6Core.dll", *KERNEL])
    deploy.pe("Qt6Core.dll", machine=arch, signed=True, imports=KERNEL)
    result = deploy.analyze()
    assert result.findings == [] and result.app_machine == arch


# --- QSD010..QSD015 : Qt plugins -----------------------------------------------------


def test_qsd010_missing_qwindows(deploy):
    deploy.healthy()
    (deploy.root / "platforms" / "qwindows.dll").unlink()
    deploy.pe("platforms/qoffscreen.dll", signed=True, imports=["Qt6Core.dll"])
    f = by_id(deploy.analyze(), "QSD010")
    assert len(f) == 1 and f[0].severity is Severity.ERROR


def test_qsd010_qwindows_found_under_plugins_subdir(deploy):
    deploy.healthy()
    (deploy.root / "platforms" / "qwindows.dll").rename(deploy.root / "x.bin")
    deploy.pe("plugins/platforms/qwindows.dll", signed=True, imports=["Qt6Gui.dll"])
    assert "QSD010" not in ids(deploy.analyze())


def test_qsd010_not_required_for_console_app(deploy):
    deploy.healthy(modules=("Core",))
    assert deploy.analyze().findings == []


def _network_app(deploy):
    deploy.healthy(modules=("Core", "Gui", "Network"))
    return deploy


def test_qsd011_no_tls_backend(deploy):
    f = by_id(_network_app(deploy).analyze(), "QSD011")
    assert len(f) == 1 and f[0].file == "tls/"


def test_qsd011_satisfied_by_schannel(deploy):
    _network_app(deploy).pe("tls/qschannelbackend.dll", signed=True, imports=["Qt6Network.dll"])
    assert deploy.analyze().findings == []


def test_qsd012_openssl_backend_without_openssl(deploy):
    _network_app(deploy).pe("tls/qopensslbackend.dll", signed=True, imports=["Qt6Network.dll"])
    assert ids(deploy.analyze()) == ["QSD012"]
    deploy.pe("libssl-3-x64.dll", signed=True, imports=KERNEL)
    deploy.pe("libcrypto-3-x64.dll", signed=True, imports=KERNEL)
    assert deploy.analyze().findings == []


def test_qsd013_sql_without_driver(deploy):
    deploy.healthy(modules=("Core", "Gui", "Sql"))
    assert ids(deploy.analyze()) == ["QSD013"]
    deploy.pe("sqldrivers/qsqlite.dll", signed=True, imports=["Qt6Sql.dll"])
    assert deploy.analyze().findings == []


def test_qsd014_image_formats_from_sources_and_deployment(deploy, tmp_path):
    deploy.healthy()
    src = tmp_path / "src"
    (src / "ui").mkdir(parents=True)
    (src / "ui" / "main.cpp").write_text('QPixmap p(":/img/photo.JPG");\n')
    (src / "logo.webp").write_bytes(b"RIFF")
    deploy.text("assets/icon.svg", "<svg/>")
    result = deploy.analyze(source_dirs=[src])
    plugins = sorted(f.file for f in by_id(result, "QSD014"))
    assert plugins == ["imageformats/qjpeg.dll", "imageformats/qsvg.dll", "imageformats/qwebp.dll"]
    svg = next(f for f in by_id(result, "QSD014") if "qsvg" in f.file)
    assert "Qt6Svg.dll" in svg.fix


def test_qsd014_satisfied_and_ignores_qml_module_assets(deploy):
    deploy.healthy()
    deploy.text("qml/QtQuick/Controls/qmldir", "module QtQuick.Controls\n")
    deploy.text("qml/QtQuick/Controls/images/arrow.svg", "<svg/>")  # module-internal
    deploy.text("splash.png", "png is built in")
    assert "QSD014" not in ids(deploy.analyze())
    deploy.text("photo.jpeg", "x")
    assert "QSD014" in ids(deploy.analyze())
    deploy.pe("imageformats/qjpeg.dll", signed=True, imports=["Qt6Gui.dll"])
    assert "QSD014" not in ids(deploy.analyze())


def test_qsd015_widgets_without_windows_style(deploy):
    deploy.healthy(modules=("Core", "Gui", "Widgets"))
    f = by_id(deploy.analyze(), "QSD015")
    assert len(f) == 1 and f[0].severity is Severity.INFO
    deploy.pe("styles/qmodernwindowsstyle.dll", signed=True, imports=["Qt6Widgets.dll"])
    assert deploy.analyze().findings == []


# --- QSD020..QSD022 : QML -----------------------------------------------------------


def _qml_app(deploy, payload=b""):
    deploy.healthy(modules=("Core", "Gui", "Qml", "Quick"))
    if payload:
        deploy.pe(
            "app.exe",
            signed=True,
            payload=payload,
            imports=["Qt6Core.dll", "Qt6Gui.dll", "Qt6Qml.dll", "Qt6Quick.dll", "VCRUNTIME140.dll"],
        )
    deploy.text("qml/QtQuick/qmldir", "module QtQuick\nplugin qtquick2plugin\n")
    deploy.pe("qml/QtQuick/qtquick2plugin.dll", signed=True, imports=["Qt6Quick.dll"])
    return deploy


def test_qsd020_missing_module_from_qml_dir(deploy, tmp_path):
    _qml_app(deploy)
    qml = tmp_path / "qmlsrc"
    qml.mkdir()
    (qml / "Main.qml").write_text(
        "// import Commented.Out\nimport QtQuick 2.15\nimport QtQuick.Controls as C\n"
        'import "components"\nimport "util.js" as Util\nimport QML\n'
        "/* import Also.Commented */\nItem {}\n"
    )
    f = by_id(deploy.analyze(qml_dirs=[qml]), "QSD020")
    assert [x.details["module"] for x in f] == ["QtQuick.Controls"]
    assert f[0].file.endswith("qmlsrc/Main.qml")


def test_qsd020_embedded_qml_is_scanned(deploy):
    _qml_app(deploy, payload=b"\x00junk\nimport QtQuick\nimport Qt.labs.platform\nimport lower\n")
    f = by_id(deploy.analyze(), "QSD020")
    assert [x.details["module"] for x in f] == ["Qt.labs.platform"]
    assert f[0].file == "app.exe (embedded)"


def test_qml_modules_found_in_app_dir_and_local_modules_skipped(deploy, tmp_path):
    _qml_app(deploy)
    deploy.text("QtQuick/Window/qmldir", "module QtQuick.Window\n")  # windeployqt Qt5-style
    qml = tmp_path / "src"
    (qml / "MyApp").mkdir(parents=True)
    (qml / "MyApp" / "qmldir").write_text("module MyApp\nMain 1.0 Main.qml\n")
    (qml / "MyApp" / "Main.qml").write_text(
        "import QtQuick\nimport QtQuick.Window\nimport MyApp\nimport Vendor.Charts\nItem{}\n"
    )
    assert ids(deploy.analyze(qml_dirs=[qml], ignore_modules=frozenset({"Vendor.Charts"}))) == []


def test_qsd021_qmldir_plugin_missing_but_optional_ok(deploy):
    _qml_app(deploy, payload=b"import QtQuick\n")
    deploy.text(
        "qml/QtQuick/Layouts/qmldir",
        "module QtQuick.Layouts\nplugin qquicklayoutsplugin  # comment\n",
    )
    deploy.text("qml/QtQuick/Shapes/qmldir", "module QtQuick.Shapes\noptional plugin qmlshapes\n")
    f = by_id(deploy.analyze(), "QSD021")
    assert [x.details["plugin"] for x in f] == ["qquicklayoutsplugin"]


def test_qsd022_quick_app_without_qml_sources(deploy):
    _qml_app(deploy)
    f = by_id(deploy.analyze(), "QSD022")
    assert len(f) == 1 and f[0].severity is Severity.INFO


# --- QSD030 / QSD031 : MSVC runtime ----------------------------------------------------


def test_qsd030_msvc_runtime_not_shipped(deploy):
    deploy.healthy()
    (deploy.root / "vcruntime140.dll").unlink()
    (deploy.root / "msvcp140.dll").unlink()
    f = by_id(deploy.analyze(), "QSD030")
    assert len(f) == 1 and f[0].details["dlls"] == ["MSVCP140.dll", "VCRUNTIME140.dll"]
    assert "vc_redist.x64.exe" in f[0].fix
    assert "QSD001" not in ids(deploy.analyze())
    assert deploy.analyze(assume_vcredist=True).findings == []


def test_qsd030_uses_application_architecture(deploy):
    deploy.pe("app.exe", machine="arm64", signed=True, imports=["VCRUNTIME140.dll"])
    assert "vc_redist.arm64.exe" in by_id(deploy.analyze(), "QSD030")[0].fix


def test_qsd031_debug_build(deploy):
    deploy.pe(
        "app.exe", signed=True, imports=["Qt6Cored.dll", "VCRUNTIME140D.dll", "ucrtbased.dll"]
    )
    deploy.pe("Qt6Cored.dll", signed=True, imports=["VCRUNTIME140D.dll"])
    result = deploy.analyze()
    f = by_id(result, "QSD031")
    assert [x.file for x in f] == ["Qt6Cored.dll", "app.exe"]
    assert "QSD001" not in ids(result)  # debug runtime is reported once, as QSD031


def test_quick3d_is_not_mistaken_for_debug(deploy):
    deploy.healthy(modules=("Core", "Gui", "Quick3D"))
    assert "QSD031" not in ids(deploy.analyze())


# --- QSD040 / QSD041 : signatures --------------------------------------------------------


def test_qsd040_qsd041_unsigned_binaries(deploy):
    deploy.healthy()
    deploy.pe("app.exe", imports=["Qt6Core.dll", "Qt6Gui.dll", "VCRUNTIME140.dll"])
    deploy.pe("tool.exe", signed=True, imports=KERNEL)
    for name in ("a.dll", "b.dll", "c.dll", "d.dll"):
        deploy.pe(f"plugins/{name}", imports=KERNEL)
    result = deploy.analyze()
    assert [f.file for f in by_id(result, "QSD040")] == ["app.exe"]
    agg = by_id(result, "QSD041")
    assert len(agg) == 1 and len(agg[0].details["files"]) == 4
    assert "(+1 more)" in agg[0].message


# --- QSD050..QSD052 : qt.conf -------------------------------------------------------------


def test_qtconf_valid_relative_paths(deploy):
    deploy.healthy()
    (deploy.root / "platforms" / "qwindows.dll").unlink()
    deploy.pe("lib/qt/plugins/platforms/qwindows.dll", signed=True, imports=["Qt6Gui.dll"])
    deploy.text("qt.conf", "[Paths]\nPrefix=lib\\qt\nPlugins=plugins\n")
    assert deploy.analyze().findings == []


def test_qsd050_nonexistent_relative_dir(deploy):
    deploy.healthy()
    deploy.text("qt.conf", "[Paths]\nPlugins=plugins\nQml2Imports=qml\n")
    f = by_id(deploy.analyze(), "QSD050")
    assert sorted(x.details["key"] for x in f) == ["Plugins", "Qml2Imports"]


def test_qsd051_absolute_developer_paths(deploy):
    deploy.healthy()
    deploy.text(
        "QT.CONF",
        "[Paths]\nPrefix=C:/Qt/6.8.3/msvc2022_64\nPlugins=plugins\n"
        "Translations=D:\\Qt\\translations\n",
    )
    f = by_id(deploy.analyze(), "QSD051")
    assert sorted(x.details["key"] for x in f) == ["Prefix", "Translations"]
    assert "Prefix=." in next(x.fix for x in f if x.details["key"] == "Prefix")


def test_qsd052_unparsable_qtconf(deploy):
    deploy.healthy()
    deploy.text("qt.conf", "Prefix=.\n")  # no section header
    assert ids(deploy.analyze()) == ["QSD052"]


def test_qtconf_without_paths_section_is_fine(deploy):
    deploy.healthy()
    deploy.text("qt.conf", "[Platforms]\nWindowsArguments=fontengine=freetype\n")
    assert deploy.analyze().findings == []


# --- ignore list -----------------------------------------------------------------------


def test_ignore_rules(deploy):
    deploy.pe("app.exe", imports=["Qt6Core.dll"])
    assert "QSD040" in ids(deploy.analyze())
    result = deploy.analyze(ignore_rules=frozenset({"QSD040", "QSD001"}))
    assert result.findings == []


def test_every_rule_has_a_test():
    import pathlib

    text = (
        pathlib.Path(__file__).read_text()
        + pathlib.Path(__file__).with_name("test_real_linker.py").read_text()
    )
    missing = [r for r in RULES if r not in text]
    assert missing == []
