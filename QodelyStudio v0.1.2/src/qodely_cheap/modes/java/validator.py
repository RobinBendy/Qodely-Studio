"""Semantischer Validator für Qodely-Cheap-ASTs im Java-Modus (VAL001–VAL008)."""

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
    RangeExpr,
    SliceExpr,
    StmtNode,
    UnaryOpExpr,
)
from qodely_cheap.modes.python.interpolation import split_n_interpolation
from qodely_cheap.modes.python.lexer import tokenize
from qodely_cheap.modes.python.parser import parse_expression

from .registry import (
    JavaCommandRegistry,
    JavaCommandSpec,
    JavaParamSpec,
    get_default_java_registry,
)

_JAVA_IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
_JAVA_PACKAGE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*(\.\*)?$")

_JAVA_PRIMITIVE_TYPES: frozenset[str] = frozenset(
    {
        "boolean",
        "byte",
        "char",
        "double",
        "float",
        "int",
        "long",
        "short",
    }
)

_JAVA_RESERVED_WORDS: frozenset[str] = frozenset(
    {
        "abstract",
        "assert",
        "boolean",
        "break",
        "byte",
        "case",
        "catch",
        "char",
        "class",
        "const",
        "continue",
        "default",
        "do",
        "double",
        "else",
        "enum",
        "extends",
        "false",
        "final",
        "finally",
        "float",
        "for",
        "goto",
        "if",
        "implements",
        "import",
        "instanceof",
        "int",
        "interface",
        "long",
        "native",
        "new",
        "null",
        "package",
        "private",
        "protected",
        "public",
        "return",
        "short",
        "static",
        "strictfp",
        "super",
        "switch",
        "synchronized",
        "this",
        "throw",
        "throws",
        "transient",
        "true",
        "try",
        "void",
        "volatile",
        "while",
    }
)

_JAVA_RESERVED_CLASS_NAMES: frozenset[str] = frozenset(
    {
        # Generierte Hauptklasse (public class Main)
        "Main",
        # java.lang-Typen, die der generierte Code direkt verwendet
        "Boolean",
        "Byte",
        "Character",
        "Double",
        "Exception",
        "Float",
        "Integer",
        "Long",
        "Math",
        "Number",
        "Object",
        "Override",
        "RuntimeException",
        "Short",
        "String",
        "StringBuilder",
        "System",
        "Thread",
        "Throwable",
        "Void",
        # Auto-importierte java.util / java.nio / java.time-Typen
        "ArrayList",
        "Arrays",
        "BiFunction",
        "Collections",
        "Collectors",
        "Files",
        "Function",
        "Instant",
        "LinkedHashMap",
        "LinkedHashSet",
        "List",
        "LocalDate",
        "LocalDateTime",
        "LocalTime",
        "Locale",
        "Map",
        "Objects",
        "Path",
        "Pattern",
        "Scanner",
        "Set",
        "Supplier",
        "UUID",
    }
)

_ATTR_ASSIGN_COMMANDS: frozenset[str] = frozenset({"B1", "B3", "B4", "B5", "B6", "B7", "B8"})
_LOOP_COMMANDS: frozenset[str] = frozenset({"D1", "D2", "D3", "D4"})


def _is_valid_java_identifier(value: str) -> bool:
    """Prüft, ob ein String ein gültiger Java-Bezeichner (kein Schlüsselwort) ist."""
    return bool(value) and bool(_JAVA_IDENT_RE.match(value)) and value not in _JAVA_RESERVED_WORDS


def _is_valid_java_type_name(value: str) -> bool:
    """Prüft einen gültigen Java-Typnamen (primitiv, Klassenname oder gepunkteter Typ)."""
    if not value:
        return False
    base = value.rstrip("[]")
    if base in _JAVA_PRIMITIVE_TYPES:
        return True
    parts = base.split(".")
    return all(_is_valid_java_identifier(part) for part in parts)


