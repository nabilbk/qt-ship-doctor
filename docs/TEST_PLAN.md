# Plan de test et recette (v0.1)

Rédaction : Tess (qualité). Le plan sort des critères d'acceptation de [SPEC.md](SPEC.md) : un critère sans test n'est pas livré.

## Stratégie

- **Unitaires** (`tests/test_pe.py`) : lecteur PE, cas nominaux par architecture et cas de corruption.
- **Règles** (`tests/test_rules.py`) : pour chaque règle, au moins un cas nominal (pas de constat) et un cas d'erreur, sur des dossiers construits dans un répertoire temporaire avec `pewriter.py` (PE synthétiques, sans Qt réel).
- **Recoupement avec un vrai éditeur de liens** (`tests/test_real_linker.py`) : PE produits par clang + lld-link + llvm-dlltool, sauté si ces outils sont absents.
- **CLI et formats** (`tests/test_cli.py`) : codes de sortie, JSON, Markdown, options.
- **Projet** (`tests/test_project.py`) : docs ↔ code (règles, DLL système), démo reproductible et rapport `examples/report.txt` à jour, performance NFR-1.
- **Couverture** : seuil 85 % (lignes + branches) en CI avec pytest-cov.

## Traçabilité critères → tests

| Critère | Tests |
|---|---|
| CA-1.1 | `test_qsd001_missing_qt_dll_reports_all_importers`, `test_qsd001_non_qt_dll_has_generic_fix`, `test_exit_1_on_errors_with_text_report` |
| CA-1.2 | `test_system_and_api_set_dlls_are_never_missing`, `test_extra_system_dll_option`, `test_healthy_deployment_has_no_finding` |
| CA-1.3 | `test_plugin_dependencies_resolve_from_app_dir`, `test_import_resolution_is_case_insensitive` |
| CA-1.4 | `test_qsd003_missing_delay_loaded_dll_is_a_warning`, `test_analyzer_on_linker_output_mixed_arch` |
| CA-1.5 | `test_qsd005_invalid_pe`, `test_json_lists_invalid_binary`, `test_malformed_headers_raise` |
| CA-2.1 | `test_qsd002_dll_only_on_developer_path`, `test_use_env_path`, `test_options_are_forwarded` |
| CA-3.1 / 3.2 | `test_qsd004_dll_of_other_architecture`, `test_consistent_non_x64_app_is_fine`, `test_parser_matches_linker_output[*]` |
| CA-4.1 | `test_qsd010_missing_qwindows`, `test_qsd010_qwindows_found_under_plugins_subdir` |
| CA-4.2 | `test_qsd011_no_tls_backend`, `test_qsd011_satisfied_by_schannel`, `test_qsd012_openssl_backend_without_openssl` |
| CA-4.3 | `test_qsd013_sql_without_driver` |
| CA-4.4 | `test_qsd014_image_formats_from_sources_and_deployment`, `test_qsd014_satisfied_and_ignores_qml_module_assets` |
| CA-4.5 / 4.6 | `test_qsd015_widgets_without_windows_style`, `test_qsd010_not_required_for_console_app` |
| CA-5.1 | `test_qsd020_missing_module_from_qml_dir` |
| CA-5.2 | `test_qsd020_embedded_qml_is_scanned` |
| CA-5.3 | `test_qsd021_qmldir_plugin_missing_but_optional_ok` |
| CA-5.4 | `test_qsd022_quick_app_without_qml_sources` |
| CA-5.5 | `test_qml_modules_found_in_app_dir_and_local_modules_skipped` |
| CA-6.1 | `test_qsd030_msvc_runtime_not_shipped`, `test_qsd030_uses_application_architecture` |
| CA-6.2 | `test_qsd031_debug_build`, `test_quick3d_is_not_mistaken_for_debug` |
| CA-7.1 / 7.2 | `test_qsd040_qsd041_unsigned_binaries`, `test_signature_present_and_absent`, `test_security_directory_pointing_outside_file_is_ignored` |
| CA-8.1 / 8.2 / 8.3 | `test_qsd051_absolute_developer_paths`, `test_qsd050_nonexistent_relative_dir`, `test_qsd052_unparsable_qtconf`, `test_qtconf_valid_relative_paths` |
| CA-9.1 | `test_exit_0_and_text_on_clean_folder`, `test_fail_on_levels`, `test_usage_errors_exit_2` |
| CA-9.2 / 9.3 | `test_json_report`, `test_markdown_report_escapes_pipes` |
| CA-9.4 | job CI `action-self-test` (non exécutable hors GitHub) |
| CA-9.5 | `test_demo_is_reproducible_and_report_is_current` |
| NFR-1 | `test_300_files_analysed_in_under_5_seconds` |

## Non couvert en v0.1 (à recetter en v0.2)

- Un vrai dossier `windeployqt` d'une application Qt 6 (Widgets et QML) sur Windows, avant/après suppression volontaire de fichiers : faux positifs à mesurer.
- Démarrage réel sur une machine Windows propre (VM) pour confirmer chaque diagnostic.
- Binaire réellement signé (signtool) : la présence du bloc est testée sur des PE synthétiques uniquement.

## Cahier de recette (démo v0.1)

| # | Étape | Résultat attendu |
|---|---|---|
| 1 | `python examples/make_broken_demo.py` | « demo generated », fichiers identiques à ceux du dépôt |
| 2 | `qt-ship-doctor check examples/broken-app --qml-dir examples/broken-app-src/qml --search-path examples/dev-machine-path` | Rapport identique à `examples/report.txt`, code de sortie 1 |
| 3 | Même commande avec `--markdown` | Tableau identique à `examples/report.md` |
| 4 | `qt-ship-doctor check dossier-inexistant` | Message d'erreur, code 2 |
