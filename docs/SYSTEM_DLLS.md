# DLL considérées comme fournies par Windows

Une DLL de cette liste n'est jamais signalée comme manquante (règles QSD001/QSD002/QSD003). Cible : Windows 10 1809 et ultérieur, Windows 11 (plateformes supportées par Qt 6). La liste est volontairement prudente : dans le doute, une DLL n'y figure pas, car une fausse alerte coûte moins cher qu'un plantage chez le client. Ajout ponctuel sans modifier l'outil : `--system-dll nom.dll`.

Source de vérité : `src/qt_ship_doctor/sysdlls.py` ; un test vérifie que cette page en est le reflet exact. `qt-ship-doctor system-dlls` affiche la liste.

## Ensembles d'API (API sets)

Tout nom commençant par `api-ms-win-` ou `ext-ms-win-` est un contrat résolu par le chargeur Windows, jamais un fichier à livrer (y compris les `api-ms-win-crt-*` de l'UCRT, présente depuis Windows 10).

## Liste

- Win32 de base : `advapi32.dll`, `authz.dll`, `bcrypt.dll`, `bcryptprimitives.dll`, `cfgmgr32.dll`, `combase.dll`, `comctl32.dll`, `comdlg32.dll`, `credui.dll`, `crypt32.dll`, `dbghelp.dll`, `dnsapi.dll`, `gdi32.dll`, `gdiplus.dll`, `hid.dll`, `imm32.dll`, `iphlpapi.dll`, `kernel32.dll`, `kernelbase.dll`, `mpr.dll`, `msimg32.dll`, `msvcrt.dll`, `ncrypt.dll`, `netapi32.dll`, `normaliz.dll`, `ntdll.dll`, `ole32.dll`, `oleacc.dll`, `oleaut32.dll`, `powrprof.dll`, `propsys.dll`, `psapi.dll`, `rpcrt4.dll`, `secur32.dll`, `setupapi.dll`, `shcore.dll`, `shell32.dll`, `shlwapi.dll`, `sspicli.dll`, `ucrtbase.dll`, `user32.dll`, `userenv.dll`, `usp10.dll`, `uxtheme.dll`, `version.dll`, `wevtapi.dll`, `win32u.dll`, `winmm.dll`, `winspool.drv`, `wintrust.dll`, `wtsapi32.dll`
- Réseau : `mswsock.dll`, `urlmon.dll`, `winhttp.dll`, `wininet.dll`, `wldap32.dll`, `ws2_32.dll`
- Graphisme, texte, composition : `d2d1.dll`, `d3d9.dll`, `d3d11.dll`, `d3d12.dll`, `d3dcompiler_47.dll`, `dcomp.dll`, `dwmapi.dll`, `dwrite.dll`, `dxgi.dll`, `glu32.dll`, `opengl32.dll`, `uiautomationcore.dll`, `windowscodecs.dll`
- Multimédia et entrées : `avrt.dll`, `bluetoothapis.dll`, `dinput8.dll`, `dxva2.dll`, `evr.dll`, `ksuser.dll`, `mf.dll`, `mfplat.dll`, `mfreadwrite.dll`, `xinput1_4.dll`

## Volontairement absentes

- Le runtime Visual C++ (vcruntime140, vcruntime140_1, msvcp140 et variantes, concrt140, vcomp140) : il n'est pas garanti sur une installation propre ; il fait l'objet de la règle QSD030.
- Les runtimes de débogage (vcruntime140d, msvcp140d, ucrtbased) : jamais redistribuables, règle QSD031.
- OpenSSL, ICU, les pilotes de bases de données, les DLL des GPU (nvcuda, etc.) : à livrer ou à déclarer avec `--system-dll`.
