"""Abstrakte Schnittstelle für Sprachmodi (aktuell nur Python implementiert)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from .diagnostics import Diagnostic


@dataclass(frozen=True, slots=True)
class ModeInfo:
    """Metadaten zu einem Qodely-Cheap-Sprachmodus."""

    id: str
    name: str
    file_extension: str
    implemented: bool
    status_label: str
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SUPPORTED_MODES: tuple[ModeInfo, ...] = (
    ModeInfo(
        id="python",
        name="Python",
        file_extension=".py",
        implemented=True,
        status_label="Aktiv (v0.1.1)",
        description="Vollständig implementierter deterministischer Python-Transpiler (Klassen N und A–M).",
    ),
    ModeInfo(
        id="csharp",
        name="C#",
        file_extension=".cs",
        implemented=False,
        status_label="Geplant (nicht implementiert)",
        description="Architektonisch vorgesehen; noch nicht implementiert.",
    ),
    ModeInfo(
        id="cpp",
        name="C++",
        file_extension=".cpp",
        implemented=False,
        status_label="Geplant (nicht implementiert)",
        description="Architektonisch vorgesehen; noch nicht implementiert.",
    ),
    ModeInfo(
        id="javascript",
        name="JavaScript",
        file_extension=".js",
        implemented=True,
        status_label="Aktiv (v0.1.1 MVP)",
        description="Deterministischer JavaScript-Transpiler (ES2022+, Klassen N und A–M, Node.js-validiert).",
    ),
    ModeInfo(
        id="java",
        name="Java",
        file_extension=".java",
        implemented=True,
        status_label="Aktiv (v0.1.1 MVP)",
        description="Deterministischer Java-Transpiler (Java 17+, Klassen N und A–M, javac-validiert).",
    ),
)


@dataclass(slots=True)
class PipelineResult:
    """Ergebnis eines vollständigen Parse-/Validate-/Transpile-Durchlaufs."""

    ok: bool
    mode: str
    source: str
    python_code: str | None = None
    output_code: str | None = None
    js_code: str | None = None
    java_code: str | None = None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    ast_valid: bool = False
    warnings: list[Diagnostic] = field(default_factory=list)

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    def to_dict(self) -> dict[str, Any]:
        resolved_code = (
            self.output_code
            if self.output_code is not None
            else (
                self.python_code
                if self.python_code is not None
                else (self.js_code if self.js_code is not None else self.java_code)
            )
        )
        return {
            "ok": self.ok,
            "mode": self.mode,
            "source": self.source,
            "python_code": self.python_code,
            "js_code": self.js_code,
            "java_code": self.java_code,
            "output_code": resolved_code,
            "ast_valid": self.ast_valid,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "warnings": [w.to_dict() for w in self.warnings],
        }


class LanguageMode(Protocol):
    """Protokoll, das jeder zukünftige Qodely-Cheap-Sprachmodus implementiert."""

    info: ModeInfo

    def transpile(self, source: str) -> PipelineResult:
        """Parst, validiert und übersetzt Qodely-Cheap-Quellcode deterministisch."""
        ...

    def validate(self, source: str) -> PipelineResult:
        """Prüft Qodely-Cheap-Quellcode ohne zwingenden Dateiexport."""
        ...

    def export_registry_json(self) -> dict[str, Any]:
        """Liefert das maschinenlesbare Befehlsregister für AI Mode und Studio."""
        ...
