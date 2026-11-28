"""Semantischer Validator für Qodely-Cheap-ASTs im JavaScript-Modus (VAL001–VAL008)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from qodely_cheap.common.diagnostics import Diagnostic, SourceSpan
from qodely_cheap.modes.python.ast_nodes import (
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
    SliceExpr,
    StmtNode,
    UnaryOpExpr,
)
from qodely_cheap.modes.python.interpolation import split_n_interpolation
from qodely_cheap.modes.python.lexer import tokenize
from qodely_cheap.modes.python.parser import parse_expression

from .registry import (
    JSCommandRegistry,
    JSCommandSpec,
    JSParamSpec,
    get_default_js_registry,
)

_JS_IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")

_JS_RESERVED_WORDS: frozenset[str] = frozenset(
    {
        "await",
        "break",
        "case",
        "catch",
        "class",
        "const",
        "continue",
        "debugger",
        "default",
        "delete",
        "do",
        "else",
        "enum",
        "export",
        "extends",
        "false",
        "finally",
        "for",
        "function",
        "if",
        "implements",
        "import",
        "in",
        "instanceof",
        "interface",
        "let",
        "new",
        "null",
        "package",
        "private",
        "protected",
        "public",
        "return",
        "static",
        "super",
        "switch",
        "this",
        "throw",
        "true",
        "try",
        "typeof",
        "var",
        "void",
        "while",
        "with",
        "yield",
    }
)

_JS_PROTECTED_GLOBALS: frozenset[str] = frozenset(
    {
        "console",
        "Math",
        "JSON",
        "Array",
        "Object",
        "Error",
        "Promise",
        "Set",
        "Map",
        "Number",
        "String",
        "Boolean",
        "Date",
        "RegExp",
        "Symbol",
        "BigInt",
        "globalThis",
        "undefined",
        "NaN",
        "Infinity",
    }
)

_ATTR_ASSIGN_COMMANDS: frozenset[str] = frozenset({"B1", "B3", "B4", "B5"})


def _is_valid_js_identifier(value: str) -> bool:
    """Prüft, ob ein String ein gültiger JavaScript-Bezeichner (kein reserviertes Wort) ist."""
    return bool(value) and bool(_JS_IDENT_RE.match(value)) and value not in _JS_RESERVED_WORDS


def _is_valid_js_property_name(value: str) -> bool:
    """Prüft einen gültigen JavaScript-Attribut-/Methodennamen (z. B. auch 'delete' oder 'constructor')."""
    return bool(value) and bool(_JS_IDENT_RE.match(value))


def _extract_ident(node: ExprNode) -> str | None:
    """Extrahiert einen Bezeichnernamen aus NLiteral oder IdentExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    return None


def _extract_dotted_ident(node: ExprNode) -> str | None:
    """Extrahiert eine gepunktete Bezeichnerkette (z. B. node.fs) aus IdentExpr/AttrAccessExpr."""
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        base = _extract_dotted_ident(node.obj)
        if base is None:
            return None
        return f"{base}.{node.attr}"
    return None


def _extract_module_specifier(node: ExprNode) -> str | None:
    """Extrahiert einen ES-Modulbezeichner (z. B. 'node:fs', './mod.js' oder Bezeichner)."""
    if isinstance(node, NLiteral):
        return node.value
    return _extract_dotted_ident(node)


