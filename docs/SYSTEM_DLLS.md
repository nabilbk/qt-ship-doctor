# DLLs treated as provided by Windows

A DLL on this list is never reported as missing (rules QSD001/QSD002/QSD003). Target: Windows 10 1809 and later, Windows 11 (platforms supported by Qt 6). The list is deliberately conservative: when in doubt, a DLL is left out, because a false alarm costs less than a crash on the customer's machine. One-off addition without changing the tool: `--system-dll name.dll`.

Source of truth: `src/qt_ship_doctor/sysdlls.py`; a test checks that this page is an exact reflection of it. `qt-ship-doctor system-dlls` prints the list.

## API sets

Any name starting with `api-ms-win-` or `ext-ms-win-` is a contract resolved by the Windows loader, never a file to ship (including the `api-ms-win-crt-*` names of the UCRT, present since Windows 10).

## List

- Core Win32: `advapi32.dll`, `authz.dll`, `bcrypt.dll`, `bcryptprimitives.dll`, `cfgmgr32.dll`, `combase.dll`, `comctl32.dll`, `comdlg32.dll`, `credui.dll`, `crypt32.dll`, `dbghelp.dll`, `dnsapi.dll`, `gdi32.dll`, `gdiplus.dll`, `hid.dll`, `imm32.dll`, `iphlpapi.dll`, `kernel32.dll`, `kernelbase.dll`, `mpr.dll`, `msimg32.dll`, `msvcrt.dll`, `ncrypt.dll`, `netapi32.dll`, `normaliz.dll`, `ntdll.dll`, `ole32.dll`, `oleacc.dll`, `oleaut32.dll`, `powrprof.dll`, `propsys.dll`, `psapi.dll`, `rpcrt4.dll`, `secur32.dll`, `setupapi.dll`, `shcore.dll`, `shell32.dll`, `shlwapi.dll`, `sspicli.dll`, `ucrtbase.dll`, `user32.dll`, `userenv.dll`, `usp10.dll`, `uxtheme.dll`, `version.dll`, `wevtapi.dll`, `win32u.dll`, `winmm.dll`, `winspool.drv`, `wintrust.dll`, `wtsapi32.dll`
- Network: `mswsock.dll`, `urlmon.dll`, `winhttp.dll`, `wininet.dll`, `wldap32.dll`, `ws2_32.dll`
- Graphics, text, composition: `d2d1.dll`, `d3d9.dll`, `d3d11.dll`, `d3d12.dll`, `d3dcompiler_47.dll`, `dcomp.dll`, `dwmapi.dll`, `dwrite.dll`, `dxgi.dll`, `glu32.dll`, `opengl32.dll`, `uiautomationcore.dll`, `windowscodecs.dll`
- Multimedia and input: `avrt.dll`, `bluetoothapis.dll`, `dinput8.dll`, `dxva2.dll`, `evr.dll`, `ksuser.dll`, `mf.dll`, `mfplat.dll`, `mfreadwrite.dll`, `xinput1_4.dll`

## Deliberately omitted

- The Visual C++ runtime (vcruntime140, vcruntime140_1, msvcp140 and variants, concrt140, vcomp140): it is not guaranteed on a clean install; it is covered by rule QSD030.
- Debug runtimes (vcruntime140d, msvcp140d, ucrtbased): never redistributable, rule QSD031.
- OpenSSL, ICU, database drivers, GPU DLLs (nvcuda, etc.): ship them or declare them with `--system-dll`.
