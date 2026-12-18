# Test plan and acceptance (v0.1)

Author: Tess (quality). The plan is derived from the acceptance criteria in [SPEC.md](SPEC.md): a criterion without a test is not delivered.

## Strategy

- **Unit** (`tests/test_pe.py`): PE reader, nominal cases per architecture and corruption cases.
- **Rules** (`tests/test_rules.py`): for each rule, at least one nominal case (no finding) and one error case, on folders built in a temporary directory with `pewriter.py` (synthetic PE files, no real Qt).
- **Cross-check with a real linker** (`tests/test_real_linker.py`): PE files produced by clang + lld-link + llvm-dlltool, skipped if those tools are missing.
- **CLI and formats** (`tests/test_cli.py`): exit codes, JSON, Markdown, options.
- **Project** (`tests/test_project.py`): docs ↔ code (rules, system DLLs), reproducible demo and up-to-date `examples/report.txt`, NFR-1 performance.
- **Coverage**: 85% threshold (lines + branches) in CI with pytest-cov.

## Criteria → tests traceability

| Criterion | Tests |
|---|---|
| AC-1.1 | `test_qsd001_missing_qt_dll_reports_all_importers`, `test_qsd001_non_qt_dll_has_generic_fix`, `test_exit_1_on_errors_with_text_report` |
| AC-1.2 | `test_system_and_api_set_dlls_are_never_missing`, `test_extra_system_dll_option`, `test_healthy_deployment_has_no_finding` |
| AC-1.3 | `test_plugin_dependencies_resolve_from_app_dir`, `test_import_resolution_is_case_insensitive` |
| AC-1.4 | `test_qsd003_missing_delay_loaded_dll_is_a_warning`, `test_analyzer_on_linker_output_mixed_arch` |
| AC-1.5 | `test_qsd005_invalid_pe`, `test_json_lists_invalid_binary`, `test_malformed_headers_raise` |
| AC-2.1 | `test_qsd002_dll_only_on_developer_path`, `test_use_env_path`, `test_options_are_forwarded` |
| AC-3.1 / 3.2 | `test_qsd004_dll_of_other_architecture`, `test_consistent_non_x64_app_is_fine`, `test_parser_matches_linker_output[*]` |
| AC-4.1 | `test_qsd010_missing_qwindows`, `test_qsd010_qwindows_found_under_plugins_subdir` |
| AC-4.2 | `test_qsd011_no_tls_backend`, `test_qsd011_satisfied_by_schannel`, `test_qsd012_openssl_backend_without_openssl` |
| AC-4.3 | `test_qsd013_sql_without_driver` |
| AC-4.4 | `test_qsd014_image_formats_from_sources_and_deployment`, `test_qsd014_satisfied_and_ignores_qml_module_assets` |
| AC-4.5 / 4.6 | `test_qsd015_widgets_without_windows_style`, `test_qsd010_not_required_for_console_app` |
| AC-5.1 | `test_qsd020_missing_module_from_qml_dir` |
| AC-5.2 | `test_qsd020_embedded_qml_is_scanned` |
| AC-5.3 | `test_qsd021_qmldir_plugin_missing_but_optional_ok` |
| AC-5.4 | `test_qsd022_quick_app_without_qml_sources` |
| AC-5.5 | `test_qml_modules_found_in_app_dir_and_local_modules_skipped` |
| AC-6.1 | `test_qsd030_msvc_runtime_not_shipped`, `test_qsd030_uses_application_architecture` |
| AC-6.2 | `test_qsd031_debug_build`, `test_quick3d_is_not_mistaken_for_debug` |
| AC-7.1 / 7.2 | `test_qsd040_qsd041_unsigned_binaries`, `test_signature_present_and_absent`, `test_security_directory_pointing_outside_file_is_ignored` |
| AC-8.1 / 8.2 / 8.3 | `test_qsd051_absolute_developer_paths`, `test_qsd050_nonexistent_relative_dir`, `test_qsd052_unparsable_qtconf`, `test_qtconf_valid_relative_paths` |
| AC-9.1 | `test_exit_0_and_text_on_clean_folder`, `test_fail_on_levels`, `test_usage_errors_exit_2` |
| AC-9.2 / 9.3 | `test_json_report`, `test_markdown_report_escapes_pipes` |
| AC-9.4 | CI job `action-self-test` (cannot run outside GitHub) |
| AC-9.5 | `test_demo_is_reproducible_and_report_is_current` |
| NFR-1 | `test_300_files_analysed_in_under_5_seconds` |

## Not covered in v0.1 (to accept in v0.2)

- A real `windeployqt` folder of a Qt 6 application (Widgets and QML) on Windows, before/after deliberately removing files: measure false positives.
- Actual startup on a clean Windows machine (VM) to confirm each diagnosis.
- A genuinely signed binary (signtool): blob presence is tested on synthetic PE files only.

## Acceptance script (v0.1 demo)

| # | Step | Expected result |
|---|---|---|
| 1 | `python examples/make_broken_demo.py` | "demo generated", files identical to those in the repository |
| 2 | `qt-ship-doctor check examples/broken-app --qml-dir examples/broken-app-src/qml --search-path examples/dev-machine-path` | Report identical to `examples/report.txt`, exit code 1 |
| 3 | Same command with `--markdown` | Table identical to `examples/report.md` |
| 4 | `qt-ship-doctor check missing-folder` | Error message, exit code 2 |
