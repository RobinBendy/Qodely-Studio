"""Streng deterministischer Python-Transpiler für Qodely-Cheap (Klassen A–M)."""

from __future__ import annotations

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
from .registry import CommandRegistry, get_default_registry

_INDENT_UNIT = "    "

# Ausdrucks-Befehle, die in verschachtelter Position geklammert werden müssen
_OPERATOR_COMMANDS = frozenset(
    {
        "C4",
        "E5",
        "K1",
        "K2",
        "K3",
        "K4",
        "K5",
        "K6",
        "K7",
        "K8",
        "L1",
        "L2",
        "L3",
        "L4",
        "L5",
        "L6",
        "L7",
        "L8",
        "L9",
        "L10",
        "L11",
        "L12",
        "L13",
    }
)

_NARY_INFIX_OPS: dict[str, str] = {
    "K1": " + ",
    "K3": " * ",
    "L7": " and ",
    "L8": " or ",
}

_BINARY_INFIX_OPS: dict[str, str] = {
    "K2": " - ",
    "K4": " / ",
    "K5": " // ",
    "K6": " % ",
    "L1": " == ",
    "L2": " != ",
    "L3": " > ",
    "L4": " >= ",
    "L5": " < ",
    "L6": " <= ",
    "L10": " in ",
    "L11": " not in ",
    "L12": " is ",
    "L13": " is not ",
}

_ASSIGN_OPS: dict[str, str] = {
    "B1": "=",
    "B2": "+=",
    "B3": "-=",
    "B4": "*=",
    "B5": "/=",
}


_OP_PRECEDENCE: dict[str, int] = {
    "or": 1,
    "and": 2,
    "not": 3,
    "==": 4,
    "!=": 4,
    "<": 4,
    "<=": 4,
    ">": 4,
    ">=": 4,
    "in": 4,
    "not in": 4,
    "is": 4,
    "is not": 4,
    "+": 5,
    "-": 5,
    "*": 6,
    "/": 6,
    "//": 6,
    "%": 6,
    "u-": 7,
    "**": 8,
}


def _escape_python_string_body(value: str) -> str:
    """Escaped den Inhalt eines doppel-gequoteten Python-String-Literals."""
    out: list[str] = []
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 0x20:
            out.append(f"\\x{ord(ch):02x}")
        else:
            out.append(ch)
    return "".join(out)


def _format_python_string(value: str) -> str:
    """Formatiert einen String streng deterministisch als doppel-gequotetes Python-Literal."""
    return f'"{_escape_python_string_body(value)}"'


def _ident_value(node: ExprNode) -> str:
    """Extrahiert den Bezeichnernamen aus einem validierten NLiteral- oder IdentExpr-Knoten."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    raise TypeError(f"Erwartete Bezeichnerknoten, erhalten: {type(node).__name__}")


def _module_name_value(node: ExprNode) -> str:
    """Extrahiert einen Modulnamen aus NLiteral, IdentExpr oder gepunktetem AttrAccessExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        return f"{_module_name_value(node.obj)}.{node.attr}"
    raise TypeError(f"Erwartete Modulnamenknoten, erhalten: {type(node).__name__}")


