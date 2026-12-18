# Catalogue des règles

Les identifiants sont stables : un id n'est jamais renuméroté ni réutilisé (on peut les ignorer en CI avec `--ignore QSDnnn`). La gravité par défaut est celle du tableau ; le code de sortie vaut 1 dès qu'un constat atteint le seuil `--fail-on` (par défaut `error`). Un test (`tests/test_project.py`) vérifie que ce tableau correspond au code.

| Id | Gravité | Titre (message de l'outil) | Ce qui est vérifié |
|---|---|---|---|
| QSD000 | error | No Windows executable found in the folder | Aucun `.exe` PE valide dans le dossier : mauvais dossier passé à l'outil. |
| QSD001 | error | Imported DLL is missing from the deployment | Une DLL de la table d'import d'un `.exe`/`.dll` n'est ni dans le dossier de l'application, ni à côté du binaire, ni fournie par Windows (voir [SYSTEM_DLLS.md](SYSTEM_DLLS.md)). |
| QSD002 | error | DLL only resolved through the developer PATH | Comme QSD001, mais la DLL est trouvée dans un dossier du PATH de la machine de développement (`--use-env-path`, `--search-path`) : « ça marche chez moi ». |
| QSD003 | warning | Delay-loaded DLL is missing from the deployment | DLL en chargement différé (`/DELAYLOAD`) absente : plantage au premier appel. |
| QSD004 | error | Binary architecture differs from the application | Un binaire n'a pas l'architecture (x86, x64, arm64) des exécutables. |
| QSD005 | warning | File has a .exe/.dll name but is not a valid PE image | Fichier tronqué, pointeur Git LFS, faux binaire. |
| QSD010 | error | Qt platform plugin qwindows.dll is missing | Qt6Gui importé mais pas de `platforms/qwindows.dll`. |
| QSD011 | warning | No TLS backend plugin: HTTPS will fail | Qt6Network importé mais ni `tls/qschannelbackend.dll` ni `tls/qopensslbackend.dll`. |
| QSD012 | warning | OpenSSL TLS backend shipped without OpenSSL libraries | Seul le backend OpenSSL est livré, sans `libssl-3*.dll` et `libcrypto-3*.dll`. |
| QSD013 | warning | Qt SQL used but no SQL driver plugin shipped | Qt6Sql importé, `sqldrivers/` vide ou absent. |
| QSD014 | warning | Image format used but its plugin is not shipped | Fichiers ou références `.svg`, `.jpg`, `.gif`, `.webp`, `.ico`, `.tiff`… dans le déploiement ou les sources (`--qml-dir`, `--source-dir`) sans le plugin `imageformats/` correspondant. PNG est intégré à Qt. |
| QSD015 | info | Qt Widgets used but no native Windows style plugin | Qt6Widgets importé sans `styles/qmodernwindowsstyle.dll` ni `qwindowsvistastyle.dll`. |
| QSD020 | error | Imported QML module is not deployed | Un `import X.Y` des fichiers QML (sources `--qml-dir` ou QML non compressé embarqué dans un binaire) n'a pas de `X/Y/qmldir` dans les chemins d'import QML. |
| QSD021 | error | QML module plugin listed in qmldir is missing | Un `qmldir` déclare `plugin nom` (non optionnel) mais `nom.dll` est absent. |
| QSD022 | info | QML app but no QML sources found to check imports | Application QML dont aucune source n'a pu être lue : relancer avec `--qml-dir`. |
| QSD030 | error | MSVC runtime DLL is not shipped | vcruntime140, msvcp140… importés mais ni livrés ni garantis (`--assume-vcredist`). |
| QSD031 | error | Debug build or debug runtime shipped | Imports de `Qt6*d.dll`, `VCRUNTIME140D.dll`, `ucrtbased.dll` : build Debug livré. |
| QSD040 | warning | Executable has no Authenticode signature | Table de sécurité PE vide pour un `.exe` (la chaîne de certificats n'est pas validée en v0.1). |
| QSD041 | info | DLLs without Authenticode signature | Liste agrégée des DLL non signées. |
| QSD050 | error | qt.conf points to a directory that does not exist | `Prefix`, `Plugins`, `QmlImports`, `Qml2Imports` relatifs vers un dossier absent. |
| QSD051 | error | qt.conf contains an absolute developer path | Toute entrée `[Paths]` absolue (`C:/Qt/...`). |
| QSD052 | warning | qt.conf cannot be parsed | `qt.conf` illisible comme fichier INI. |

## Modèle de résolution utilisé

- **DLL** : un import est résolu s'il existe (sans tenir compte de la casse) dans un dossier contenant un `.exe` du déploiement, ou dans le dossier du binaire qui l'importe (cas des plugins).
- **Plugins Qt** : recherchés dans le dossier de l'application et dans `<app>/plugins` ; avec un `qt.conf`, dans `Prefix/Plugins` (relatif).
- **Modules QML** : recherchés dans le dossier de l'application et `<app>/qml` ; avec un `qt.conf`, dans `Prefix/QmlImports` (ou `Qml2Imports`).
- Les modules déclarés par un `qmldir` dans les sources (`--qml-dir`) sont considérés comme internes à l'application (embarqués en ressources) ; `--ignore-module` couvre les autres cas.

C'est une approximation du comportement de Qt 6 pour un dossier produit par `windeployqt` ; les écarts connus sont listés dans [SPEC.md](SPEC.md) (risques).
