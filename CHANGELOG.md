# Changelog

## 0.1.0 (unreleased)

- `qt-ship-doctor check <folder>`: static analysis of Windows Qt 6 deployment folders.
- Rules QSD000-QSD052: PE import graph and delay imports, developer PATH resolution,
  architecture, Qt plugins (platforms, tls, sqldrivers, imageformats, styles), QML imports
  and qmldir plugins, MSVC runtime and debug builds, Authenticode presence, qt.conf.
- Text, JSON (`schema_version` 1) and Markdown reports; exit codes 0/1/2.
- Composite GitHub Action publishing the Markdown report to the job summary.
- Standard-library PE reader; no runtime dependency.