@dataclass(slots=True)
class _JSValidationScope:
    """Kontext-Stack für umschließende Schleifen-, Funktions- und Klassenblöcke."""

    loop_depth: int = 0
    func_depth: int = 0
    in_class: bool = False
    consts: set[str] = field(default_factory=set)
    shadowed: set[str] = field(default_factory=set)
    parent: _JSValidationScope | None = None
    is_fn_root: bool = False

    def is_const_in_fn(self, name: str) -> bool:
        """Prüft, ob 'name' in diesem oder einem umschließenden Block derselben Funktion als const gebunden ist."""
        cur: _JSValidationScope | None = self
        while cur is not None:
            if name in cur.shadowed:
                return False
            if name in cur.consts:
                return True
            if cur.is_fn_root:
                return False
            cur = cur.parent
        return False

    def is_const_in_any_enclosing(self, name: str) -> bool:
        """Prüft, ob 'name' in diesem oder einem beliebigen umschließenden Scope als const gebunden ist."""
        cur: _JSValidationScope | None = self
        while cur is not None:
            if name in cur.shadowed:
                return False
            if name in cur.consts:
                return True
            cur = cur.parent
        return False

    def child_for(
        self,
        command_id: str,
        *,
        bound_mutable: list[str] | None = None,
    ) -> _JSValidationScope:
        """Berechnet den Kind-Scope beim Betreten eines Block-Befehls."""
        initial_shadowed = set(bound_mutable or ())
        if command_id in ("D1", "D2"):
            return _JSValidationScope(
                loop_depth=self.loop_depth + 1,
                func_depth=self.func_depth,
                in_class=False,
                shadowed=initial_shadowed,
                parent=self,
            )
        if command_id in ("E1", "E5"):
            return _JSValidationScope(
                loop_depth=0,
                func_depth=self.func_depth + 1,
                in_class=False,
                shadowed=initial_shadowed,
                parent=self,
                is_fn_root=True,
            )
        if command_id == "M1":
            return _JSValidationScope(
                loop_depth=0,
                func_depth=0,
                in_class=True,
                shadowed=initial_shadowed,
                parent=self,
                is_fn_root=True,
            )
        return _JSValidationScope(
            loop_depth=self.loop_depth,
            func_depth=self.func_depth,
            in_class=False,
            shadowed=initial_shadowed,
            parent=self,
        )


