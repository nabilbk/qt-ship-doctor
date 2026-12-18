# ADR 0001 — Langage d'implémentation et lecture des binaires PE

- Statut : **acceptée** (v0.1), à revoir au jalon v0.2
- Date : 18/11/2026
- Auteur : Viktor (architecture), IDEV
- Décideur : Nabil

## Contexte

Qt Ship Doctor doit lire des binaires Windows (format PE/COFF) : table d'import, imports différés, type de machine, table de sécurité Authenticode. Contraintes issues de la [spécification](../SPEC.md) :

- s'exécuter **sous Linux en CI** sur des binaires Windows produits ailleurs, et aussi sous Windows chez le développeur (NFR-3) ;
- s'installer en une commande et tourner dans une **GitHub Action composite** sans étape de compilation ;
- 300 fichiers en moins de 5 s (NFR-1) : le travail est de l'E/S et la lecture de quelques en-têtes, pas du calcul ;
- outil open source, contributions attendues de développeurs Qt/C++ qui ne sont pas forcément développeurs Python.

## Options étudiées

| Option | Pour | Contre |
|---|---|---|
| **A. Python ≥ 3.10 + `pefile`** | Bibliothèque PE éprouvée et complète ; Python présent sur tous les runners ; `pip install`. | Dépendance tierce pour 3 répertoires de données sur 16 ; `pefile` analyse beaucoup plus que nécessaire ; une dépendance de plus à verrouiller et à auditer. |
| **B. Python ≥ 3.10, lecteur PE minimal en bibliothèque standard (`struct`)** | Zéro dépendance d'exécution : installation triviale, y compris hors ligne ou derrière un proxy d'entreprise ; code court (≈ 240 lignes) et entièrement testable ; même distribution et même CLI que A. | Code PE à maintenir nous-mêmes ; robustesse face aux fichiers malformés à prouver par nos tests. |
| C. C++17 + Qt (ou LIEF) | Langage de l'agence ; « dogfooding » Qt. | Binaire à compiler et signer pour chaque OS ; Action GitHub plus lourde (téléchargement d'artefacts) ; itérations plus lentes. |
| D. Go (`debug/pe`) ou Rust (`goblin`) | Binaire unique statique, rapide ; parseur PE standard (Go). | Langage hors du cœur de compétence de l'équipe ; publication de binaires multiplateformes et signés dès la v0.1. |

## Décision

**Option B : Python ≥ 3.10, lecteur PE minimal écrit sur la bibliothèque standard**, avec une interface interne (`qt_ship_doctor.pe.parse_file` → `PEInfo`) qui permet de passer à `pefile` sans toucher aux règles si le besoin grandit (ressources, validation de signature en v0.2).

Arguments décisifs :

1. Nous lisons uniquement l'en-tête COFF, l'en-tête optionnel et les répertoires 1 (imports), 4 (sécurité) et 13 (imports différés) : la spécification PE de Microsoft suffit et le code reste petit.
2. Une action GitHub et un outil de diagnostic doivent fonctionner partout, y compris sur des machines de build isolées. Constat concret lors du développement de la v0.1 : le poste de build n'avait pas accès à PyPI ; `pefile` n'était pas installable, la version B a pu être développée, testée et empaquetée quand même.
3. La forme CLI attendue est `qt-ship-doctor check <dossier>`, installable par `pip`, point d'entrée `console_scripts` : identique pour A et B.

## Conséquences

- **Positives** : `dependencies = []` ; installation de l'action en quelques secondes ; aucune exécution des binaires analysés (lecture d'octets uniquement).
- **Négatives / à surveiller** : la robustesse du lecteur PE relève de nous. Parades : bornes vérifiées à chaque lecture, nombre de descripteurs limité, `PEError` au lieu d'exceptions arbitraires, tests sur fichiers corrompus, et **recoupement avec des PE produits par un vrai éditeur de liens** (clang + lld-link, x86/x64/arm64) dans `tests/test_real_linker.py`.
- Les fixtures de test sont produites par un petit écrivain PE (`pewriter.py`), ce qui évite d'exiger mingw-w64 ou une installation de Qt dans la CI.
- La validation de la chaîne Authenticode (v0.2) demandera de la cryptographie (PKCS#7, X.509) : on réévaluera alors `pefile` + `cryptography`, ou `signtool verify` sur runner Windows. Cette ADR sera remplacée par une nouvelle si l'option change.
