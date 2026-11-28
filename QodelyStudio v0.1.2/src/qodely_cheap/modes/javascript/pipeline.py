"""Vollständige Übersetzungs- und Validierungs-Pipeline für den JavaScript-Modus."""

from __future__ import annotations

from typing import Any

from qodely_cheap.common.diagnostics import Diagnostic
from qodely_cheap.common.mode_interface import (
    ModeInfo,
    PipelineResult,
    SUPPORTED_MODES,
)
from qodely_cheap.modes.python.ast_nodes import ChainedCommand, CommandCall, CommentNode, Program
from qodely_cheap.modes.python.lexer import tokenize
from qodely_cheap.modes.python.parser import Parser
from qodely_cheap.modes.python.tokens import Token, TokenType

from .registry import JSCommandRegistry, get_default_js_registry
from .transpiler import transpile_js_ast
from .validator import validate_js

_JS_MODE_INFO: ModeInfo = next(m for m in SUPPORTED_MODES if m.id == "javascript")

# Im JavaScript-Modus ist I4 (throw) eine eigenständige Anweisung und KEINE try-Kettenklausel.
_JS_CHAIN_CONTINUATIONS: dict[str, frozenset[str]] = {
    "C1": frozenset({"C2", "C3"}),
    "I1": frozenset({"I2", "I3"}),
}


class _JSParser(Parser):
    """JS-spezifische Parser-Erweiterung mit JS-Kettenregeln (C1->C2/C3, I1->I2/I3)."""

    _MODE: str = "javascript"

    def _parse_statement(self) -> CommandCall | ChainedCommand:
        head = self._parse_command_call(allow_block=True)

        clauses: list[CommandCall] = []
        allowed_continuations = _JS_CHAIN_CONTINUATIONS.get(head.command_id)
        if allowed_continuations is not None and head.block is not None:
            while True:
                look_idx = self._pos
                while (
                    look_idx < len(self._tokens)
                    and self._tokens[look_idx].type == TokenType.COMMENT
                ):
                    look_idx += 1
                next_tok = (
                    self._tokens[look_idx]
                    if look_idx < len(self._tokens)
                    else self._tokens[-1]
                )
                if (
                    next_tok.type == TokenType.COMMAND
                    and next_tok.value in allowed_continuations
                ):
                    leading_comments: list[CommentNode] = []
                    while self._current().type == TokenType.COMMENT:
                        leading_comments.append(self._parse_comment())
                    clause = self._parse_command_call(allow_block=True)
                    clause.leading_comments = leading_comments
                    if clause.block is None:
                        self._add_error(
                            "PAR010",
                            f"Kettenklausel '{clause.command_id}' benötigt einen eigenen Code-Block '{{ ... }}'.",
                            clause.span,
                            hint=f"Ergänze '{{ ... }}' direkt hinter {clause.command_id}.",
                        )
                    clauses.append(clause)
                else:
                    break

        if self._current().type == TokenType.SEMI:
            self._advance()

        if clauses:
            return ChainedCommand(head=head, clauses=clauses, span=head.span)
        return head


def parse_js(tokens: list[Token]) -> tuple[Program, list[Diagnostic]]:
    """Parst eine Token-Folge mit JS-Kettenregeln in einen Program-AST."""
    return _JSParser(tokens).parse()


class JavaScriptMode:
    """Implementierung des LanguageMode-Protokolls für das Zielsystem JavaScript (ES2022+)."""

    info: ModeInfo = _JS_MODE_INFO

    def __init__(self, registry: JSCommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_js_registry()

    @property
    def registry(self) -> JSCommandRegistry:
        """Liefert die aktive JSCommandRegistry dieses Modus."""
        return self._registry

    def validate(self, source: str) -> PipelineResult:
        """Prüft Qodely-Cheap-Quelltext im JavaScript-Modus ohne Codeausgabe."""
        diagnostics, _program = self._analyze(source)
        warnings = [d for d in diagnostics if d.severity == "warning"]
        errors = [d for d in diagnostics if d.severity == "error"]
        return PipelineResult(
            ok=len(errors) == 0,
            mode=self.info.id,
            source=source,
            python_code=None,
            js_code=None,
            output_code=None,
            diagnostics=diagnostics,
            ast_valid=False,
            warnings=warnings,
        )

    def transpile(self, source: str) -> PipelineResult:
        """Parst, validiert und transpiliert Qodely-Cheap deterministisch in ES2022+ JavaScript."""
        diagnostics, program = self._analyze(source)
        warnings = [d for d in diagnostics if d.severity == "warning"]
        errors = [d for d in diagnostics if d.severity == "error"]

        if errors or program is None:
            return PipelineResult(
                ok=False,
                mode=self.info.id,
                source=source,
                python_code=None,
                js_code=None,
                output_code=None,
                diagnostics=diagnostics,
                ast_valid=False,
                warnings=warnings,
            )

        js_code = transpile_js_ast(program, registry=self._registry)
        return PipelineResult(
            ok=True,
            mode=self.info.id,
            source=source,
            python_code=None,
            js_code=js_code,
            output_code=js_code,
            diagnostics=diagnostics,
            ast_valid=True,
            warnings=warnings,
        )

    def export_registry_json(self) -> dict[str, Any]:
        """Liefert das maschinenlesbare JavaScript-Befehlsregister (Klassen N & A–M)."""
        return self._registry.to_json_dict()

    def export_registry_markdown(self) -> str:
        """Liefert die vollständige Markdown-Befehlsreferenz für den JavaScript-Modus."""
        return self._registry.to_markdown()

    def _analyze(self, source: str) -> tuple[list[Diagnostic], Program | None]:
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

        program, parse_diags = parse_js(tokens)
        all_diags = [*lex_diags, *parse_diags]
        if any(d.severity == "error" for d in parse_diags):
            return all_diags, None

        val_diags = validate_js(program, registry=self._registry)
        all_diags.extend(val_diags)
        return all_diags, program


_DEFAULT_JS_MODE = JavaScriptMode()


def transpile_javascript(source: str) -> PipelineResult:
    """Bequemer Einstiegspunkt: übersetzt Qodely-Cheap-Quelltext deterministisch in JavaScript."""
    return _DEFAULT_JS_MODE.transpile(source)


def validate_javascript(source: str) -> PipelineResult:
    """Bequemer Einstiegspunkt: validiert Qodely-Cheap-Quelltext im JavaScript-Modus."""
    return _DEFAULT_JS_MODE.validate(source)