class JSValidator:
    """Validiert einen Qodely-Cheap-AST gegen die JSCommandRegistry (VAL001–VAL008)."""

    def __init__(self, registry: JSCommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_js_registry()
        self._diagnostics: list[Diagnostic] = []

    def validate(self, program: Program) -> list[Diagnostic]:
        """Prüft ein gesamtes Program und liefert eine deterministische Diagnoseliste."""
        self._diagnostics = []
        root_scope = _JSValidationScope()
        for stmt in program.statements:
            self._validate_stmt(stmt, root_scope)
        self._check_duplicate_declarations(program.statements)
        return self._diagnostics

    def _check_duplicate_declarations(self, stmts: list[StmtNode]) -> None:
        """Erkennt doppelte Klassen- (M1) und Funktionsdeklarationen (E1/E5) im selben Block."""
        seen_decls: dict[str, tuple[str, int]] = {}
        for stmt in stmts:
            parts = stmt.all_parts if isinstance(stmt, ChainedCommand) else [stmt]
            for part in parts:
                if not isinstance(part, CommandCall):
                    continue
                if part.command_id in ("M1", "E1", "E5") and part.args:
                    name = _extract_ident(part.args[0])
                    if name is not None:
                        kind = "Klasse" if part.command_id == "M1" else "Funktion"
                        if name in seen_decls:
                            prev_kind, prev_line = seen_decls[name]
                            self._add_error(
                                "VAL007",
                                f"{kind} '{name}' kollidiert mit bereits definierter {prev_kind} '{name}' (Zeile {prev_line}).",
                                part.args[0].span,
                                hint="JavaScript (ESM) erlaubt keine doppelten Klassen- oder Funktionsdeklarationen im selben Block.",
                            )
                        else:
                            seen_decls[name] = (kind, part.args[0].span.line)
                if part.block:
                    self._check_duplicate_declarations(part.block)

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

    def _validate_stmt(self, stmt: StmtNode, scope: _JSValidationScope) -> None:
        if isinstance(stmt, CommentNode):
            return
        if isinstance(stmt, CallExpr):
            self._validate_expr(stmt, scope)
            return
        if isinstance(stmt, ChainedCommand):
            self._validate_chain(stmt, scope)
            return
        if isinstance(stmt, CommandCall):
            spec = self._registry.get(stmt.command_id)
            if spec is not None and spec.chain_after:
                self._add_error(
                    "VAL006",
                    f"Befehl '{stmt.command_id}' darf nicht alleinstehend verwendet werden.",
                    stmt.span,
                    hint=f"'{stmt.command_id}' muss direkt auf {' oder '.join(spec.chain_after)} folgen.",
                )
            elif stmt.command_id == "I1":
                self._add_error(
                    "VAL006",
                    "JavaScript-try-Block 'I1' benötigt mindestens eine 'I2' (catch) oder 'I3' (finally) Klausel.",
                    stmt.span,
                    hint="Ergänze z. B. I2(err) { ... } oder I3() { ... } direkt nach I1() { ... }.",
                )
            self._validate_command_call(stmt, scope, as_statement=True)

    def _validate_chain(self, chain: ChainedCommand, scope: _JSValidationScope) -> None:
        head = chain.head
        self._validate_command_call(head, scope, as_statement=True)

        if head.command_id == "C1":
            seen_else = False
            for clause in chain.clauses:
                if clause.command_id == "C2":
                    if seen_else:
                        self._add_error(
                            "VAL006",
                            "Befehl 'C2' (else if) darf nicht nach 'C3' (else) stehen.",
                            clause.span,
                        )
                elif clause.command_id == "C3":
                    if seen_else:
                        self._add_error(
                            "VAL006",
                            "Mehrere 'C3' (else)-Zweige in derselben Verzweigung sind unzulässig.",
                            clause.span,
                        )
                    seen_else = True
                else:
                    self._add_error(
                        "VAL006",
                        f"Ungültige Kettenklausel '{clause.command_id}' nach 'C1'.",
                        clause.span,
                        hint="Nach C1 sind nur C2 (else if) und C3 (else) zulässig.",
                    )
                self._validate_command_call(clause, scope, as_statement=True)
            return

        if head.command_id == "I1":
            seen_catch = False
            seen_finally = False
            for clause in chain.clauses:
                if clause.command_id == "I2":
                    if seen_catch:
                        self._add_error(
                            "VAL006",
                            "JavaScript erlaubt höchstens einen 'I2' (catch)-Block je try-Anweisung.",
                            clause.span,
                        )
                    if seen_finally:
                        self._add_error(
                            "VAL006",
                            "'I2' (catch) darf nicht nach 'I3' (finally) stehen.",
                            clause.span,
                        )
                    seen_catch = True
                elif clause.command_id == "I3":
                    if seen_finally:
                        self._add_error(
                            "VAL006",
                            "Mehrere 'I3' (finally)-Blöcke in derselben try-Anweisung sind unzulässig.",
                            clause.span,
                        )
                    seen_finally = True
                else:
                    self._add_error(
                        "VAL006",
                        f"Ungültige Kettenklausel '{clause.command_id}' nach 'I1'.",
                        clause.span,
                        hint="Nach I1 sind im JavaScript-Modus nur I2 (catch) und I3 (finally) zulässig.",
                    )
                self._validate_command_call(clause, scope, as_statement=True)
            if not seen_catch and not seen_finally:
                self._add_error(
                    "VAL006",
                    "JavaScript-try-Block 'I1' benötigt mindestens 'I2' (catch) oder 'I3' (finally).",
                    head.span,
                )
            return

        for clause in chain.clauses:
            self._validate_command_call(clause, scope, as_statement=True)

    def _validate_command_call(
        self,
        call: CommandCall,
        scope: _JSValidationScope,
        *,
        as_statement: bool,
    ) -> None:
        spec = self._registry.get(call.command_id)
        if spec is None:
            self._add_error(
                "VAL001",
                f"Unbekannter JavaScript-Befehl '{call.command_id}'.",
                call.span,
                hint="Prüfe die JS-Befehlsreferenz (Klassen A–M, keine 0er-Befehle).",
            )
            return

        # 1. Rollenprüfung (statement vs. expression)
        if as_statement and spec.role == "expression":
            self._add_error(
                "VAL005",
                f"Befehl '{spec.id}' ({spec.name}) ist ein reiner Ausdruck und keine eigenständige Anweisung.",
                call.span,
                hint=f"Verwende {spec.id}(...) innerhalb von B1/B2/F1/E2 oder einem Ausdruck.",
            )
        elif not as_statement and spec.role == "statement":
            self._add_error(
                "VAL005",
                f"Befehl '{spec.id}' ({spec.name}) ist eine Anweisung und kann nicht als Ausdruck verwendet werden.",
                call.span,
            )

        # 2. Block-Prüfung
        if spec.has_block and call.block is None:
            self._add_error(
                "VAL003",
                f"Befehl '{spec.id}' ({spec.name}) erfordert einen Code-Block '{{ ... }}'.",
                call.span,
            )
        elif not spec.has_block and call.block is not None:
            self._add_error(
                "VAL003",
                f"Befehl '{spec.id}' ({spec.name}) akzeptiert keinen Code-Block '{{ ... }}'.",
                call.span,
            )

        # 3. Kontextprüfung (require_inside)
        if spec.require_inside:
            if set(spec.require_inside) == {"D1", "D2"} and scope.loop_depth <= 0:
                self._add_error(
                    "VAL006",
                    f"Befehl '{spec.id}' ({spec.name}) ist nur innerhalb einer Schleife (D1 oder D2) zulässig.",
                    call.span,
                )
            elif set(spec.require_inside) == {"E1", "E5"} and scope.func_depth <= 0:
                self._add_error(
                    "VAL006",
                    f"Befehl '{spec.id}' ({spec.name}) ist nur innerhalb einer Funktion oder Methode (E1 oder E5) zulässig.",
                    call.span,
                )

        # 4. Argumentanzahl prüfen
        arg_count = len(call.args)
        if arg_count < spec.min_args:
            self._add_error(
                "VAL002",
                f"Befehl '{spec.id}' ({spec.name}) erwartet mindestens {spec.min_args} Argument(e), erhielt aber {arg_count}.",
                call.span,
                hint=f"Signatur: {spec.signature_qodely()}",
            )
        elif spec.max_args is not None and arg_count > spec.max_args:
            self._add_error(
                "VAL002",
                f"Befehl '{spec.id}' ({spec.name}) erwartet höchstens {spec.max_args} Argument(e), erhielt aber {arg_count}.",
                call.span,
                hint=f"Signatur: {spec.signature_qodely()}",
            )

        # 5. Parameter-Typen und Ausdrücke prüfen
        self._validate_args(call, spec, scope)

        # 6. Befehlsspezifische Strukturregeln (VAL007)
        self._validate_special_rules(call, scope)

        # 7. Block-Inhalt rekursiv prüfen
        if call.block is not None:
            bound_mutable: list[str] = []
            if call.command_id in ("E1", "E5") and len(call.args) >= 2:
                for idx, arg in enumerate(call.args[1:]):
                    ident = _extract_ident(arg)
                    if ident is not None and not (scope.in_class and idx == 0 and ident == "self"):
                        bound_mutable.append(ident)
            elif call.command_id in ("D1", "I2") and call.args:
                ident = _extract_ident(call.args[0])
                if ident is not None:
                    bound_mutable.append(ident)
            child_scope = scope.child_for(call.command_id, bound_mutable=bound_mutable)
            for inner_stmt in call.block:
                self._validate_stmt(inner_stmt, child_scope)

    def _validate_args(
        self,
        call: CommandCall,
        spec: JSCommandSpec,
        scope: _JSValidationScope,
    ) -> None:
        params = spec.params
        if not params:
            return

        for idx, arg in enumerate(call.args):
            if idx < len(params):
                param = params[idx]
            elif params[-1].variadic:
                param = params[-1]
            else:
                break

            self._validate_single_arg(call, spec, param, idx, arg, scope)

    def _validate_single_arg(
        self,
        call: CommandCall,
        spec: JSCommandSpec,
        param: JSParamSpec,
        idx: int,
        arg: ExprNode,
        scope: _JSValidationScope,
    ) -> None:
        # Zuweisungsziele bei B1/B3/B4/B5 dürfen auch AttrAccessExpr (z. B. self.stand) sein
        if call.command_id in _ATTR_ASSIGN_COMMANDS and idx == 0 and isinstance(arg, AttrAccessExpr):
            self._validate_expr(arg, scope)
            return

        if param.param_type == "identifier":
            ident = _extract_ident(arg)
            if ident is None:
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen Bezeichner (direkt oder N\"...\").",
                    arg.span,
                )
                return

            # Bei Methoden in M1 (E1/E5) darf der erste Parameter 'self' heißen (wird als implizites this entfernt)
            if (
                scope.in_class
                and call.command_id in ("E1", "E5")
                and idx == 1
                and ident == "self"
            ):
                return

            # Bei Attribut- oder Methodennamen (M3/M4/M5 oder E1/E5-Methodenname) sind JS-Property-Namen erlaubt
            if (
                (call.command_id in ("M3", "M4", "M5") and idx == 1)
                or (scope.in_class and call.command_id in ("E1", "E5") and idx == 0)
            ):
                if not _is_valid_js_property_name(ident):
                    self._add_error(
                        "VAL004",
                        f"Ungültiger JavaScript-Property-/Methodenname '{ident}' in '{spec.id}'.",
                        arg.span,
                    )
                return

            if not _is_valid_js_identifier(ident):
                self._add_error(
                    "VAL004",
                    f"Ungültiger JavaScript-Bezeichner '{ident}' für Parameter '{param.name}' in '{spec.id}'.",
                    arg.span,
                    hint="Verwende einen gültigen JS-Bezeichner (kein reserviertes Schlüsselwort).",
                )
                return

            if (
                ident in _JS_PROTECTED_GLOBALS
                and (
                    (call.command_id in ("B1", "B2", "D1", "I2", "M1") and idx == 0)
                    or (call.command_id in ("E1", "E5") and not scope.in_class)
                    or (call.command_id in ("J1", "J2") and idx == 1)
                )
            ):
                self._add_error(
                    "VAL004",
                    f"Bezeichner '{ident}' überschattet das geschützte JavaScript-Global '{ident}'.",
                    arg.span,
                    hint=f"Wähle einen anderen Namen statt '{ident}', damit Standardfunktionen wie console.log/Math/JSON erhalten bleiben.",
                )
            return

        if param.param_type == "module_name":
            mod = _extract_module_specifier(arg)
            if not mod or not mod.strip():
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen nicht-leeren Modulnamen (z. B. N\"node:fs\").",
                    arg.span,
                )
            return

        if param.param_type == "number":
            if isinstance(arg, NLiteral):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl; N\"...\" ist für Zahlen strikt verboten.",
                    arg.span,
                    hint="Schreibe Zahlen direkt ohne N\"...\", z. B. 42 oder 3.14.",
                )
                return
            if isinstance(arg, (BoolLiteral, NoneLiteral)):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl, kein Literal '{type(arg).__name__}'.",
                    arg.span,
                )
                return

        self._validate_expr(arg, scope)

    def _validate_special_rules(
        self,
        call: CommandCall,
        scope: _JSValidationScope,
    ) -> None:
        if call.command_id == "G2" and len(call.args) % 2 != 0:
            self._add_error(
                "VAL007",
                f"Objekt-Literal 'G2' erwartet eine gerade Anzahl an Schlüssel-Wert-Argumenten (erhalten: {len(call.args)}).",
                call.span,
                hint='Beispiel: G2(N"name", N"Ada", N"alter", 36)',
            )

        if call.command_id == "D3" and len(call.args) == 3:
            step_arg = call.args[2]
            if isinstance(step_arg, NumberLiteral) and step_arg.value == 0:
                self._add_error(
                    "VAL007",
                    "Schrittweite 'step' in D3 darf nicht 0 sein.",
                    step_arg.span,
                )

        if call.command_id == "M1" and len(call.args) >= 2:
            base_count = 0
            seen_fields: set[str] = set()
            for arg in call.args[1:]:
                ident = _extract_ident(arg)
                if ident is None:
                    continue
                if ident[0].isupper():
                    base_count += 1
                    if base_count > 1:
                        self._add_error(
                            "VAL007",
                            "JavaScript-Klassen (M1) unterstützen höchstens eine Basisklasse (extends).",
                            arg.span,
                        )
                else:
                    if ident in seen_fields:
                        self._add_error(
                            "VAL007",
                            f"Doppeltes Konstruktorfeld '{ident}' in Klasse M1.",
                            arg.span,
                        )
                    seen_fields.add(ident)

        # In E1/E5: doppelte Parameter prüfen
        if call.command_id in ("E1", "E5") and len(call.args) >= 2:
            seen_params: set[str] = set()
            for idx, arg in enumerate(call.args[1:]):
                ident = _extract_ident(arg)
                if ident is None:
                    continue
                if scope.in_class and idx == 0 and ident == "self":
                    continue
                if ident in seen_params:
                    self._add_error(
                        "VAL007",
                        f"Doppelter Parametername '{ident}' in '{call.command_id}'.",
                        arg.span,
                    )
                seen_params.add(ident)

        # const (B2) Nachverfolgung und Schutz gegen Neuzuweisung (VAL007)
        if call.command_id == "B2" and call.args:
            cname = _extract_ident(call.args[0])
            if cname is not None:
                if cname in scope.consts:
                    self._add_error(
                        "VAL007",
                        f"Konstante '{cname}' (B2) wurde in diesem Block bereits deklariert.",
                        call.args[0].span,
                        hint="JavaScript erlaubt keine doppelte const-Deklaration im selben Block.",
                    )
                else:
                    scope.consts.add(cname)
                    scope.shadowed.discard(cname)
        elif call.command_id == "B1" and len(call.args) >= 2 and not isinstance(call.args[0], AttrAccessExpr):
            vname = _extract_ident(call.args[0])
            if vname is not None:
                is_div_assign = (
                    isinstance(call.args[1], BinaryOpExpr)
                    and call.args[1].op == "/"
                    and isinstance(call.args[1].left, IdentExpr)
                    and call.args[1].left.name == vname
                )
                const_hit = (
                    scope.is_const_in_any_enclosing(vname)
                    if is_div_assign
                    else scope.is_const_in_fn(vname)
                )
                if const_hit:
                    self._add_error(
                        "VAL007",
                        f"Konstante '{vname}' (B2) darf nicht neu zugewiesen werden.",
                        call.args[0].span,
                        hint="Verwende B1 (let) statt B2 (const), wenn die Variable verändert werden soll.",
                    )
                else:
                    scope.shadowed.add(vname)
        elif (
            call.command_id in ("B3", "B4", "B5")
            and call.args
            and not isinstance(call.args[0], AttrAccessExpr)
        ):
            vname = _extract_ident(call.args[0])
            if vname is not None and scope.is_const_in_any_enclosing(vname):
                self._add_error(
                    "VAL007",
                    f"Konstante '{vname}' (B2) darf nicht neu zugewiesen werden.",
                    call.args[0].span,
                    hint="Verwende B1 (let) statt B2 (const), wenn die Variable verändert werden soll.",
                )

    def _validate_expr(self, expr: ExprNode, scope: _JSValidationScope) -> None:
        if isinstance(expr, CommandCall):
            self._validate_command_call(expr, scope, as_statement=False)
            return
        if isinstance(expr, NLiteral):
            self._validate_n_interpolation(expr, scope)
            return
        if isinstance(expr, (NumberLiteral, BoolLiteral, NoneLiteral, IdentExpr)):
            return
        if isinstance(expr, AttrAccessExpr):
            self._validate_expr(expr.obj, scope)
            return
        if isinstance(expr, CallExpr):
            self._validate_expr(expr.callee, scope)
            for arg in expr.args:
                self._validate_expr(arg, scope)
            return
        if isinstance(expr, BinaryOpExpr):
            self._validate_expr(expr.left, scope)
            self._validate_expr(expr.right, scope)
            return
        if isinstance(expr, UnaryOpExpr):
            self._validate_expr(expr.operand, scope)
            return
        if isinstance(expr, SliceExpr):
            self._validate_expr(expr.target, scope)
            if expr.start is not None:
                self._validate_expr(expr.start, scope)
            if expr.stop is not None:
                self._validate_expr(expr.stop, scope)
            if expr.step is not None:
                if isinstance(expr.step, NumberLiteral) and expr.step.value == 0:
                    self._add_error(
                        "VAL007",
                        "Schrittweite 'step' in einem Slice-Ausdruck darf nicht 0 sein.",
                        expr.step.span,
                    )
                self._validate_expr(expr.step, scope)
            return

    def _validate_n_interpolation(self, node: NLiteral, scope: _JSValidationScope) -> None:
        segments = split_n_interpolation(node.value)
        if segments is None:
            return

        for seg in segments:
            if not seg.is_expr:
                continue
            tokens, lex_diags = tokenize(seg.text)
            if any(d.severity == "error" for d in lex_diags):
                self._add_error(
                    "VAL008",
                    f"Ungültiger Interpolations-Ausdruck '{{{seg.text}}}' in N\"...\": {lex_diags[0].message}",
                    node.span,
                )
                continue
            inner_expr, parse_diags = parse_expression(tokens, mode="javascript")
            if any(d.severity == "error" for d in parse_diags) or inner_expr is None:
                msg = parse_diags[0].message if parse_diags else "Ausdruck konnte nicht geparst werden."
                self._add_error(
                    "VAL008",
                    f"Ungültiger Interpolations-Ausdruck '{{{seg.text}}}' in N\"...\": {msg}",
                    node.span,
                )
                continue
            self._validate_expr(inner_expr, scope)


def validate_js(
    program: Program,
    registry: JSCommandRegistry | None = None,
) -> list[Diagnostic]:
    """Bequemer Einstiegspunkt: validiert einen AST gegen die JavaScript-Registry."""
    return JSValidator(registry=registry).validate(program)
