# Qt Ship Doctor (français)

« Ça marche chez moi. » Qt Ship Doctor analyse **statiquement** un dossier de déploiement Windows d'une application Qt 6 (sortie de `windeployqt`, dossier d'installateur, artefact de CI) et signale ce qui l'empêchera de démarrer ou de fonctionner sur une machine propre : DLL manquantes ou trouvées seulement via le `PATH` du développeur, architecture incohérente, plugins Qt absents (`platforms/qwindows.dll`, `tls/`, `sqldrivers/`, `imageformats/`, `styles/`), modules QML non déployés, runtime MSVC absent ou build Debug livré, binaires non signés, `qt.conf` erroné.

Aucun binaire n'est exécuté. Python ≥ 3.10, sans dépendance.

```sh
pip install .
qt-ship-doctor check dist/MonAppli --qml-dir src/qml
qt-ship-doctor check dist/MonAppli --markdown    # pour un commentaire de PR
```

Codes de sortie : `0` rien au seuil `--fail-on` (défaut `error`), `1` au moins un constat au seuil, `2` erreur d'usage ou interne.

Documentation (en français) : [spécification](docs/SPEC.md), [catalogue des règles](docs/RULES.md), [DLL système ignorées](docs/SYSTEM_DLLS.md), [architecture](docs/ARCHITECTURE.md), [ADR 0001](docs/adr/0001-language-and-pe-parsing.md), [plan de test](docs/TEST_PLAN.md). Le [README anglais](README.md) détaille l'utilisation et l'action GitHub.

Limites v0.1 : analyse statique seulement, signature détectée mais non validée, QML embarqué lu seulement s'il n'est pas compressé, pas encore essayé sur une vraie installation Qt Windows.

Licence MIT. Réalisé par IDEV (Belgique).
