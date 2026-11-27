"""Einheitliche Fehler- und Warnungsdiagnosen für Lexer, Parser, Validator und Transpiler."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

DiagnosticSeverity = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """1-basierte Quellcode-Position eines Tokens oder AST-Knotens."""

    line: int
    column: int
    length: int = 1


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """Strukturierte Diagnosemeldung mit eindeutigem Code und Position."""

    code: str
    severity: DiagnosticSeverity
    message: str
    line: int
    column: int
    length: int = 1
    hint: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialisiert die Diagnose für API, CLI und JSON-Berichte."""
        return asdict(self)

    def format_human(self) -> str:
        """Formatiert eine gut lesbare Meldung mit Zeile, Spalte und Hinweis."""
        prefix = "FEHLER" if self.severity == "error" else "WARNUNG"
        base = f"[{prefix} {self.code}] Zeile {self.line}, Spalte {self.column}: {self.message}"
        if self.hint:
            return f"{base} (Hinweis: {self.hint})"
        return base