def _is_valid_java_package_or_import(value: str, *, allow_wildcard: bool) -> bool:
    """Prüft einen Java-Paket- oder Import-Pfad (optional mit .*)."""
    if not value or not _JAVA_PACKAGE_RE.match(value):
        return False
    if value.endswith(".*") and not allow_wildcard:
        return False
    parts = value[:-2].split(".") if value.endswith(".*") else value.split(".")
    return all(_is_valid_java_identifier(part) for part in parts)


def _extract_ident(node: ExprNode) -> str | None:
    """Extrahiert einen Bezeichnernamen aus NLiteral oder IdentExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    return None


def _extract_dotted_ident(node: ExprNode) -> str | None:
    """Extrahiert eine gepunktete Bezeichnerkette (z. B. java.util.List)."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        base = _extract_dotted_ident(node.obj)
        if base is None:
            return None
        return f"{base}.{node.attr}"
    return None


@dataclass(slots=True)
class _JavaValidationScope:
    """Kontext-Stack für umschließende Schleifen-, Methoden-, Switch- und Klassenblöcke."""

    loop_depth: int = 0
    func_depth: int = 0
    switch_depth: int = 0
    in_class: bool = False
    finals: set[str] = field(default_factory=set)
    active_loop_vars: set[str] = field(default_factory=set)
    parent: _JavaValidationScope | None = None
    is_method_root: bool = False

    def is_final(self, name: str) -> bool:
        """Prüft, ob 'name' in diesem oder einem umschließenden Block derselben Methode als final gebunden ist."""
        cur: _JavaValidationScope | None = self
        while cur is not None:
            if name in cur.finals:
                return True
            if cur.is_method_root:
                return False
            cur = cur.parent
        return False

    def is_active_loop_var(self, name: str) -> bool:
        """Prüft, ob 'name' bereits als aktive Schleifenvariable in einem umschließenden Block dient."""
        cur: _JavaValidationScope | None = self
        while cur is not None:
            if name in cur.active_loop_vars:
                return True
            if cur.is_method_root:
                return False
            cur = cur.parent
        return False

    def child_for(
        self,
        command_id: str,
        *,
        loop_var: str | None = None,
    ) -> _JavaValidationScope:
        """Berechnet den Kind-Scope beim Betreten eines Block-Befehls."""
        if command_id in _LOOP_COMMANDS:
            return _JavaValidationScope(
                loop_depth=self.loop_depth + 1,
                func_depth=self.func_depth,
                switch_depth=self.switch_depth,
                in_class=False,
                active_loop_vars={loop_var} if loop_var else set(),
                parent=self,
            )
        if command_id == "E1":
            return _JavaValidationScope(
                loop_depth=0,
                func_depth=self.func_depth + 1,
                switch_depth=0,
                in_class=False,
                parent=self,
                is_method_root=True,
            )
        if command_id == "C5":
            return _JavaValidationScope(
                loop_depth=self.loop_depth,
                func_depth=self.func_depth,
                switch_depth=self.switch_depth + 1,
                in_class=False,
                parent=self,
            )
        if command_id == "M1":
            return _JavaValidationScope(
                loop_depth=0,
                func_depth=0,
                switch_depth=0,
                in_class=True,
                parent=self,
                is_method_root=True,
            )
        return _JavaValidationScope(
            loop_depth=self.loop_depth,
            func_depth=self.func_depth,
            switch_depth=self.switch_depth,
            in_class=False,
            parent=self,
        )


