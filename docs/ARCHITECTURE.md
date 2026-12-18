# Architecture (v0.1)

Décisions structurantes : [ADR 0001](adr/0001-language-and-pe-parsing.md) (langage et lecture PE).

## C4 niveau 1 — contexte

```mermaid
flowchart LR
    dev([Développeur Qt]) -- "qt-ship-doctor check dist/" --> qsd[Qt Ship Doctor]
    ci([GitHub Actions]) -- "action.yml" --> qsd
    qsd -- lit, sans exécuter --> deploy[(Dossier de déploiement Windows<br/>.exe, .dll, plugins/, qml/, qt.conf)]
    qsd -- lit --> src[(Sources QML / assets<br/>--qml-dir, --source-dir)]
    qsd -- rapport texte / JSON / Markdown<br/>code de sortie 0/1/2 --> dev
    qsd -- résumé du job --> ci
```

## C4 niveau 2 — conteneurs et modules

Un seul conteneur : un paquet Python (`qt_ship_doctor`) sans dépendance d'exécution.

```mermaid
flowchart TB
    cli[cli.py<br/>argparse, codes de sortie] --> analyzer[analyzer.py<br/>inventaire + règles QSDnnn]
    analyzer --> pe[pe.py<br/>lecteur PE : machine, imports,<br/>imports différés, sécurité]
    analyzer --> qml[qml.py<br/>imports QML, qmldir]
    analyzer --> qtconf[qtconf.py<br/>qt.conf, chemins Qt 6]
    analyzer --> sys[sysdlls.py<br/>DLL système, API sets]
    analyzer --> findings[findings.py<br/>catalogue des règles, Finding]
    cli --> report[report.py<br/>texte, JSON, Markdown]
    tests[[tests + examples]] --> pewriter[pewriter.py<br/>écrivain PE de fixtures]
```

Flux : `cli` valide les arguments → `analyzer` parcourt le dossier, lit chaque PE une fois, construit l'index des noms de fichiers par dossier (insensible à la casse), applique les règles dans un ordre fixe → liste de `Finding` triée (gravité, id, fichier) → `report` rend le format demandé. Les règles sont des fonctions pures de l'inventaire : pas d'état global, pas d'E/S hors lecture.

## Budget de performance

| Étape | Budget (300 fichiers) | Remarque |
|---|---|---|
| Parcours du dossier | < 0,2 s | `os.walk`, un seul passage |
| Lecture PE | < 2 s | lecture du fichier entier, décodage de quelques en-têtes |
| Règles | < 0,5 s | index en mémoire, aucune E/S sauf recherche QML embarqué |
| Total | **< 5 s** (NFR-1) | mesuré par un test ; en local ≈ 0,1 s |

## Risques techniques et prototypes

| Risque | Prototype / preuve dans la v0.1 |
|---|---|
| Lecteur PE maison incorrect sur de vrais binaires | `tests/test_real_linker.py` : PE x86, x64, arm64 produits par clang + lld-link, avec imports et imports différés, comparés au résultat du lecteur. |
| Fichiers malformés (plantage, boucle) | Tests de corruption dans `tests/test_pe.py`. |
| Modèle de recherche des plugins / modules QML de Qt 6 | Documenté dans `docs/RULES.md` ; à confronter à un vrai `windeployqt` en v0.2 (non testable ici : pas de Qt Windows). |
| QML embarqué compressé | Heuristique limitée au QML non compressé ; QSD022 sinon. Décompression prévue en v0.2. |
