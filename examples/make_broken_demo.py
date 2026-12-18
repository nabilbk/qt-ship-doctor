#!/usr/bin/env python3
"""Generate the deliberately broken demo deployment used in the README.

It reproduces, with fake (non-runnable) PE files, the problems reported in
https://forum.qt.io/post/840768: missing platform plugin, missing QML module,
no TLS backend, MSVC runtime not shipped, a DLL of the wrong architecture,
a Qt DLL only found through the developer PATH, unsigned binaries and a
qt.conf that points to the build machine.

Usage:  python examples/make_broken_demo.py [output-folder]
Then:   qt-ship-doctor check examples/broken-app \
            --qml-dir examples/broken-app-src/qml --search-path examples/dev-machine-path
Files are (over)written in place; nothing is deleted.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from qt_ship_doctor.pewriter import write_pe  # noqa: E402

CRT = ["api-ms-win-crt-runtime-l1-1-0.dll", "api-ms-win-crt-heap-l1-1-0.dll"]
MAIN_QML = """\
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "components"

ApplicationWindow {
    visible: true
    title: qsTr("Invoice Viewer")
    ColumnLayout {
        Header { }
        Image { source: "images/logo.svg" }
    }
}
"""
HEADER_QML = """\
import QtQuick

Rectangle { height: 48; color: "steelblue" }
"""


def generate(base: Path) -> None:
    app = base / "broken-app"
    src = base / "broken-app-src" / "qml"
    devpath = base / "dev-machine-path"

    write_pe(
        app / "InvoiceViewer.exe",
        imports=[
            "Qt6Core.dll",
            "Qt6Gui.dll",
            "Qt6Qml.dll",
            "Qt6Quick.dll",
            "Qt6Network.dll",
            "VCRUNTIME140.dll",
            "VCRUNTIME140_1.dll",
            "MSVCP140.dll",
            "KERNEL32.dll",
            *CRT,
        ],
        payload=MAIN_QML.encode(),  # simulates an uncompressed embedded resource
    )
    write_pe(
        app / "Qt6Core.dll",
        dll=True,
        signed=True,
        imports=[
            "KERNEL32.dll",
            "USER32.dll",
            "WS2_32.dll",
            "VCRUNTIME140.dll",
            "MSVCP140.dll",
            *CRT,
        ],
    )
    write_pe(
        app / "Qt6Gui.dll",
        dll=True,
        signed=True,
        imports=[
            "Qt6Core.dll",
            "d3d11.dll",
            "dxgi.dll",
            "DWrite.dll",
            "USER32.dll",
            "GDI32.dll",
            "VCRUNTIME140.dll",
            *CRT,
        ],
    )
    write_pe(
        app / "Qt6Qml.dll",
        dll=True,
        signed=True,
        imports=["Qt6Core.dll", "Qt6Network.dll", "VCRUNTIME140.dll", *CRT],
    )
    # Wrong architecture: copied from the msvc2022 (32-bit) kit by mistake.
    write_pe(
        app / "Qt6Network.dll",
        machine="x86",
        dll=True,
        signed=True,
        imports=["Qt6Core.dll", "WS2_32.dll", "CRYPT32.dll", "VCRUNTIME140.dll", *CRT],
    )
    # Only qminimal was copied, not qwindows.
    write_pe(app / "platforms" / "qminimal.dll", dll=True, imports=["Qt6Core.dll", "Qt6Gui.dll"])
    # QML modules: QtQuick is fine, Layouts lost its plugin, Controls is absent.
    (app / "qml" / "QtQuick").mkdir(parents=True, exist_ok=True)
    (app / "qml" / "QtQuick" / "qmldir").write_text(
        "module QtQuick\nplugin qtquick2plugin\n", encoding="utf-8", newline="\n"
    )
    write_pe(
        app / "qml" / "QtQuick" / "qtquick2plugin.dll",
        dll=True,
        imports=["Qt6Core.dll", "Qt6Qml.dll", "Qt6Quick.dll"],
    )
    (app / "qml" / "QtQuick" / "Layouts").mkdir(parents=True, exist_ok=True)
    (app / "qml" / "QtQuick" / "Layouts" / "qmldir").write_text(
        "module QtQuick.Layouts\nplugin qquicklayoutsplugin\n", encoding="utf-8", newline="\n"
    )
    (app / "qt.conf").write_text(
        "[Paths]\nPrefix=.\nPlugins=plugins\nTranslations=C:/Qt/6.8.3/msvc2022_64/translations\n",
        encoding="utf-8",
        newline="\n",
    )

    # Application QML sources (what --qml-dir points to).
    (src / "components").mkdir(parents=True, exist_ok=True)
    (src / "images").mkdir(parents=True, exist_ok=True)
    (src / "main.qml").write_text(MAIN_QML, encoding="utf-8", newline="\n")
    (src / "components" / "Header.qml").write_text(HEADER_QML, encoding="utf-8", newline="\n")
    (src / "images" / "logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>\n',
        encoding="utf-8",
        newline="\n",
    )

    # What C:\Qt\6.8.3\msvc2022_64\bin on the developer's PATH would provide.
    write_pe(devpath / "Qt6Quick.dll", dll=True, signed=True, imports=["Qt6Core.dll"])


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
    print("demo generated")