class PythonTranspiler:
    """Deterministischer AST-zu-Python-Codegenerator für alle 131 Befehle."""

    def __init__(self, registry: CommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_registry()

    def transpile(self, program: Program) -> str:
        """Übersetzt ein validiertes Qodely-Cheap-Program deterministisch in Python-Code."""
        auto_imports = self._collect_auto_imports(program)
        body_lines: list[str] = []
        for stmt in program.statements:
            body_lines.extend(self._emit_stmt(stmt, indent_level=0))

        lines: list[str] = []
        if auto_imports:
            lines.extend(auto_imports)
            if body_lines:
                lines.append("")
        lines.extend(body_lines)

        if not lines:
            return ""
        return "\n".join(lines) + "\n"

    def _collect_auto_imports(self, program: Program) -> list[str]:
        """Sammelt benötigte Auto-Imports dedupliziert und sortiert (ohne explizite Top-Level-Duplikate)."""
        needed: set[str] = set()
        explicit_top_level: set[str] = set()

        for stmt in program.statements:
            if isinstance(stmt, CommandCall) and stmt.command_id in ("J1", "J2", "J3", "J4"):
                explicit_top_level.add(self._emit_import_stmt(stmt))

        def walk_stmt(node: StmtNode) -> None:
            if isinstance(node, CommentNode):
                return
            if isinstance(node, ChainedCommand):
                for part in node.all_parts:
                    walk_call(part)
                return
            if isinstance(node, CallExpr):
                walk_expr(node)
                return
            walk_call(node)

        def walk_expr(node: ExprNode, *, skip_interpolation: bool = False) -> None:
            if isinstance(node, CommandCall):
                walk_call(node)
                return
            if isinstance(node, AttrAccessExpr):
                walk_expr(node.obj)
                return
            if isinstance(node, CallExpr):
                walk_expr(node.callee)
                for arg in node.args:
                    walk_expr(arg)
                return
            if isinstance(node, BinaryOpExpr):
                walk_expr(node.left)
                walk_expr(node.right)
                return
            if isinstance(node, UnaryOpExpr):
                walk_expr(node.operand)
                return
            if isinstance(node, NLiteral) and not skip_interpolation:
                segments = split_n_interpolation(node.value)
                if segments is not None:
                    for seg in segments:
                        if not seg.is_expr:
                            continue
                        tokens, _lex_diags = tokenize(seg.text)
                        inner_expr, _parse_diags = parse_expression(tokens)
                        if inner_expr is not None:
                            walk_expr(inner_expr)

        def walk_call(node: CommandCall) -> None:
            spec = self._registry.get(node.command_id)
            if spec is not None:
                for imp in spec.auto_imports:
                    needed.add(imp)
            for idx, arg in enumerate(node.args):
                walk_expr(arg, skip_interpolation=(node.command_id == "F3" and idx == 0))
            if node.block is not None:
                for inner in node.block:
                    walk_stmt(inner)

        for stmt in program.statements:
            walk_stmt(stmt)

        filtered = needed - explicit_top_level
        return sorted(filtered, key=lambda imp: (0 if imp.startswith("import ") else 1, imp))

    def _emit_stmt(
        self,
        node: StmtNode,
        indent_level: int,
        *,
        in_class_body: bool = False,
    ) -> list[str]:
        indent = _INDENT_UNIT * indent_level

        if isinstance(node, CommentNode):
            return [f"{indent}{node.text}"]

        if isinstance(node, ChainedCommand):
            lines: list[str] = []
            for part in node.all_parts:
                for comment in part.leading_comments:
                    lines.append(f"{indent}{comment.text}")
                lines.extend(self._emit_command_stmt(part, indent_level, in_class_body=False))
            return lines

        if isinstance(node, CallExpr):
            return [f"{indent}{self._emit_expr(node, top_level=True)}"]

        return self._emit_command_stmt(node, indent_level, in_class_body=in_class_body)

    def _emit_block(
        self,
        block: list[StmtNode] | None,
        indent_level: int,
        *,
        in_class_body: bool = False,
        prefix_lines: list[str] | None = None,
    ) -> list[str]:
        indent = _INDENT_UNIT * indent_level
        lines: list[str] = list(prefix_lines) if prefix_lines else []
        has_executable = bool(prefix_lines)

        if block:
            for stmt in block:
                if not isinstance(stmt, CommentNode):
                    has_executable = True
                lines.extend(self._emit_stmt(stmt, indent_level, in_class_body=in_class_body))

        if not has_executable:
            lines.append(f"{indent}pass")
        return lines

    def _emit_import_stmt(self, node: CommandCall) -> str:
        cid = node.command_id
        if cid == "J1":
            return f"import {_module_name_value(node.args[0])}"
        if cid == "J2":
            return f"import {_module_name_value(node.args[0])} as {_ident_value(node.args[1])}"
        if cid == "J3":
            return f"from {_module_name_value(node.args[0])} import {_ident_value(node.args[1])}"
        if cid == "J4":
            return (
                f"from {_module_name_value(node.args[0])} "
                f"import {_ident_value(node.args[1])} as {_ident_value(node.args[2])}"
            )
        raise ValueError(f"Unerwarteter Import-Befehl: {cid}")

    def _emit_command_stmt(
        self,
        node: CommandCall,
        indent_level: int,
        *,
        in_class_body: bool = False,
    ) -> list[str]:
        indent = _INDENT_UNIT * indent_level
        cid = node.command_id
        args = node.args

        # Klasse A — Programmsteuerung & Laufzeit
        if cid == "A1":
            return [f"{indent}time.sleep({self._emit_expr(args[0], top_level=True)})"]
        if cid == "A2":
            return [f"{indent}pass"]
        if cid == "A3":
            arg_str = self._emit_expr(args[0], top_level=True) if args else ""
            return [f"{indent}sys.exit({arg_str})"]
        if cid == "A4":
            cond = self._emit_expr(args[0], top_level=True)
            if len(args) == 2:
                msg = self._emit_expr(args[1], top_level=True)
                return [f"{indent}assert {cond}, {msg}"]
            return [f"{indent}assert {cond}"]
        if cid == "A5":
            return [f"{indent}del {_ident_value(args[0])}"]
        if cid == "A6":
            return [f"{indent}global {_ident_value(args[0])}"]
        if cid == "A7":
            return [f"{indent}nonlocal {_ident_value(args[0])}"]
        if cid == "A8":
            ctx = self._emit_expr(args[0], top_level=True)
            if len(args) == 2:
                header = f"{indent}with {ctx} as {_ident_value(args[1])}:"
            else:
                header = f"{indent}with {ctx}:"
            return [header, *self._emit_block(node.block, indent_level + 1)]

        # Klasse B — Zuweisungen
        if cid in _ASSIGN_OPS:
            op = _ASSIGN_OPS[cid]
            target = (
                self._emit_expr(args[0], top_level=True)
                if isinstance(args[0], AttrAccessExpr)
                else _ident_value(args[0])
            )
            val = self._emit_expr(args[1], top_level=True)
            return [f"{indent}{target} {op} {val}"]

        # Klasse C — Bedingungen
        if cid == "C1":
            cond = self._emit_expr(args[0], top_level=True)
            return [f"{indent}if {cond}:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "C2":
            cond = self._emit_expr(args[0], top_level=True)
            return [f"{indent}elif {cond}:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "C3":
            return [f"{indent}else:", *self._emit_block(node.block, indent_level + 1)]

        # Klasse D — Schleifen
        if cid == "D1":
            var = _ident_value(args[0])
            it = self._emit_expr(args[1], top_level=True)
            return [f"{indent}for {var} in {it}:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "D2":
            cond = self._emit_expr(args[0], top_level=True)
            return [f"{indent}while {cond}:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "D4":
            return [f"{indent}break"]
        if cid == "D5":
            return [f"{indent}continue"]

        # Klasse E — Funktionen (mit Auto-self bei Methoden direkt in M1)
        if cid == "E1":
            fn_name = _ident_value(args[0])
            param_names = [_ident_value(p) for p in args[1:]]
            if in_class_body and (not param_names or param_names[0] not in ("self", "cls")):
                param_names = ["self", *param_names]
            params = ", ".join(param_names)
            return [f"{indent}def {fn_name}({params}):", *self._emit_block(node.block, indent_level + 1)]
        if cid == "E2":
            if args:
                return [f"{indent}return {self._emit_expr(args[0], top_level=True)}"]
            return [f"{indent}return"]
        if cid == "E4":
            return [f"{indent}yield {self._emit_expr(args[0], top_level=True)}"]

        # Klasse F — I/O Statements
        if cid == "F1":
            vals = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return [f"{indent}print({vals})"]
        if cid == "F6":
            text = self._emit_expr(args[0], top_level=True)
            return [f'{indent}sys.stderr.write(str({text}) + "\\n")']

        # Klasse G — Collection Statements
        if cid == "G6":
            col = self._emit_receiver(args[0])
            idx = self._emit_expr(args[1], top_level=True)
            val = self._emit_expr(args[2], top_level=True)
            return [f"{indent}{col}[{idx}] = {val}"]
        if cid == "G9":
            lst = self._emit_receiver(args[0])
            item = self._emit_expr(args[1], top_level=True)
            return [f"{indent}{lst}.append({item})"]
        if cid == "G10":
            lst = self._emit_receiver(args[0])
            items = self._emit_expr(args[1], top_level=True)
            return [f"{indent}{lst}.extend({items})"]
        if cid == "G12":
            lst = self._emit_receiver(args[0])
            item = self._emit_expr(args[1], top_level=True)
            return [f"{indent}{lst}.remove({item})"]

        # Klasse H — Datei-Statements
        if cid == "H2":
            path = self._emit_expr(args[0], top_level=True)
            content = self._emit_expr(args[1], top_level=True)
            enc = self._emit_expr(args[2], top_level=True) if len(args) >= 3 else '"utf-8"'
            return [f"{indent}Path({path}).write_text(str({content}), encoding={enc})"]
        if cid == "H3":
            path = self._emit_expr(args[0], top_level=True)
            content = self._emit_expr(args[1], top_level=True)
            enc = self._emit_expr(args[2], top_level=True) if len(args) >= 3 else '"utf-8"'
            return [
                f'{indent}with open({path}, "a", encoding={enc}) as _qc_file:',
                f"{indent}{_INDENT_UNIT}_qc_file.write(str({content}))",
            ]
        if cid == "H6":
            path = self._emit_expr(args[0], top_level=True)
            return [f"{indent}Path({path}).mkdir(parents=True, exist_ok=True)"]

        # Klasse I — Fehlerbehandlung
        if cid == "I1":
            return [f"{indent}try:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "I2":
            if len(args) == 0:
                header = f"{indent}except:"
            elif len(args) == 1:
                header = f"{indent}except {_ident_value(args[0])}:"
            else:
                header = f"{indent}except {_ident_value(args[0])} as {_ident_value(args[1])}:"
            return [header, *self._emit_block(node.block, indent_level + 1)]
        if cid == "I3":
            return [f"{indent}finally:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "I4":
            return [f"{indent}else:", *self._emit_block(node.block, indent_level + 1)]
        if cid == "I5":
            if len(args) == 0:
                return [f"{indent}raise"]
            exc = _ident_value(args[0])
            if len(args) == 1:
                return [f"{indent}raise {exc}()"]
            msg = self._emit_expr(args[1], top_level=True)
            return [f"{indent}raise {exc}({msg})"]

        # Klasse J — Imports
        if cid in ("J1", "J2", "J3", "J4"):
            return [f"{indent}{self._emit_import_stmt(node)}"]

        # Klasse M — OOP Statements
        if cid == "M1":
            cls_name = _ident_value(args[0])
            bases: list[str] = []
            fields: list[str] = []
            for extra in args[1:]:
                extra_name = _ident_value(extra)
                if extra_name and extra_name[0].isupper():
                    bases.append(extra_name)
                else:
                    fields.append(extra_name)

            if bases:
                header = f"{indent}class {cls_name}({', '.join(bases)}):"
            else:
                header = f"{indent}class {cls_name}:"

            has_manual_init = bool(
                node.block
                and any(
                    isinstance(stmt, CommandCall)
                    and stmt.command_id == "E1"
                    and stmt.args
                    and _ident_value(stmt.args[0]) == "__init__"
                    for stmt in node.block
                )
            )

            prefix_lines: list[str] | None = None
            if fields and not has_manual_init:
                child_indent = _INDENT_UNIT * (indent_level + 1)
                field_indent = _INDENT_UNIT * (indent_level + 2)
                init_params = ", ".join(["self", *fields])
                prefix_lines = [f"{child_indent}def __init__({init_params}):"]
                for field_name in fields:
                    prefix_lines.append(f"{field_indent}self.{field_name} = {field_name}")

            return [
                header,
                *self._emit_block(
                    node.block,
                    indent_level + 1,
                    in_class_body=True,
                    prefix_lines=prefix_lines,
                ),
            ]
        if cid == "M4":
            obj = self._emit_receiver(args[0])
            attr = _ident_value(args[1])
            val = self._emit_expr(args[2], top_level=True)
            return [f"{indent}{obj}.{attr} = {val}"]
        if cid == "M10":
            obj = self._emit_expr(args[0], top_level=True)
            attr = self._emit_expr(args[1], top_level=True)
            val = self._emit_expr(args[2], top_level=True)
            return [f"{indent}setattr({obj}, {attr}, {val})"]

        # Dual-Befehle (E3, G11, J5, M5, M6) als Statement
        return [f"{indent}{self._emit_command_expr(node, top_level=True)}"]

    def _emit_receiver(self, node: ExprNode) -> str:
        """Formatiert ein Empfängerobjekt für Attribut-/Methoden-/Indexzugriff sicher geklammert."""
        if isinstance(node, NumberLiteral):
            return f"({node.raw})"
        if isinstance(node, (BinaryOpExpr, UnaryOpExpr)):
            return f"({self._emit_expr(node, top_level=True)})"
        if isinstance(node, CommandCall) and node.command_id in _OPERATOR_COMMANDS:
            return self._emit_command_expr(node, top_level=False)
        return self._emit_expr(node, top_level=True)

    def _emit_n_literal(self, node: NLiteral, *, allow_interpolation: bool = True) -> str:
        if allow_interpolation:
            segments = split_n_interpolation(node.value)
            if segments is not None:
                parts: list[str] = ['f"']
                for seg in segments:
                    if seg.is_expr:
                        tokens, _lex_diags = tokenize(seg.text)
                        inner_expr, _parse_diags = parse_expression(tokens)
                        rendered = (
                            self._emit_expr(inner_expr, top_level=True)
                            if inner_expr is not None
                            else seg.text.strip()
                        )
                        parts.append(f"{{{rendered}}}")
                    else:
                        parts.append(_escape_python_string_body(seg.text))
                parts.append('"')
                return "".join(parts)
        return _format_python_string(node.value)

    def _emit_binary_op(self, node: BinaryOpExpr, *, top_level: bool) -> str:
        prec = _OP_PRECEDENCE[node.op]

        left = node.left
        if isinstance(left, BinaryOpExpr):
            left_prec = _OP_PRECEDENCE[left.op]
            left_str = self._emit_binary_op(left, top_level=True)
            if left_prec < prec or (node.op == "**" and left_prec == prec):
                left_str = f"({left_str})"
        elif isinstance(left, UnaryOpExpr):
            left_prec = _OP_PRECEDENCE["u-" if left.op == "-" else left.op]
            left_str = self._emit_unary_op(left, top_level=True)
            if left_prec < prec:
                left_str = f"({left_str})"
        elif isinstance(left, NumberLiteral) and node.op == "**" and left.raw.startswith("-"):
            left_str = f"({left.raw})"
        else:
            left_str = self._emit_expr(left, top_level=False)

        right = node.right
        if isinstance(right, BinaryOpExpr):
            right_prec = _OP_PRECEDENCE[right.op]
            right_str = self._emit_binary_op(right, top_level=True)
            if right_prec < prec or (node.op != "**" and right_prec == prec):
                right_str = f"({right_str})"
        elif isinstance(right, UnaryOpExpr):
            right_prec = _OP_PRECEDENCE["u-" if right.op == "-" else right.op]
            right_str = self._emit_unary_op(right, top_level=True)
            if right_prec < prec and not (node.op == "**" and right.op == "-"):
                right_str = f"({right_str})"
        else:
            right_str = self._emit_expr(right, top_level=False)

        expr = f"{left_str} {node.op} {right_str}"
        return expr if top_level else f"({expr})"

    def _emit_unary_op(self, node: UnaryOpExpr, *, top_level: bool) -> str:
        operand = node.operand
        if node.op == "not":
            if isinstance(operand, BinaryOpExpr):
                inner = self._emit_binary_op(operand, top_level=True)
                if _OP_PRECEDENCE[operand.op] < _OP_PRECEDENCE["not"]:
                    inner = f"({inner})"
            elif isinstance(operand, UnaryOpExpr):
                inner = self._emit_unary_op(operand, top_level=True)
            else:
                inner = self._emit_expr(operand, top_level=False)
            expr = f"not {inner}"
        else:
            if isinstance(operand, BinaryOpExpr):
                inner = self._emit_binary_op(operand, top_level=True)
                if _OP_PRECEDENCE[operand.op] < _OP_PRECEDENCE["u-"]:
                    inner = f"({inner})"
            elif isinstance(operand, UnaryOpExpr):
                inner = self._emit_unary_op(operand, top_level=True)
                if operand.op == "-":
                    inner = f"({inner})"
            elif isinstance(operand, NumberLiteral) and operand.raw.startswith("-"):
                inner = f"({operand.raw})"
            else:
                inner = self._emit_expr(operand, top_level=False)
            expr = f"-{inner}"
        return expr if top_level else f"({expr})"

    def _emit_expr(self, node: ExprNode, *, top_level: bool = False) -> str:
        if isinstance(node, NLiteral):
            return self._emit_n_literal(node, allow_interpolation=True)
        if isinstance(node, NumberLiteral):
            return node.raw
        if isinstance(node, BoolLiteral):
            return "True" if node.value else "False"
        if isinstance(node, NoneLiteral):
            return "None"
        if isinstance(node, IdentExpr):
            return node.name
        if isinstance(node, AttrAccessExpr):
            return f"{self._emit_receiver(node.obj)}.{node.attr}"
        if isinstance(node, CallExpr):
            callee = self._emit_receiver(node.callee)
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in node.args)
            return f"{callee}({call_args})"
        if isinstance(node, BinaryOpExpr):
            return self._emit_binary_op(node, top_level=top_level)
        if isinstance(node, UnaryOpExpr):
            return self._emit_unary_op(node, top_level=top_level)
        return self._emit_command_expr(node, top_level=top_level)

    def _emit_command_expr(self, node: CommandCall, *, top_level: bool) -> str:
        cid = node.command_id
        args = node.args

        # Klasse A Expressions
        if cid == "A9":
            return f"type({self._emit_expr(args[0], top_level=True)})"
        if cid == "A10":
            return f"id({self._emit_expr(args[0], top_level=True)})"

        # Klasse B Expressions
        if cid == "B6":
            return f"int({self._emit_expr(args[0], top_level=True)})"
        if cid == "B7":
            return f"float({self._emit_expr(args[0], top_level=True)})"
        if cid == "B8":
            return f"str({self._emit_expr(args[0], top_level=True)})"
        if cid == "B9":
            return f"bool({self._emit_expr(args[0], top_level=True)})"
        if cid == "B10":
            return f"{self._emit_receiver(args[0])}.upper()"
        if cid == "B11":
            return f"{self._emit_receiver(args[0])}.lower()"
        if cid == "B12":
            s = self._emit_receiver(args[0])
            arg_str = self._emit_expr(args[1], top_level=True) if len(args) >= 2 else ""
            return f"{s}.strip({arg_str})"
        if cid == "B13":
            s = self._emit_receiver(args[0])
            arg_str = self._emit_expr(args[1], top_level=True) if len(args) >= 2 else ""
            return f"{s}.split({arg_str})"
        if cid == "B14":
            sep = self._emit_receiver(args[0])
            items = self._emit_expr(args[1], top_level=True)
            return f"{sep}.join({items})"
        if cid == "B15":
            s = self._emit_receiver(args[0])
            old = self._emit_expr(args[1], top_level=True)
            new = self._emit_expr(args[2], top_level=True)
            return f"{s}.replace({old}, {new})"
        if cid == "B16":
            return f"{self._emit_receiver(args[0])}.startswith({self._emit_expr(args[1], top_level=True)})"
        if cid == "B17":
            return f"{self._emit_receiver(args[0])}.endswith({self._emit_expr(args[1], top_level=True)})"
        if cid == "B18":
            return f"{self._emit_receiver(args[0])}.find({self._emit_expr(args[1], top_level=True)})"

        # Klasse C Expression
        if cid == "C4":
            cond_clean = self._emit_expr(
                args[0],
                top_level=not (isinstance(args[0], CommandCall) and args[0].command_id in ("C4", "E5")),
            )
            if_t_clean = self._emit_expr(
                args[1],
                top_level=not (isinstance(args[1], CommandCall) and args[1].command_id in ("C4", "E5")),
            )
            if_f_clean = self._emit_expr(
                args[2],
                top_level=not (isinstance(args[2], CommandCall) and args[2].command_id in ("C4", "E5")),
            )
            expr = f"{if_t_clean} if {cond_clean} else {if_f_clean}"
            return expr if top_level else f"({expr})"

        # Klasse D Expressions
        if cid == "D3":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"range({rendered})"
        if cid == "D6":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"enumerate({rendered})"
        if cid == "D7":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"zip({rendered})"
        if cid == "D8":
            return f"reversed({self._emit_expr(args[0], top_level=True)})"

        # Klasse E Expressions / Dual
        if cid == "E3":
            fn_name = _ident_value(args[0])
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[1:])
            return f"{fn_name}({call_args})"
        if cid == "E5":
            param = _ident_value(args[0])
            body = self._emit_expr(args[1], top_level=True)
            expr = f"lambda {param}: {body}"
            return expr if top_level else f"({expr})"
        if cid == "E6":
            kw_name = _ident_value(args[0])
            kw_val = self._emit_expr(args[1], top_level=True)
            return f"{kw_name}={kw_val}"
        if cid == "E7":
            fn = self._emit_expr(args[0], top_level=True)
            it = self._emit_expr(args[1], top_level=True)
            return f"list(map({fn}, {it}))"
        if cid == "E8":
            fn = self._emit_expr(args[0], top_level=True)
            it = self._emit_expr(args[1], top_level=True)
            return f"list(filter({fn}, {it}))"

        # Klasse F Expressions
        if cid == "F2":
            prompt = self._emit_expr(args[0], top_level=True) if args else ""
            return f"input({prompt})"
        if cid == "F3":
            tmpl = (
                self._emit_n_literal(args[0], allow_interpolation=False)
                if isinstance(args[0], NLiteral)
                else self._emit_receiver(args[0])
            )
            fmt_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[1:])
            return f"{tmpl}.format({fmt_args})"
        if cid == "F4":
            return f"repr({self._emit_expr(args[0], top_level=True)})"
        if cid == "F5":
            val = self._emit_expr(args[0], top_level=True)
            spec = self._emit_expr(args[1], top_level=True)
            return f"format({val}, {spec})"

        # Klasse G Expressions / Dual
        if cid == "G1":
            items = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"[{items}]"
        if cid == "G2":
            pairs: list[str] = []
            for idx in range(0, len(args), 2):
                k = self._emit_expr(args[idx], top_level=True)
                v = self._emit_expr(args[idx + 1], top_level=True)
                pairs.append(f"{k}: {v}")
            return "{" + ", ".join(pairs) + "}"
        if cid == "G3":
            if not args:
                return "set()"
            items = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return "{" + items + "}"
        if cid == "G4":
            if not args:
                return "()"
            if len(args) == 1:
                return f"({self._emit_expr(args[0], top_level=True)},)"
            items = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"({items})"
        if cid == "G5":
            col = self._emit_receiver(args[0])
            idx = self._emit_expr(args[1], top_level=True)
            return f"{col}[{idx}]"
        if cid == "G7":
            col = self._emit_receiver(args[0])
            start = "" if isinstance(args[1], NoneLiteral) else self._emit_expr(args[1], top_level=True)
            stop = "" if isinstance(args[2], NoneLiteral) else self._emit_expr(args[2], top_level=True)
            if len(args) >= 4:
                step = "" if isinstance(args[3], NoneLiteral) else self._emit_expr(args[3], top_level=True)
                return f"{col}[{start}:{stop}:{step}]"
            return f"{col}[{start}:{stop}]"
        if cid == "G8":
            return f"len({self._emit_expr(args[0], top_level=True)})"
        if cid == "G11":
            lst = self._emit_receiver(args[0])
            idx_str = self._emit_expr(args[1], top_level=True) if len(args) >= 2 else ""
            return f"{lst}.pop({idx_str})"
        if cid == "G13":
            it = self._emit_expr(args[0], top_level=True)
            if len(args) >= 2:
                rev = self._emit_expr(args[1], top_level=True)
                return f"sorted({it}, reverse={rev})"
            return f"sorted({it})"
        if cid == "G14":
            d = self._emit_receiver(args[0])
            key = self._emit_expr(args[1], top_level=True)
            if len(args) >= 3:
                default = self._emit_expr(args[2], top_level=True)
                return f"{d}.get({key}, {default})"
            return f"{d}.get({key})"
        if cid == "G15":
            return f"list({self._emit_receiver(args[0])}.keys())"
        if cid == "G16":
            return f"list({self._emit_receiver(args[0])}.values())"
        if cid == "G17":
            return f"list({self._emit_receiver(args[0])}.items())"
        if cid == "G18":
            var = _ident_value(args[0])
            it_top = not (isinstance(args[1], CommandCall) and args[1].command_id in ("C4", "E5"))
            body_top = not (isinstance(args[2], CommandCall) and args[2].command_id == "E5")
            it = self._emit_expr(args[1], top_level=it_top)
            body = self._emit_expr(args[2], top_level=body_top)
            if len(args) >= 4:
                cond_top = not (isinstance(args[3], CommandCall) and args[3].command_id in ("C4", "E5"))
                cond = self._emit_expr(args[3], top_level=cond_top)
                return f"[{body} for {var} in {it} if {cond}]"
            return f"[{body} for {var} in {it}]"

        # Klasse H Expressions
        if cid == "H1":
            path = self._emit_expr(args[0], top_level=True)
            enc = self._emit_expr(args[1], top_level=True) if len(args) >= 2 else '"utf-8"'
            return f"Path({path}).read_text(encoding={enc})"
        if cid == "H4":
            path = self._emit_expr(args[0], top_level=True)
            enc = self._emit_expr(args[1], top_level=True) if len(args) >= 2 else '"utf-8"'
            return f"Path({path}).read_text(encoding={enc}).splitlines()"
        if cid == "H5":
            return f"Path({self._emit_expr(args[0], top_level=True)}).exists()"
        if cid == "H7":
            return f"[str(p) for p in Path({self._emit_expr(args[0], top_level=True)}).iterdir()]"

        # Klasse J Expressions / Dual
        if cid == "J5":
            mod = _ident_value(args[0])
            fn = _ident_value(args[1])
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[2:])
            return f"{mod}.{fn}({call_args})"
        if cid == "J6":
            return f"{_ident_value(args[0])}.{_ident_value(args[1])}"

        # Klasse K & L Operatoren
        if cid in _NARY_INFIX_OPS:
            op = _NARY_INFIX_OPS[cid]
            parts = [self._emit_expr(a, top_level=False) for a in args]
            expr = op.join(parts)
            return expr if top_level else f"({expr})"
        if cid in _BINARY_INFIX_OPS:
            op = _BINARY_INFIX_OPS[cid]
            left = self._emit_expr(args[0], top_level=False)
            right = self._emit_expr(args[1], top_level=False)
            expr = f"{left}{op}{right}"
            return expr if top_level else f"({expr})"
        if cid == "K7":
            if isinstance(args[0], NumberLiteral) and args[0].raw.startswith("-"):
                base = f"({args[0].raw})"
            else:
                base = self._emit_expr(args[0], top_level=False)
            exp = self._emit_expr(args[1], top_level=False)
            expr = f"{base} ** {exp}"
            return expr if top_level else f"({expr})"
        if cid == "K8":
            if isinstance(args[0], NumberLiteral) and args[0].raw.startswith("-"):
                inner = f"({args[0].raw})"
            else:
                inner = self._emit_expr(args[0], top_level=False)
            expr = f"-{inner}"
            return expr if top_level else f"({expr})"
        if cid == "K9":
            return f"abs({self._emit_expr(args[0], top_level=True)})"
        if cid == "K10":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"round({rendered})"
        if cid == "K11":
            return f"math.sqrt({self._emit_expr(args[0], top_level=True)})"
        if cid == "K12":
            return f"math.floor({self._emit_expr(args[0], top_level=True)})"
        if cid == "K13":
            return f"math.ceil({self._emit_expr(args[0], top_level=True)})"
        if cid == "K14":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"min({rendered})"
        if cid == "K15":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"max({rendered})"
        if cid == "K16":
            return f"sum({self._emit_expr(args[0], top_level=True)})"

        if cid == "L9":
            operand = self._emit_expr(args[0], top_level=False)
            expr = f"not {operand}"
            return expr if top_level else f"({expr})"
        if cid == "L14":
            return f"all({self._emit_expr(args[0], top_level=True)})"
        if cid == "L15":
            return f"any({self._emit_expr(args[0], top_level=True)})"

        # Klasse M Expressions / Dual
        if cid == "M2":
            cls_name = _ident_value(args[0])
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[1:])
            return f"{cls_name}({call_args})"
        if cid == "M3":
            return f"{self._emit_receiver(args[0])}.{_ident_value(args[1])}"
        if cid == "M5":
            obj = self._emit_receiver(args[0])
            method = _ident_value(args[1])
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[2:])
            return f"{obj}.{method}({call_args})"
        if cid == "M6":
            method = _ident_value(args[0])
            call_args = ", ".join(self._emit_expr(a, top_level=True) for a in args[1:])
            return f"super().{method}({call_args})"
        if cid == "M7":
            obj = self._emit_expr(args[0], top_level=True)
            cls_name = _ident_value(args[1])
            return f"isinstance({obj}, {cls_name})"
        if cid == "M8":
            obj = self._emit_expr(args[0], top_level=True)
            attr = self._emit_expr(args[1], top_level=True)
            return f"hasattr({obj}, {attr})"
        if cid == "M9":
            rendered = ", ".join(self._emit_expr(a, top_level=True) for a in args)
            return f"getattr({rendered})"

        raise ValueError(f"Nicht unterstützter Befehl im Python-Transpiler: {cid}")


def transpile(
    program: Program,
    registry: CommandRegistry | None = None,
) -> str:
    """Übersetzt einen validierten Qodely-Cheap-AST deterministisch in Python-Code."""
    return PythonTranspiler(registry).transpile(program)
