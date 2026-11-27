"""Vollständige Übersetzungs- und Validierungs-Pipeline für den Python-Modus."""

from __future__ import annotations

import ast
from typing import Any

from qodely_cheap.common.diagnostics import Diagnostic
from qodely_cheap.common.mode_interface import (
    ModeInfo,
    PipelineResult,
    SUPPORTED_MODES,
)

from .lexer import tokenize
from .parser import parse
from .registry import CommandRegistry, get_default_registry
from .transpiler import transpile
from .validator import validate

_PYTHON_MODE_INFO: ModeInfo = next(m for m in SUPPORTED_MODES if m.id == "python")


class PythonMode:
    """Implementierung des LanguageMode-Protokolls für das Zielsystem Python."""

    info: ModeInfo = _PYTHON_MODE_INFO

    def __init__(self, registry: CommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_registry()

    @property
    def registry(self) -> CommandRegistry:
        """Liefert die aktive CommandRegistry dieses Modus."""
        return self._registry

    def validate(self, source: str) -> PipelineResult:
        """Prüft Qodely-Cheap-Quelltext (Lexer, Parser, Validator) ohne Codeausgabe."""
        diagnostics, _program = self._analyze(source)
        warnings = [d for d in diagnostics if d.severity == "warning"]
        errors = [d for d in diagnostics if d.severity == "error"]
        return PipelineResult(
            ok=len(errors) == 0,
            mode=self.info.id,
            source=source,
            python_code=None,
            diagnostics=diagnostics,
            ast_valid=False,
            warnings=warnings,
        )

    def transpile(self, source: str) -> PipelineResult:
        """Parst, validiert, transpiliert und prüft den erzeugten Python-Code mit ast.parse."""
        diagnostics, program = self._analyze(source)
        warnings = [d for d in diagnostics if d.severity == "warning"]
        errors = [d for d in diagnostics if d.severity == "error"]

        if errors or program is None:
            return PipelineResult(
                ok=False,
                mode=self.info.id,
                source=source,
                python_code=None,
                diagnostics=diagnostics,
                ast_valid=False,
                warnings=warnings,
            )

        python_code = transpile(program, registry=self._registry)

        try:
            ast.parse(python_code)
            ast_valid = True
        except SyntaxError as exc:
            ast_valid = False
            diagnostics.append(
                Diagnostic(
                    code="TRP001",
                    severity="error",
                    message=(
                        "Interner Transpiler-Fehler: Generierter Python-Code bestand ast.parse nicht "
                        f"({exc.msg} in Zeile {exc.lineno or 1})."
                    ),
                    line=exc.lineno or 1,
                    column=exc.offset or 1,
                    length=1,
                )
            )

        final_errors = [d for d in diagnostics if d.severity == "error"]
        return PipelineResult(
            ok=len(final_errors) == 0 and ast_valid,
            mode=self.info.id,
            source=source,
            python_code=python_code,
            diagnostics=diagnostics,
            ast_valid=ast_valid,
            warnings=warnings,
        )

    def export_registry_json(self) -> dict[str, Any]:
        """Liefert das maschinenlesbare Befehlsregister (Klassen N & A–M, alle 131 Befehle)."""
        return self._registry.to_json_dict()

    def export_registry_markdown(self) -> str:
        """Liefert die vollständige Markdown-Befehlsreferenz (COMMAND_REFERENCE.md)."""
        return self._registry.to_markdown()

    def _analyze(self, source: str) -> tuple[list[Diagnostic], Any]:
        if not isinstance(source, str):
            return (
                [
                    Diagnostic(
                        code="LEX010",
                        severity="error",
                        message="Quellcode muss ein String sein.",
                        line=1,
                        column=1,
                        length=1,
                    )
                ],
                None,
            )

        tokens, lex_diags = tokenize(source)
        if any(d.severity == "error" for d in lex_diags):
            return lex_diags, None

        program, parse_diags = parse(tokens)
        all_diags = [*lex_diags, *parse_diags]
        if any(d.severity == "error" for d in parse_diags):
            return all_diags, None

        val_diags = validate(program, registry=self._registry)
        all_diags.extend(val_diags)
        return all_diags, program


_DEFAULT_PYTHON_MODE = PythonMode()


def transpile_python(source: str) -> PipelineResult:
    """Bequemer Einstiegspunkt: übersetzt Qodely-Cheap-Quelltext deterministisch in Python."""
    return _DEFAULT_PYTHON_MODE.transpile(source)


def validate_python(source: str) -> PipelineResult:
    """Bequemer Einstiegspunkt: validiert Qodely-Cheap-Quelltext im Python-Modus."""
    return _DEFAULT_PYTHON_MODE.validate(source)
