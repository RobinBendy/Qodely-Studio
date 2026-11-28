"""Semantischer Validator für Qodely-Cheap-ASTs (Python-Modus, VAL001–VAL008)."""

from __future__ import annotations

import keyword
from dataclasses import dataclass

from qodely_cheap.common.diagnostics import Diagnostic, SourceSpan

from .ast_nodes import (
    AttrAccessExpr,
    BinaryOpExpr,
    BoolLiteral,
    CallExpr,
    ChainedCommand,
    CommandCall,
    CommentNode,
    ExprNode,
    IdentExpr,
    NLiteral,
    NoneLiteral,
    NumberLiteral,
    Program,
    StmtNode,
    UnaryOpExpr,
)
from .interpolation import split_n_interpolation
from .lexer import tokenize
from .parser import parse_expression
from .registry import CommandRegistry, CommandSpec, ParamSpec, get_default_registry

_ASSIGN_COMMANDS: frozenset[str] = frozenset({"B1", "B2", "B3", "B4", "B5"})

# Aufrufbefehle, die E6-Keyword-Argumente in ihren variadischen Argument-Positionen akzeptieren:
# Mapping: Befehls-ID -> Index des ersten zulässigen Keyword-Arguments
_KWARG_CALL_START_INDEX: dict[str, int] = {
    "E3": 1,  # E3(name, *args)
    "F1": 0,  # F1(*vals)
    "F3": 1,  # F3(tmpl, *args)
    "J5": 2,  # J5(module, func, *args)
    "M2": 1,  # M2(cls, *args)
    "M5": 2,  # M5(obj, method, *args)
    "M6": 1,  # M6(method, *args)
}


def _is_valid_identifier(value: str) -> bool:
    """Prüft, ob ein String ein gültiger Python-Bezeichner und kein Keyword ist."""
    return bool(value) and value.isidentifier() and not keyword.iskeyword(value)


def _is_valid_module_name(value: str) -> bool:
    """Prüft einen gepunkteten Python-Modulnamen (z. B. 'math' oder 'os.path')."""
    if not value:
        return False
    segments = value.split(".")
    return all(_is_valid_identifier(seg) for seg in segments)


