"""Finding model and the stable rule catalogue.

Rule ids are part of the public interface (CI configs ignore them by id):
never renumber or reuse an id. Keep docs/RULES.md in sync (a test enforces it).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum


class Severity(IntEnum):
    INFO = 0
    WARNING = 1
    ERROR = 2

    @property
    def label(self) -> str:
        return self.name.lower()

    @classmethod
    def parse(cls, text: str) -> Severity:
        return cls[text.upper()]


@dataclass(frozen=True)
class Rule:
    id: str
    severity: Severity
    title: str


RULES: dict[str, Rule] = {
    r.id: r
    for r in (
        Rule("QSD000", Severity.ERROR, "No Windows executable found in the folder"),
        Rule("QSD001", Severity.ERROR, "Imported DLL is missing from the deployment"),
        Rule("QSD002", Severity.ERROR, "DLL only resolved through the developer PATH"),
        Rule("QSD003", Severity.WARNING, "Delay-loaded DLL is missing from the deployment"),
        Rule("QSD004", Severity.ERROR, "Binary architecture differs from the application"),
        Rule("QSD005", Severity.WARNING, "File has a .exe/.dll name but is not a valid PE image"),
        Rule("QSD010", Severity.ERROR, "Qt platform plugin qwindows.dll is missing"),
        Rule("QSD011", Severity.WARNING, "No TLS backend plugin: HTTPS will fail"),
        Rule("QSD012", Severity.WARNING, "OpenSSL TLS backend shipped without OpenSSL libraries"),
        Rule("QSD013", Severity.WARNING, "Qt SQL used but no SQL driver plugin shipped"),
        Rule("QSD014", Severity.WARNING, "Image format used but its plugin is not shipped"),
        Rule("QSD015", Severity.INFO, "Qt Widgets used but no native Windows style plugin"),
        Rule("QSD020", Severity.ERROR, "Imported QML module is not deployed"),
        Rule("QSD021", Severity.ERROR, "QML module plugin listed in qmldir is missing"),
        Rule("QSD022", Severity.INFO, "QML app but no QML sources found to check imports"),
        Rule("QSD030", Severity.ERROR, "MSVC runtime DLL is not shipped"),
        Rule("QSD031", Severity.ERROR, "Debug build or debug runtime shipped"),
        Rule("QSD040", Severity.WARNING, "Executable has no Authenticode signature"),
        Rule("QSD041", Severity.INFO, "DLLs without Authenticode signature"),
        Rule("QSD050", Severity.ERROR, "qt.conf points to a directory that does not exist"),
        Rule("QSD051", Severity.ERROR, "qt.conf contains an absolute developer path"),
        Rule("QSD052", Severity.WARNING, "qt.conf cannot be parsed"),
    )
}


@dataclass
class Finding:
    id: str
    message: str
    fix: str
    file: str | None = None
    details: dict[str, object] = field(default_factory=dict)
    severity: Severity | None = None

    def __post_init__(self) -> None:
        if self.id not in RULES:
            raise KeyError(f"unknown rule id {self.id}")
        if self.severity is None:
            self.severity = RULES[self.id].severity

    @property
    def title(self) -> str:
        return RULES[self.id].title

    def sort_key(self) -> tuple[int, str, str, str]:
        assert self.severity is not None
        return (-int(self.severity), self.id, self.file or "", self.message)

    def to_dict(self) -> dict[str, object]:
        assert self.severity is not None
        return {
            "id": self.id,
            "severity": self.severity.label,
            "title": self.title,
            "message": self.message,
            "file": self.file,
            "fix": self.fix,
            "details": self.details,
        }
