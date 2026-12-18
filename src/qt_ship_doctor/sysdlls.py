"""DLLs that a Qt application may import and that Windows itself provides.

A DLL in this list is never reported as missing. The list targets Windows 10
1809+ and Windows 11 (the platforms supported by Qt 6). It is intentionally
conservative: when in doubt a DLL is NOT listed, because a false "missing"
warning is cheaper than a crash on a customer machine.

Keep docs/SYSTEM_DLLS.md in sync (a test enforces it).
"""

from __future__ import annotations

# Prefixes of API set contract names, resolved by the loader (never files).
API_SET_PREFIXES: tuple[str, ...] = ("api-ms-win-", "ext-ms-win-")

SYSTEM_DLLS: frozenset[str] = frozenset(
    {
        # Core Win32
        "advapi32.dll",
        "bcrypt.dll",
        "bcryptprimitives.dll",
        "cfgmgr32.dll",
        "combase.dll",
        "comctl32.dll",
        "comdlg32.dll",
        "crypt32.dll",
        "dbghelp.dll",
        "dnsapi.dll",
        "gdi32.dll",
        "gdiplus.dll",
        "imm32.dll",
        "iphlpapi.dll",
        "kernel32.dll",
        "kernelbase.dll",
        "mpr.dll",
        "msimg32.dll",
        "msvcrt.dll",
        "ncrypt.dll",
        "netapi32.dll",
        "normaliz.dll",
        "ntdll.dll",
        "ole32.dll",
        "oleacc.dll",
        "oleaut32.dll",
        "powrprof.dll",
        "propsys.dll",
        "psapi.dll",
        "rpcrt4.dll",
        "secur32.dll",
        "setupapi.dll",
        "shcore.dll",
        "shell32.dll",
        "shlwapi.dll",
        "sspicli.dll",
        "ucrtbase.dll",
        "user32.dll",
        "userenv.dll",
        "usp10.dll",
        "uxtheme.dll",
        "version.dll",
        "win32u.dll",
        "winmm.dll",
        "winspool.drv",
        "wintrust.dll",
        "wtsapi32.dll",
        "authz.dll",
        "credui.dll",
        "hid.dll",
        "wevtapi.dll",
        # Networking
        "mswsock.dll",
        "winhttp.dll",
        "wininet.dll",
        "wldap32.dll",
        "ws2_32.dll",
        "urlmon.dll",
        # Graphics, text and composition
        "d2d1.dll",
        "d3d9.dll",
        "d3d11.dll",
        "d3d12.dll",
        "d3dcompiler_47.dll",
        "dcomp.dll",
        "dwmapi.dll",
        "dwrite.dll",
        "dxgi.dll",
        "glu32.dll",
        "opengl32.dll",
        "windowscodecs.dll",
        "uiautomationcore.dll",
        # Multimedia and input
        "avrt.dll",
        "dinput8.dll",
        "dxva2.dll",
        "evr.dll",
        "ksuser.dll",
        "mf.dll",
        "mfplat.dll",
        "mfreadwrite.dll",
        "xinput1_4.dll",
        "bluetoothapis.dll",
    }
)


def is_system_dll(name: str, extra: frozenset[str] = frozenset()) -> bool:
    low = name.lower()
    return low.startswith(API_SET_PREFIXES) or low in SYSTEM_DLLS or low in extra
