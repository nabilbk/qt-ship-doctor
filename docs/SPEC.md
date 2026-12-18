# Qt Ship Doctor — Spécification v0.1

| | |
|---|---|
| Rédaction | Sofia (analyse métier), agence IDEV |
| Commanditaire / valideur | Nabil (IDEV) |
| Statut | **Proposition, à valider** avant le jalon v0.2 |
| Date | 18/11/2026 |
| Type | Produit interne, open source (licence MIT proposée) |

## 1. Contexte

Une application Qt 6 pour Windows fonctionne sur le poste du développeur mais pas chez le client. Le fil du forum Qt cité par le commanditaire (https://forum.qt.io/post/840768, 04/11/2026) résume les causes habituelles :

1. plugin de plateforme `platforms/qwindows.dll` absent : l'application s'arrête au démarrage (« no Qt platform plugin could be initialized ») ;
2. fenêtre QML vide parce qu'un module QML importé n'a pas été déployé ;
3. HTTPS qui échoue sans message, faute de plugin `tls/` ou d'OpenSSL ;
4. runtime MSVC (`vcruntime140.dll`, `msvcp140.dll`) absent sur un Windows propre ;
5. DLL d'une autre architecture (x86 dans une application x64) ;
6. DLL trouvées uniquement grâce au `PATH` du développeur (dossier `bin` de Qt ou du compilateur) ;
7. binaires non signés, bloqués ou signalés par SmartScreen et les antivirus.

`windeployqt` couvre une partie de ces cas, mais rien ne vérifie le dossier final, surtout quand il est modifié à la main, assemblé par un script d'installation ou produit en CI. **Besoin** : savoir, avant de livrer, si un dossier de déploiement va fonctionner sur une machine propre, et savoir quoi corriger.

## 2. Acteurs

| Acteur | Besoin |
|---|---|
| Développeur Qt (IDEV, clients, communauté) | Diagnostiquer un dossier avant de l'envoyer, en local. |
| Pipeline CI (GitHub Actions) | Bloquer une PR ou une release dont le dossier de déploiement est cassé ; publier un rapport lisible. |
| Intégrateur / support | Comprendre un dossier reçu d'un client (« ça ne démarre pas chez nous »). |

## 3. Priorisation (MoSCoW, périmètre v0.1)

- **Must** : graphe des imports PE et DLL manquantes ; architecture ; `qwindows` ; `tls/` ; modules QML ; runtime MSVC ; sorties texte, JSON et Markdown ; codes de sortie ; exécution sous Linux et Windows.
- **Should** : DLL résolues via le PATH ; `sqldrivers`, `imageformats`, `styles` ; signature présente ou non ; `qt.conf` ; GitHub Action.
- **Could** : QML embarqué non compressé ; build Debug livré.
- **Won't (v0.1)** : voir §6.

## 4. User stories et critères d'acceptation

Chaque critère est couvert par au moins un test automatisé (correspondance dans [TEST_PLAN.md](TEST_PLAN.md)).

### US-1 — DLL manquantes
*En tant que développeur, je veux savoir quelles DLL importées par mes binaires ne sont pas livrées, afin d'éviter l'erreur « DLL introuvable » chez le client.*

- **CA-1.1** Étant donné un dossier où `app.exe` importe `Qt6Network.dll` absente, quand je lance `qt-ship-doctor check <dossier>`, alors un constat **QSD001** (error) nomme `Qt6Network.dll` et **tous** les binaires qui l'importent, et le code de sortie vaut 1.
- **CA-1.2** Étant donné que les imports ne visent que des DLL système Windows connues ou des API sets `api-ms-win-*` / `ext-ms-win-*`, quand j'analyse, alors aucun constat d'import n'est émis.
- **CA-1.3** Étant donné qu'un plugin (`imageformats/qsvg.dll`) importe `Qt6Svg.dll` présente dans le dossier de l'exécutable, quand j'analyse, alors l'import est résolu.
- **CA-1.4** Étant donné une DLL manquante en chargement différé, alors le constat est **QSD003** (warning), pas QSD001.
- **CA-1.5** Étant donné un fichier `.dll` qui n'est pas un PE valide (pointeur Git LFS, fichier tronqué), alors **QSD005** est émis et l'analyse continue.

### US-2 — « Ça marche chez moi » (PATH du développeur)
*En tant que développeur, je veux savoir quelles DLL ne sont trouvées que grâce à mon PATH.*

- **CA-2.1** Étant donné une DLL absente du dossier mais présente dans un dossier passé par `--search-path` (ou dans le PATH avec `--use-env-path`), alors le constat est **QSD002** avec l'emplacement trouvé, et non QSD001.

### US-3 — Architecture
- **CA-3.1** Étant donné `app.exe` x64 et `Qt6Gui.dll` x86, alors **QSD004** est émis sur `Qt6Gui.dll` avec les deux architectures.
- **CA-3.2** Étant donné une application entièrement x86 ou entièrement arm64, alors aucun constat d'architecture n'est émis.

### US-4 — Plugins Qt
- **CA-4.1** Étant donné que Qt6Gui est importé et que `platforms/qwindows.dll` est absent (y compris sous `plugins/`), alors **QSD010** (error).
- **CA-4.2** Étant donné que Qt6Network est importé sans `tls/qschannelbackend.dll` ni `tls/qopensslbackend.dll`, alors **QSD011** ; avec seulement le backend OpenSSL et sans `libssl-3*.dll` + `libcrypto-3*.dll`, alors **QSD012**.
- **CA-4.3** Étant donné que Qt6Sql est importé et que `sqldrivers/` est vide, alors **QSD013**.
- **CA-4.4** Étant donné un fichier ou une référence `.svg`/`.jpg`/`.gif`/`.webp`/`.ico`/`.tiff` dans le déploiement ou les sources fournies, et le plugin `imageformats/` correspondant absent, alors **QSD014** ; les images internes aux modules QML ne comptent pas.
- **CA-4.5** Étant donné que Qt6Widgets est importé sans style Windows natif, alors **QSD015** (info).
- **CA-4.6** Étant donné une application console (Qt6Core seul), alors aucun plugin n'est exigé.

### US-5 — Modules QML
*En tant que développeur, je veux savoir quels modules QML importés ne sont pas déployés, pour éviter la fenêtre vide.*

- **CA-5.1** Étant donné `--qml-dir src/qml` contenant `import QtQuick.Controls` et l'absence de `qml/QtQuick/Controls/qmldir`, alors **QSD020** nomme le module et le fichier importateur ; les imports de répertoire (`import "components"`), JavaScript et commentés sont ignorés.
- **CA-5.2** Étant donné du QML non compressé embarqué dans l'exécutable, quand je n'indique pas `--qml-dir`, alors ses imports sont vérifiés de la même façon.
- **CA-5.3** Étant donné un `qmldir` qui déclare `plugin X` (non optionnel) sans `X.dll`, alors **QSD021**.
- **CA-5.4** Étant donné une application Qt Quick dont aucune source QML n'est lisible, alors **QSD022** (info) recommande `--qml-dir`.
- **CA-5.5** Étant donné un module de l'application déclaré par un `qmldir` dans les sources, ou passé par `--ignore-module`, alors il n'est pas exigé sur disque.

### US-6 — Runtime MSVC
- **CA-6.1** Étant donné des imports de `VCRUNTIME140.dll`/`MSVCP140.dll` non livrés, alors un seul constat **QSD030** liste ces DLL et propose `vc_redist.<arch>.exe` de la bonne architecture ; `--assume-vcredist` le supprime.
- **CA-6.2** Étant donné un binaire lié à `Qt6Cored.dll`, `VCRUNTIME140D.dll` ou `ucrtbased.dll`, alors **QSD031** (build Debug livré) ; `Qt6Quick3D.dll` n'est pas pris pour une DLL de débogage.

### US-7 — Signature
- **CA-7.1** Étant donné un `.exe` dont la table de sécurité PE est vide, alors **QSD040** (warning) ; les DLL non signées sont regroupées dans un seul **QSD041** (info).
- **CA-7.2** Étant donné un binaire qui porte un bloc Authenticode, alors il est considéré signé (la chaîne n'est **pas** validée en v0.1, c'est écrit dans le rapport et la doc).

### US-8 — qt.conf
- **CA-8.1** Étant donné un `qt.conf` avec un chemin absolu (`Prefix=C:/Qt/6.8.3/msvc2022_64`), alors **QSD051**.
- **CA-8.2** Étant donné un chemin relatif vers un dossier inexistant, alors **QSD050** ; un `qt.conf` illisible donne **QSD052**.
- **CA-8.3** Étant donné `Prefix=lib/qt` et `Plugins=plugins`, alors les plugins sont cherchés dans `lib/qt/plugins` en plus du dossier de l'application.

### US-9 — Rapports et intégration CI
- **CA-9.1** Étant donné un dossier sans constat au seuil `--fail-on` (défaut `error`), alors le code de sortie vaut 0 ; avec au moins un constat au seuil, 1 ; erreur d'usage, dossier introuvable, id de règle inconnu ou erreur interne, 2.
- **CA-9.2** Chaque constat porte un id stable `QSDnnn`, une gravité, un message, un emplacement et une correction proposée, dans les trois formats.
- **CA-9.3** `--json` produit un document versionné (`schema_version`) ; `--markdown` produit un tableau dont les `|` sont échappés, utilisable en commentaire de PR.
- **CA-9.4** L'action GitHub publie le rapport Markdown dans le résumé du job et expose le code de sortie.
- **CA-9.5** Deux analyses du même dossier produisent un rapport identique octet par octet (pas d'horodatage).

## 5. Exigences non fonctionnelles

| Id | Exigence | Mesure / vérification |
|---|---|---|
| NFR-1 | Analyse d'un dossier de 300 fichiers (151 PE) en **moins de 5 s** sur un runner GitHub standard. | `test_300_files_analysed_in_under_5_seconds` |
| NFR-2 | Python **≥ 3.10**, **aucune dépendance d'exécution** hors bibliothèque standard ; installation `pip install`. | `pyproject.toml` (`dependencies = []`), CI 3.10 et 3.13 |
| NFR-3 | Fonctionne sous **Linux et Windows** (analyse de binaires Windows depuis Linux). | Matrice CI ubuntu + windows |
| NFR-4 | Analyse **statique uniquement** : aucun binaire analysé n'est exécuté ni chargé. | Revue de code (lecture d'octets uniquement) |
| NFR-5 | Fichier PE malformé : jamais de plantage ni de boucle infinie ; constat QSD005. | Tests `test_pe.py` (en-têtes tronqués, RVA hors section, chaînes non terminées) |
| NFR-6 | Couverture de tests ≥ **85 %** (lignes et branches) sur le paquet. | `--cov-fail-under=85` en CI |
| NFR-7 | Rapport texte ≤ 100 colonnes ; messages et code en anglais. | `report.py` |

## 6. Hors périmètre v0.1

- Lancer l'application (VM, Windows Sandbox) ou observer le chargement réel des DLL.
- Valider la chaîne de certificats Authenticode, l'horodatage ou la révocation.
- Résoudre les ressources Qt compressées (zlib/zstd) ou le bytecode qmlcachegen pour en extraire les imports QML.
- Suivre récursivement les `import`/`depends` des `qmldir`.
- Linux (ELF, `.so`), macOS (Mach-O, `.app`), Android, WebAssembly.
- Corriger automatiquement le dossier (copie de DLL, appel à `windeployqt`).
- Licences des composants (LGPL/GPL), SBOM.
- Qt 5 (les noms de DLL `Qt5*` ne sont pas reconnus).

## 7. Jalons

Produit interne : pas de paiement ; chaque jalon se termine par une démonstration à Nabil.

| Jalon | Contenu | Critère de sortie |
|---|---|---|
| **v0.1** (ce livrable) | Analyse statique, règles QSD000–QSD052, 3 formats, CLI, GitHub Action, démo cassée. | Tous les critères §4 testés, CI verte, démo reproduite. |
| **v0.2** | Lancement dans une VM propre / Windows Sandbox (journal de chargement des DLL, capture du premier écran) ; validation de la signature (chaîne, horodatage) ; essai sur un vrai déploiement `windeployqt` Qt 6.8 msvc2022_64 ; décompression des ressources Qt (zlib, zstd) pour lire le QML embarqué ; suivi des `qmldir`. | Démo sur 3 vraies applications Qt (dont une QML) ; zéro faux positif sur un déploiement `windeployqt` correct. |
| **v0.3** | Linux (ELF, AppImage) et macOS (`.app`, notarisation) ; règles de licence (modules GPL) et SBOM CycloneDX ; publication PyPI et GitHub Marketplace. | Paquet publié, documentation de chaque règle avec exemple. |

## 8. Risques

| Risque | Effet | Parade |
|---|---|---|
| Modèle de recherche Qt approximatif (plugins, imports QML, `qt.conf`) | Faux positifs ou négatifs | Modèle documenté dans [RULES.md](RULES.md) ; essai sur vrais déploiements en v0.2 ; `--ignore`. |
| Liste des DLL système incomplète | Faux « DLL manquante » | Liste documentée, prudente ; `--system-dll`. |
| QML compressé dans les ressources | Imports non vérifiés | QSD022 invite à passer `--qml-dir`. |
| Fixtures synthétiques (pas de vrai Qt) | Écart avec la réalité | Recoupement avec des PE produits par un vrai éditeur de liens (clang + lld-link) ; vrai Qt en v0.2. |

## 9. Questions ouvertes

1. Licence : MIT proposée ; à confirmer par Nabil.
2. QSD030 en `error` par défaut : convient-il aux clients dont l'installateur pose toujours `vc_redist` ? (Option `--assume-vcredist` en attendant.)
3. Nom de dépôt et organisation GitHub de publication.
4. Seuil de gravité par défaut de l'action (`error`) : faut-il bloquer aussi sur `warning` pour les releases ?