def _extract_ident(node: ExprNode) -> str | None:
    """Extrahiert einen Bezeichnernamen aus NLiteral oder IdentExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    return None


def _extract_dotted_ident(node: ExprNode) -> str | None:
    """Extrahiert eine gepunktete Bezeichnerkette (z. B. urllib.parse) aus IdentExpr/AttrAccessExpr."""
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        base = _extract_dotted_ident(node.obj)
        if base is None:
            return None
        return f"{base}.{node.attr}"
    return None


def _extract_module_name(node: ExprNode) -> str | None:
    """Extrahiert einen Modulnamen aus NLiteral, IdentExpr oder gepunktetem AttrAccessExpr."""
    if isinstance(node, NLiteral):
        return node.value
    return _extract_dotted_ident(node)


@dataclass(slots=True)
class _ValidationScope:
    """Kontext-Stack für umschließende Schleifen- und Funktionsblöcke."""

    loop_depth: int = 0
    func_depth: int = 0

    def child_for(self, command_id: str) -> _ValidationScope:
        """Berechnet den Kind-Scope beim Betreten eines Block-Befehls."""
        if command_id in ("D1", "D2"):
            return _ValidationScope(loop_depth=self.loop_depth + 1, func_depth=self.func_depth)
        if command_id == "E1":
            # Eine neue Funktion setzt Schleifenkontext zurück (break/continue darf nicht aus def springen)
            return _ValidationScope(loop_depth=0, func_depth=self.func_depth + 1)
        if command_id == "M1":
            # Ein Klassenrumpf setzt sowohl Schleifen- als auch Funktionskontext zurück
            return _ValidationScope(loop_depth=0, func_depth=0)
        return _ValidationScope(loop_depth=self.loop_depth, func_depth=self.func_depth)


class Validator:
    """Validiert einen Qodely-Cheap-AST gegen die CommandRegistry (VAL001–VAL008)."""

    def __init__(self, registry: CommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_registry()
        self._diagnostics: list[Diagnostic] = []

    def validate(self, program: Program) -> list[Diagnostic]:
        """Prüft ein gesamtes Program und liefert eine deterministische Diagnoseliste."""
        self._diagnostics = []
        root_scope = _ValidationScope()
        for stmt in program.statements:
            self._validate_stmt(stmt, root_scope)
        return self._diagnostics

    def _add_error(
        self,
        code: str,
        message: str,
        span: SourceSpan,
        *,
        hint: str | None = None,
    ) -> None:
        self._diagnostics.append(
            Diagnostic(
                code=code,
                severity="error",
                message=message,
                line=span.line,
                column=span.column,
                length=max(1, span.length),
                hint=hint,
            )
        )

    def _validate_stmt(self, node: StmtNode, scope: _ValidationScope) -> None:
        if isinstance(node, CommentNode):
            return
        if isinstance(node, ChainedCommand):
            self._validate_chained(node, scope)
            return
        if isinstance(node, CallExpr):
            self._validate_call_expr(node, scope)
            return
        self._validate_command(
            node,
            is_statement=True,
            scope=scope,
            in_chain=False,
            allow_kwarg=False,
        )

    def _validate_chained(self, chain: ChainedCommand, scope: _ValidationScope) -> None:
        self._validate_command(
            chain.head,
            is_statement=True,
            scope=scope,
            in_chain=True,
            allow_kwarg=False,
        )

        prev_id = chain.head.command_id
        seen_bare_except = False
        has_except_or_finally = False

        for clause in chain.clauses:
            clause_spec = self._registry.get(clause.command_id)
            if clause_spec is None:
                self._add_error(
                    "VAL001",
                    f"Unbekannter Befehl '{clause.command_id}' in Kontrollkette.",
                    clause.span,
                )
                continue

            if prev_id not in clause_spec.chain_after:
                allowed = ", ".join(clause_spec.chain_after) if clause_spec.chain_after else "keinem Befehl"
                self._add_error(
                    "VAL006",
                    f"Befehl '{clause.command_id}' darf nicht unmittelbar nach '{prev_id}' stehen.",
                    clause.span,
                    hint=f"'{clause.command_id}' ist nur direkt nach {allowed} zulässig.",
                )

            if clause.command_id == "I2":
                has_except_or_finally = True
                if seen_bare_except:
                    self._add_error(
                        "VAL006",
                        "Nach einer allgemeinen 'I2'-Klausel (except ohne Ausnahmetyp) darf keine weitere 'I2'-Klausel folgen.",
                        clause.span,
                        hint="Setze ein allgemeines 'I2 { ... }' immer als letzte except-Klausel.",
                    )
                if len(clause.args) == 0:
                    seen_bare_except = True
            elif clause.command_id == "I3":
                has_except_or_finally = True

            self._validate_command(
                clause,
                is_statement=True,
                scope=scope,
                in_chain=True,
                allow_kwarg=False,
            )
            prev_id = clause.command_id

        if chain.head.command_id == "I1" and not has_except_or_finally:
            self._add_error(
                "VAL006",
                "Befehl 'I1' (try) benötigt mindestens eine 'I2' (except)- oder 'I3' (finally)-Klausel.",
                chain.head.span,
            )

    def _validate_expr(
        self,
        node: ExprNode,
        scope: _ValidationScope,
        *,
        allow_kwarg: bool = False,
        skip_interpolation: bool = False,
    ) -> None:
        if isinstance(node, IdentExpr):
            if keyword.iskeyword(node.name):
                self._add_error(
                    "VAL004",
                    f"Python-Schlüsselwort '{node.name}' darf nicht als Variablenbezeichner verwendet werden.",
                    node.span,
                    hint="Wähle einen anderen Variablennamen.",
                )
            return

        if isinstance(node, NLiteral):
            if not skip_interpolation:
                self._validate_n_interpolation(node, scope)
            return

        if isinstance(node, (NumberLiteral, BoolLiteral, NoneLiteral)):
            return

        if isinstance(node, AttrAccessExpr):
            self._validate_expr(node.obj, scope, allow_kwarg=False)
            if not _is_valid_identifier(node.attr):
                self._add_error(
                    "VAL004",
                    f"Ungültiger Attributname '{node.attr}'.",
                    node.span,
                    hint="Attributnamen müssen gültige Python-Bezeichner und keine Schlüsselwörter sein.",
                )
            return

        if isinstance(node, CallExpr):
            self._validate_call_expr(node, scope)
            return

        if isinstance(node, BinaryOpExpr):
            self._validate_expr(node.left, scope, allow_kwarg=False)
            self._validate_expr(node.right, scope, allow_kwarg=False)
            return

        if isinstance(node, UnaryOpExpr):
            self._validate_expr(node.operand, scope, allow_kwarg=False)
            return

        if isinstance(node, CommandCall):
            self._validate_command(
                node,
                is_statement=False,
                scope=scope,
                in_chain=False,
                allow_kwarg=allow_kwarg,
            )

    def _validate_call_expr(self, node: CallExpr, scope: _ValidationScope) -> None:
        self._validate_expr(node.callee, scope, allow_kwarg=False)
        seen_kwarg = False
        seen_kwarg_names: set[str] = set()
        for arg in node.args:
            if isinstance(arg, CommandCall) and arg.command_id == "E6":
                seen_kwarg = True
                if arg.args:
                    kw_name = _extract_ident(arg.args[0])
                    if kw_name is not None:
                        if kw_name in seen_kwarg_names:
                            self._add_error(
                                "VAL008",
                                f"Doppeltes Keyword-Argument '{kw_name}' im direkten Aufruf.",
                                arg.span,
                            )
                        else:
                            seen_kwarg_names.add(kw_name)
            elif seen_kwarg:
                self._add_error(
                    "VAL008",
                    "Positionsargument darf in einem Aufruf nicht nach einem E6-Keyword-Argument stehen.",
                    arg.span,
                    hint="Setze alle Positionsargumente vor alle E6(...)-Keyword-Argumente.",
                )
            self._validate_expr(arg, scope, allow_kwarg=True)

    def _validate_n_interpolation(self, node: NLiteral, scope: _ValidationScope) -> None:
        segments = split_n_interpolation(node.value)
        if segments is None:
            return
        for seg in segments:
            if not seg.is_expr:
                continue
            base_col = node.span.column + 2 + seg.offset
            tokens, lex_diags = tokenize(seg.text)
            if lex_diags:
                for diag in lex_diags:
                    self._diagnostics.append(
                        Diagnostic(
                            code=diag.code,
                            severity=diag.severity,
                            message=f"Ungültiger Interpolationsausdruck {{{seg.text}}}: {diag.message}",
                            line=node.span.line,
                            column=base_col + max(0, diag.column - 1),
                            length=diag.length,
                            hint=diag.hint,
                        )
                    )
                continue
            expr, parse_diags = parse_expression(tokens)
            if parse_diags:
                for diag in parse_diags:
                    self._diagnostics.append(
                        Diagnostic(
                            code=diag.code,
                            severity=diag.severity,
                            message=f"Ungültiger Interpolationsausdruck {{{seg.text}}}: {diag.message}",
                            line=node.span.line,
                            column=base_col + max(0, diag.column - 1),
                            length=diag.length,
                            hint=diag.hint,
                        )
                    )
                continue
            if expr is not None:
                before = len(self._diagnostics)
                self._validate_expr(expr, scope, allow_kwarg=False)
                for idx in range(before, len(self._diagnostics)):
                    orig = self._diagnostics[idx]
                    self._diagnostics[idx] = Diagnostic(
                        code=orig.code,
                        severity=orig.severity,
                        message=orig.message,
                        line=node.span.line,
                        column=base_col + max(0, orig.column - 1),
                        length=orig.length,
                        hint=orig.hint,
                    )

    def _validate_command(
        self,
        node: CommandCall,
        *,
        is_statement: bool,
        scope: _ValidationScope,
        in_chain: bool,
        allow_kwarg: bool,
    ) -> None:
        spec = self._registry.get(node.command_id)
        if spec is None:
            self._add_error(
                "VAL001",
                f"Unbekannter Befehl '{node.command_id}'.",
                node.span,
                hint="Prüfe die Befehlsreferenz für gültige Befehle der Klassen A–M.",
            )
            return

        # VAL002: Statement vs. Expression Kontext
        if is_statement and spec.role == "expression":
            self._add_error(
                "VAL002",
                f"Befehl '{spec.id}' ({spec.name}) ist ein Ausdruck und darf nicht als eigenständige Anweisung stehen.",
                node.span,
                hint=f"Verwende '{spec.id}' innerhalb einer Zuweisung (z. B. B1) oder Ausgabe (z. B. F1).",
            )
        elif not is_statement and spec.role == "statement":
            self._add_error(
                "VAL002",
                f"Befehl '{spec.id}' ({spec.name}) ist eine Anweisung und darf nicht in Ausdrucksposition verwendet werden.",
                node.span,
                hint=f"Schreibe '{spec.id}' auf Anweisungsebene statt als Argument.",
            )

        # VAL008: E6 (Keyword-Argument) darf nur direkt in Aufrufbefehlen stehen
        if spec.id == "E6" and not allow_kwarg:
            self._add_error(
                "VAL008",
                "Keyword-Argument 'E6' darf nur als direktes Argument in Aufrufbefehlen (E3, J5, M2, M5, M6, F1, F3) stehen.",
                node.span,
                hint='Nutze E6(N"name", wert) z. B. innerhalb von E3(...), M5(...), J5(...) oder F1(...).',
            )

        # VAL006: Alleinstehende Kettenklausel oder unvollständiges try
        if not in_chain:
            if spec.chain_after:
                allowed = ", ".join(spec.chain_after)
                self._add_error(
                    "VAL006",
                    f"Kettenbefehl '{spec.id}' ({spec.name}) darf nicht allein stehen.",
                    node.span,
                    hint=f"'{spec.id}' muss unmittelbar auf {allowed} folgen.",
                )
            elif spec.id == "I1":
                self._add_error(
                    "VAL006",
                    "Befehl 'I1' (try) benötigt mindestens eine nachfolgende 'I2' (except)- oder 'I3' (finally)-Klausel.",
                    node.span,
                    hint="Ergänze nach 'I1 { ... }' mindestens 'I2 { ... }' oder 'I3 { ... }'.",
                )

        # VAL007: Kontextregeln (require_inside)
        if spec.require_inside:
            self._check_require_inside(node, spec, scope)

        # VAL005: Block-Pflicht / Block-Verbot
        if spec.requires_block and node.block is None:
            self._add_error(
                "VAL005",
                f"Befehl '{spec.id}' ({spec.name}) erfordert einen Code-Block '{{ ... }}'.",
                node.span,
                hint=f"Signatur: {spec.signature_qodely()}",
            )
        elif not spec.allows_block and node.block is not None:
            self._add_error(
                "VAL005",
                f"Befehl '{spec.id}' ({spec.name}) erlaubt keinen Code-Block '{{ ... }}'.",
                node.span,
            )

        # VAL003: Parameteranzahl inkl. variadisch & even_args
        self._check_arity(node, spec)

        # VAL004 & VAL008: Parametertypen, Kwarg-Reihenfolge und Unterausdrücke
        self._check_arguments(node, spec, scope)

        # Blockinhalt im passenden Kind-Scope prüfen
        if node.block is not None:
            child_scope = scope.child_for(spec.id)
            for inner in node.block:
                self._validate_stmt(inner, child_scope)

    def _check_require_inside(
        self,
        node: CommandCall,
        spec: CommandSpec,
        scope: _ValidationScope,
    ) -> None:
        req = set(spec.require_inside)
        if req <= {"D1", "D2"} and scope.loop_depth == 0:
            self._add_error(
                "VAL007",
                f"Befehl '{spec.id}' ({spec.name}) darf nur innerhalb einer Schleife (D1/D2) verwendet werden.",
                node.span,
            )
        elif req == {"E1"} and scope.func_depth == 0:
            self._add_error(
                "VAL007",
                f"Befehl '{spec.id}' ({spec.name}) darf nur innerhalb einer Funktion (E1) verwendet werden.",
                node.span,
            )

    def _check_arity(self, node: CommandCall, spec: CommandSpec) -> None:
        count = len(node.args)
        min_args = spec.min_args()
        max_args = spec.max_args()

        if count < min_args:
            self._add_error(
                "VAL003",
                f"Befehl '{spec.id}' ({spec.name}) erwartet mindestens {min_args} Argument(e), erhalten: {count}.",
                node.span,
                hint=f"Signatur: {spec.signature_qodely()}",
            )
        elif max_args is not None and count > max_args:
            self._add_error(
                "VAL003",
                f"Befehl '{spec.id}' ({spec.name}) erwartet höchstens {max_args} Argument(e), erhalten: {count}.",
                node.span,
                hint=f"Signatur: {spec.signature_qodely()}",
            )

        if spec.even_args and count % 2 != 0:
            self._add_error(
                "VAL003",
                f"Befehl '{spec.id}' ({spec.name}) erfordert eine gerade Anzahl von Schlüssel-Wert-Argumenten, erhalten: {count}.",
                node.span,
                hint='Übergib Paare aus Schlüssel und Wert, z. B. G2(N"a", 1, N"b", 2).',
            )

    def _check_arguments(
        self,
        node: CommandCall,
        spec: CommandSpec,
        scope: _ValidationScope,
    ) -> None:
        kwarg_start = _KWARG_CALL_START_INDEX.get(spec.id)
        seen_kwarg = False
        seen_kwarg_names: set[str] = set()
        seen_e1_params: set[str] = set()
        seen_m1_fields: set[str] = set()

        for idx, arg in enumerate(node.args):
            param_spec = self._param_for_index(spec, idx)
            can_be_kwarg = kwarg_start is not None and idx >= kwarg_start

            # VAL008: Keyword-Argument-Regeln in Aufrufen
            if can_be_kwarg:
                if isinstance(arg, CommandCall) and arg.command_id == "E6":
                    seen_kwarg = True
                    if arg.args:
                        kw_name = _extract_ident(arg.args[0])
                        if kw_name is not None:
                            if kw_name in seen_kwarg_names:
                                self._add_error(
                                    "VAL008",
                                    f"Doppeltes Keyword-Argument '{kw_name}' im Aufruf '{spec.id}'.",
                                    arg.span,
                                )
                            else:
                                seen_kwarg_names.add(kw_name)
                elif seen_kwarg:
                    self._add_error(
                        "VAL008",
                        f"Positionsargument darf im Aufruf '{spec.id}' nicht nach einem E6-Keyword-Argument stehen.",
                        arg.span,
                        hint="Setze alle Positionsargumente vor alle E6(...)-Keyword-Argumente.",
                    )

            if param_spec is not None:
                self._check_param_type(node, spec, param_spec, arg)

            # E1: Doppelte Parameternamen prüfen
            if spec.id == "E1" and idx >= 1:
                param_name = _extract_ident(arg)
                if param_name is not None:
                    if param_name in seen_e1_params:
                        self._add_error(
                            "VAL004",
                            f"Doppelter Parametername '{param_name}' in Funktionsdefinition E1.",
                            arg.span,
                        )
                    else:
                        seen_e1_params.add(param_name)

            # M1: Doppelte Auto-Konstruktor-Feldnamen (Kleinbuchstaben) prüfen
            if spec.id == "M1" and idx >= 1:
                member_name = _extract_ident(arg)
                if member_name is not None and member_name and not member_name[0].isupper():
                    if member_name in seen_m1_fields:
                        self._add_error(
                            "VAL004",
                            f"Doppeltes Auto-Konstruktor-Feld '{member_name}' in Klassendefinition M1.",
                            arg.span,
                        )
                    else:
                        seen_m1_fields.add(member_name)

            # Bereits per identifier/module_name geprüfte Literale/Bezeichner nicht doppelt melden
            if param_spec is not None and param_spec.param_type == "identifier" and isinstance(
                arg, (NLiteral, IdentExpr)
            ):
                continue
            if param_spec is not None and param_spec.param_type == "module_name" and isinstance(
                arg, (NLiteral, IdentExpr, AttrAccessExpr)
            ):
                continue

            skip_interp = spec.id == "F3" and idx == 0
            self._validate_expr(
                arg,
                scope,
                allow_kwarg=can_be_kwarg,
                skip_interpolation=skip_interp,
            )

    def _param_for_index(self, spec: CommandSpec, index: int) -> ParamSpec | None:
        if not spec.params:
            return None
        if index < len(spec.params):
            return spec.params[index]
        last = spec.params[-1]
        if last.variadic:
            return last
        return None

    def _check_param_type(
        self,
        cmd_node: CommandCall,
        spec: CommandSpec,
        param: ParamSpec,
        arg: ExprNode,
    ) -> None:
        ptype = param.param_type

        if ptype == "identifier":
            # B1–B5 erlauben ab v0.1.1 zusätzlich AttrAccessExpr als Zuweisungsziel (z. B. self.stand)
            if (
                spec.id in _ASSIGN_COMMANDS
                and param.name == "name"
                and isinstance(arg, AttrAccessExpr)
            ):
                return
            ident = _extract_ident(arg)
            if ident is None:
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen Bezeichner (z. B. name oder N\"name\").",
                    arg.span,
                    hint='Schreibe einen gültigen Bezeichner direkt (z. B. mein_name) oder als N"mein_name".',
                )
                return
            if not _is_valid_identifier(ident):
                reason = (
                    "ist ein reserviertes Python-Schlüsselwort"
                    if keyword.iskeyword(ident)
                    else "ist kein gültiger Python-Bezeichner"
                )
                display = f'N"{ident}"' if isinstance(arg, NLiteral) else f"'{ident}'"
                self._add_error(
                    "VAL004",
                    f"Ungültiger Bezeichner {display} für Parameter '{param.name}' von '{spec.id}': {reason}.",
                    arg.span,
                    hint="Bezeichner müssen mit Buchstabe oder '_' beginnen, nur aus [A-Za-z0-9_] bestehen und dürfen kein Python-Keyword sein.",
                )
            return

        if ptype == "module_name":
            mod_name = _extract_module_name(arg)
            if mod_name is None:
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen Modulnamen (z. B. math, urllib.parse oder N\"math\").",
                    arg.span,
                    hint='Beispiel: J1(math), J1(urllib.parse) oder J1(N"os.path").',
                )
                return
            if not _is_valid_module_name(mod_name):
                display = f'N"{mod_name}"' if isinstance(arg, NLiteral) else f"'{mod_name}'"
                self._add_error(
                    "VAL004",
                    f"Ungültiger Modulname {display} für Parameter '{param.name}' von '{spec.id}'.",
                    arg.span,
                    hint='Ein Modulname besteht aus gültigen, mit Punkt getrennten Python-Bezeichnern (z. B. os.path oder N"os.path").',
                )
            return

        if ptype == "number":
            if isinstance(arg, NLiteral):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl, aber N\"{arg.value}\" ist ein Namen-/Textliteral.",
                    arg.span,
                    hint='N"..." steht ausschließlich für Namen/Text, niemals für Zahlen. Schreibe Zahlen direkt ohne N (z. B. 10 oder 3.5).',
                )
                return
            if isinstance(arg, (BoolLiteral, NoneLiteral)):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl oder einen numerischen Ausdruck.",
                    arg.span,
                )
            return

        if ptype == "bool":
            if isinstance(arg, (NLiteral, NumberLiteral, NoneLiteral)):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen booleschen Ausdruck (True/False).",
                    arg.span,
                )
            return

        if ptype == "text":
            if isinstance(arg, (NumberLiteral, BoolLiteral, NoneLiteral)):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet Text (N\"...\" oder String-Ausdruck).",
                    arg.span,
                )
            return

        # ptype == "expr": alle gültigen Ausdrucksknoten erlaubt (Unterprüfung erfolgt in _validate_expr)


def validate(
    program: Program,
    registry: CommandRegistry | None = None,
) -> list[Diagnostic]:
    """Validiert einen geparsten Qodely-Cheap-AST deterministisch."""
    return Validator(registry).validate(program)