class JavaValidator:
    """Validiert einen Qodely-Cheap-AST gegen die JavaCommandRegistry (VAL001–VAL008)."""

    def __init__(self, registry: JavaCommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_java_registry()
        self._diagnostics: list[Diagnostic] = []

    def validate(self, program: Program) -> list[Diagnostic]:
        """Prüft ein gesamtes Program und liefert eine deterministische Diagnoseliste."""
        self._diagnostics = []
        root_scope = _JavaValidationScope()
        for stmt in program.statements:
            self._validate_stmt(stmt, root_scope)
        self._check_duplicate_declarations(program.statements, seen_classes={})
        return self._diagnostics

    def _check_duplicate_declarations(
        self,
        stmts: list[StmtNode],
        *,
        seen_classes: dict[str, int],
    ) -> None:
        """Erkennt doppelte Klassennamen (global) und doppelte Methodensignaturen (Name + Arität je Block)."""
        seen_methods: dict[str, int] = {}
        for stmt in stmts:
            parts = stmt.all_parts if isinstance(stmt, ChainedCommand) else [stmt]
            for part in parts:
                if not isinstance(part, CommandCall):
                    continue
                if part.command_id == "M1" and part.args:
                    cls_name = _extract_ident(part.args[0])
                    if cls_name is not None:
                        if cls_name in seen_classes:
                            self._add_error(
                                "VAL007",
                                f"Klasse '{cls_name}' ist bereits definiert (Zeile {seen_classes[cls_name]}).",
                                part.args[0].span,
                                hint="Java erlaubt keine doppelten Klassennamen; benenne eine der Klassen um.",
                            )
                        else:
                            seen_classes[cls_name] = part.args[0].span.line
                if part.command_id == "E1" and part.args:
                    fn_name = _extract_ident(part.args[0])
                    if fn_name is not None:
                        if fn_name in seen_methods:
                            self._add_error(
                                "VAL007",
                                f"Methode '{fn_name}' ist in diesem Block bereits definiert (Zeile {seen_methods[fn_name]}).",
                                part.args[0].span,
                                hint="Im Java-Modus muss jeder Methodenname je Klasse bzw. Programm eindeutig sein.",
                            )
                        else:
                            seen_methods[fn_name] = part.args[0].span.line
                if part.block:
                    self._check_duplicate_declarations(part.block, seen_classes=seen_classes)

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

    def _validate_stmt(self, stmt: StmtNode, scope: _JavaValidationScope) -> None:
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
                    "Java-try-Block 'I1' benötigt mindestens eine 'I2' (catch) oder 'I3' (finally) Klausel.",
                    stmt.span,
                    hint="Ergänze z. B. I2(err) { ... } oder I3 { ... } direkt nach I1 { ... }.",
                )
            self._validate_command_call(stmt, scope, as_statement=True)

    def _validate_chain(self, chain: ChainedCommand, scope: _JavaValidationScope) -> None:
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
                        hint="Nach I1 sind im Java-Modus nur I2 (catch) und I3 (finally) zulässig.",
                    )
                self._validate_command_call(clause, scope, as_statement=True)
            if not seen_catch and not seen_finally:
                self._add_error(
                    "VAL006",
                    "Java-try-Block 'I1' benötigt mindestens 'I2' (catch) oder 'I3' (finally).",
                    head.span,
                )
            return

        for clause in chain.clauses:
            self._validate_command_call(clause, scope, as_statement=True)

    def _validate_command_call(
        self,
        call: CommandCall,
        scope: _JavaValidationScope,
        *,
        as_statement: bool,
    ) -> None:
        spec = self._registry.get(call.command_id)
        if spec is None:
            self._add_error(
                "VAL001",
                f"Unbekannter Java-Befehl '{call.command_id}'.",
                call.span,
                hint="Prüfe die Java-Befehlsreferenz (Klassen A–M, keine 0er-Befehle).",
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
            req_set = set(spec.require_inside)
            if req_set == _LOOP_COMMANDS and scope.loop_depth <= 0:
                self._add_error(
                    "VAL006",
                    f"Befehl '{spec.id}' ({spec.name}) ist nur innerhalb einer Schleife (D1–D4) zulässig.",
                    call.span,
                )
            elif req_set == {"E1"} and scope.func_depth <= 0:
                self._add_error(
                    "VAL006",
                    f"Befehl '{spec.id}' ({spec.name}) ist nur innerhalb einer Methode (E1) zulässig.",
                    call.span,
                )
            elif req_set == {"C5"} and scope.switch_depth <= 0:
                self._add_error(
                    "VAL006",
                    f"Befehl '{spec.id}' ({spec.name}) ist nur innerhalb eines Switch-Blocks (C5) zulässig.",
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
            loop_var: str | None = None
            if call.command_id in ("D1", "D2") and call.args:
                loop_var = _extract_ident(call.args[0])
            child_scope = scope.child_for(call.command_id, loop_var=loop_var)
            for inner_stmt in call.block:
                self._validate_stmt(inner_stmt, child_scope)

    def _validate_args(
        self,
        call: CommandCall,
        spec: JavaCommandSpec,
        scope: _JavaValidationScope,
    ) -> None:
        params = spec.params
        if not params:
            return

        # Sonderbehandlung für M3(super, method, *args) vs. M3(obj, field)
        if call.command_id == "M3" and call.args:
            first_ident = _extract_ident(call.args[0])
            if first_ident == "super":
                if len(call.args) >= 2:
                    member = _extract_ident(call.args[1])
                    if member is None or not _is_valid_java_identifier(member):
                        self._add_error(
                            "VAL004",
                            "M3(super, method, ...) erwartet einen gültigen Methodennamen als zweites Argument.",
                            call.args[1].span,
                        )
                    for extra in call.args[2:]:
                        self._validate_expr(extra, scope)
                return
            if len(call.args) != 2:
                self._add_error(
                    "VAL002",
                    f"Feldzugriff M3(obj, field) erwartet genau 2 Argumente, erhielt aber {len(call.args)}.",
                    call.span,
                )
            self._validate_expr(call.args[0], scope)
            if len(call.args) >= 2:
                field_name = _extract_ident(call.args[1])
                if field_name is None or not _is_valid_java_identifier(field_name):
                    self._add_error(
                        "VAL004",
                        "Feldname in M3(obj, field) muss ein gültiger Java-Bezeichner sein.",
                        call.args[1].span,
                    )
            return

        # Sonderbehandlung für I2(err) vs. I2(ExcType, err)
        if call.command_id == "I2":
            if len(call.args) == 1:
                var_name = _extract_ident(call.args[0])
                if var_name is None or not _is_valid_java_identifier(var_name):
                    self._add_error(
                        "VAL004",
                        "Fehlervariable in I2(err) muss ein gültiger Java-Bezeichner sein.",
                        call.args[0].span,
                    )
                return
            if len(call.args) == 2:
                exc_type = _extract_dotted_ident(call.args[0])
                if exc_type is None or not _is_valid_java_type_name(exc_type):
                    self._add_error(
                        "VAL004",
                        "Exception-Typ in I2(Type, err) muss ein gültiger Java-Typname sein.",
                        call.args[0].span,
                    )
                var_name = _extract_ident(call.args[1])
                if var_name is None or not _is_valid_java_identifier(var_name):
                    self._add_error(
                        "VAL004",
                        "Fehlervariable in I2(Type, err) muss ein gültiger Java-Bezeichner sein.",
                        call.args[1].span,
                    )
                return

        # Sonderbehandlung für I4(msg) vs. I4(ExcType, msg)
        if call.command_id == "I4" and len(call.args) == 2:
            exc_type = _extract_dotted_ident(call.args[0])
            if exc_type is None or not _is_valid_java_type_name(exc_type):
                self._add_error(
                    "VAL004",
                    "Erstes Argument von I4(ExcType, msg) muss ein gültiger Java-Exception-Typ sein.",
                    call.args[0].span,
                )
            self._validate_expr(call.args[1], scope)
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
        spec: JavaCommandSpec,
        param: JavaParamSpec,
        idx: int,
        arg: ExprNode,
        scope: _JavaValidationScope,
    ) -> None:
        # Zuweisungsziele bei B1/B3/B4/B5/B6/B7/B8 dürfen auch AttrAccessExpr (z. B. self.balance) sein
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

            # In M1-Methoden (E1) darf der erste Parameter 'self' heißen (wird als implizites this entfernt)
            if scope.in_class and call.command_id == "E1" and idx == 1 and ident == "self":
                return

            if not _is_valid_java_identifier(ident):
                self._add_error(
                    "VAL004",
                    f"Ungültiger Java-Bezeichner '{ident}' für Parameter '{param.name}' in '{spec.id}'.",
                    arg.span,
                    hint="Verwende einen gültigen Java-Bezeichner (kein reserviertes Schlüsselwort).",
                )
            return

        if param.param_type == "type_name":
            tname = _extract_dotted_ident(arg)
            if tname is None or not _is_valid_java_type_name(tname):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen gültigen Java-Typnamen (z. B. int, double, String).",
                    arg.span,
                )
            return

        if param.param_type == "package_name":
            pkg = _extract_dotted_ident(arg)
            allow_wildcard = call.command_id in ("A2", "A3")
            if pkg is None or not _is_valid_java_package_or_import(pkg, allow_wildcard=allow_wildcard):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet einen gültigen Java-Paket-/Importpfad.",
                    arg.span,
                )
            return

        # Sonderfall D1 mit 2 Argumenten: erlaubt neben Zahlen auch Collections/Strings für for-each (D x, xs { ... })
        if call.command_id == "D1" and len(call.args) == 2 and idx == 1:
            if isinstance(arg, (BoolLiteral, NoneLiteral)):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl oder Iterable, kein Literal '{type(arg).__name__}'.",
                    arg.span,
                )
                return
            self._validate_expr(arg, scope)
            return

        if param.param_type == "number":
            if isinstance(arg, NLiteral):
                self._add_error(
                    "VAL004",
                    f"Parameter '{param.name}' von '{spec.id}' erwartet eine Zahl; N\"...\" ist für Zahlen strikt verboten.",
                    arg.span,
                    hint='Schreibe Zahlen direkt ohne N"...", z. B. 42 oder 3.14.',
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
        scope: _JavaValidationScope,
    ) -> None:
        if call.command_id == "G2" and len(call.args) % 2 != 0:
            self._add_error(
                "VAL007",
                f"Map-Literal 'G2' erwartet eine gerade Anzahl an Schlüssel-Wert-Argumenten (erhalten: {len(call.args)}).",
                call.span,
                hint='Beispiel: G2(N"name", N"Ada", N"age", 36)',
            )

        if call.command_id == "D1" and len(call.args) == 4:
            step_arg = call.args[3]
            if isinstance(step_arg, NumberLiteral) and step_arg.value == 0:
                self._add_error(
                    "VAL007",
                    "Schrittweite 'step' in D1 darf nicht 0 sein.",
                    step_arg.span,
                )

        if call.command_id == "M1" and call.args:
            class_name = _extract_ident(call.args[0])
            if class_name is not None and class_name in _JAVA_RESERVED_CLASS_NAMES:
                self._add_error(
                    "VAL004",
                    f"Klassenname '{class_name}' ist in Java reserviert: Er kollidiert mit der generierten "
                    "Hauptklasse 'Main' oder überschattet einen Standardtyp (java.lang/java.util/...).",
                    call.args[0].span,
                    hint=f"Wähle einen eindeutigen Namen, z. B. '{class_name}Model' oder 'My{class_name}'.",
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
                            "Java-Klassen (M1) unterstützen höchstens eine Basisklasse (extends).",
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

        if call.command_id == "E1" and len(call.args) >= 2:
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
                        f"Doppelter Parametername '{ident}' in 'E1'.",
                        arg.span,
                    )
                seen_params.add(ident)

        # final (B2) Nachverfolgung und Schutz gegen Neuzuweisung (VAL007)
        if call.command_id == "B2" and call.args:
            fname = _extract_ident(call.args[0])
            if fname is not None:
                if scope.is_final(fname):
                    self._add_error(
                        "VAL007",
                        f"Konstante '{fname}' (B2 / final) ist in diesem Scope bereits deklariert.",
                        call.args[0].span,
                        hint="Java erlaubt keine erneute Deklaration einer bereits vorhandenen final-Variable.",
                    )
                else:
                    scope.finals.add(fname)
        elif (
            call.command_id in ("B1", "B3", "B4", "B5", "B6", "B7", "B8")
            and call.args
            and not isinstance(call.args[0], AttrAccessExpr)
        ):
            vname = _extract_ident(call.args[0])
            if vname is not None and scope.is_final(vname):
                self._add_error(
                    "VAL007",
                    f"Konstante '{vname}' (B2 / final) darf nicht neu zugewiesen werden.",
                    call.args[0].span,
                    hint="Verwende B1 (var) statt B2 (final), wenn die Variable verändert werden soll.",
                )
        elif call.command_id == "B11" and len(call.args) >= 2:
            vname = _extract_ident(call.args[1])
            if vname is not None and scope.is_final(vname):
                self._add_error(
                    "VAL007",
                    f"Konstante '{vname}' (B2 / final) darf nicht neu deklariert werden.",
                    call.args[1].span,
                )
        elif call.command_id in ("D1", "D2") and call.args:
            lname = _extract_ident(call.args[0])
            if lname is not None:
                if scope.is_final(lname):
                    self._add_error(
                        "VAL007",
                        f"Konstante '{lname}' (B2 / final) darf nicht als Schleifenvariable verwendet werden.",
                        call.args[0].span,
                        hint="Wähle einen anderen Namen für die Schleifenvariable.",
                    )
                elif scope.is_active_loop_var(lname):
                    self._add_error(
                        "VAL007",
                        f"Schleifenvariable '{lname}' kollidiert mit einer umschließenden Schleife im selben Block.",
                        call.args[0].span,
                        hint="Verwende für verschachtelte Schleifen unterschiedliche Laufvariablen (z. B. i und j).",
                    )

    def _validate_expr(self, expr: ExprNode, scope: _JavaValidationScope) -> None:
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
            for bound_name, bound_node in (
                ("start", expr.start),
                ("stop", expr.stop),
                ("step", expr.step),
            ):
                if bound_node is None or isinstance(bound_node, NoneLiteral):
                    continue
                if isinstance(bound_node, (NLiteral, BoolLiteral)):
                    self._add_error(
                        "VAL004",
                        f"Slice-Grenze '{bound_name}' erwartet eine Ganzzahl, kein Literal '{type(bound_node).__name__}'.",
                        bound_node.span,
                    )
                    continue
                self._validate_expr(bound_node, scope)
            if isinstance(expr.step, NumberLiteral) and expr.step.value == 0:
                self._add_error(
                    "VAL007",
                    "Schrittweite 'step' in einem Slice-Ausdruck darf nicht 0 sein.",
                    expr.step.span,
                )
            return
        if isinstance(expr, RangeExpr):
            for part_name, part_node in (
                ("start", expr.start),
                ("stop", expr.stop),
                ("step", expr.step),
            ):
                if part_node is None:
                    continue
                if isinstance(part_node, (NLiteral, BoolLiteral, NoneLiteral)):
                    self._add_error(
                        "VAL004",
                        f"Range-Grenze '{part_name}' erwartet eine Ganzzahl, kein Literal '{type(part_node).__name__}'.",
                        part_node.span,
                    )
                    continue
                self._validate_expr(part_node, scope)
            if isinstance(expr.step, NumberLiteral) and expr.step.value == 0:
                self._add_error(
                    "VAL007",
                    "Schrittweite 'step' in einem Range-Ausdruck darf nicht 0 sein.",
                    expr.step.span,
                )
            return

    def _validate_n_interpolation(self, node: NLiteral, scope: _JavaValidationScope) -> None:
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
            inner_expr, parse_diags = parse_expression(tokens, mode="java")
            if any(d.severity == "error" for d in parse_diags) or inner_expr is None:
                msg = (
                    parse_diags[0].message
                    if parse_diags
                    else "Ausdruck konnte nicht geparst werden."
                )
                self._add_error(
                    "VAL008",
                    f"Ungültiger Interpolations-Ausdruck '{{{seg.text}}}' in N\"...\": {msg}",
                    node.span,
                )
                continue
            self._validate_expr(inner_expr, scope)


def validate_java(
    program: Program,
    registry: JavaCommandRegistry | None = None,
) -> list[Diagnostic]:
    """Validiert einen Qodely-Cheap-AST gegen die Java-Registry."""
    return JavaValidator(registry=registry).validate(program)


validate_java_ast = validate_java
