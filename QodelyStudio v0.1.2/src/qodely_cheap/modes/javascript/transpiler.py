"""Deterministischer Qodely-Cheap -> JavaScript (ES2022+) Transpiler.

Übersetzt einen validierten Qodely-Cheap-AST strikt deterministisch in sauberes,
idiomatisches ES2022+ JavaScript (2-Space-Einrückung, Semikolons, deduplizierte Imports).
"""

from __future__ import annotations

import json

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

from .registry import JSCommandRegistry, get_default_js_registry

_INDENT = "  "

_JS_OP_MAP: dict[str, str] = {
    "+": "+",
    "-": "-",
    "*": "*",
    "/": "/",
    "%": "%",
    "**": "**",
    "==": "===",
    "!=": "!==",
    "<": "<",
    "<=": "<=",
    ">": ">",
    ">=": ">=",
    "and": "&&",
    "or": "||",
    "is": "===",
    "is not": "!==",
}

_OP_PRECEDENCE: dict[str, int] = {
    "or": 1,
    "and": 2,
    "==": 3,
    "!=": 3,
    "<": 3,
    "<=": 3,
    ">": 3,
    ">=": 3,
    "in": 3,
    "not in": 3,
    "is": 3,
    "is not": 3,
    "+": 4,
    "-": 4,
    "*": 5,
    "/": 5,
    "//": 5,
    "%": 5,
    "**": 6,
}


def _extract_ident(node: ExprNode) -> str:
    """Extrahiert den Namen aus IdentExpr oder NLiteral."""
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, NLiteral):
        return node.value
    raise ValueError(f"Erwartete Bezeichnerknoten, erhielt {type(node).__name__}.")


def _extract_module_specifier(node: ExprNode) -> str:
    """Extrahiert einen ES-Modulbezeichner aus NLiteral, IdentExpr oder AttrAccessExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        return f"{_extract_module_specifier(node.obj)}.{node.attr}"
    raise ValueError(f"Erwartete Modulbezeichner, erhielt {type(node).__name__}.")


def _escape_template_literal_text(raw: str) -> str:
    """Escaped Rohtext für ein JavaScript-Template-Literal (`...`)."""
    # split_n_interpolation escaped '{' als '{{' und '}' als '}}' (Python-f-String-Konvention);
    # für JS-Template-Literals zurückwandeln und JS-Sonderzeichen escapen.
    unescaped = raw.replace("{{", "{").replace("}}", "}")
    out: list[str] = []
    i = 0
    n = len(unescaped)
    while i < n:
        ch = unescaped[i]
        if ch == "\\":
            out.append("\\\\")
        elif ch == "`":
            out.append("\\`")
        elif ch == "$" and i + 1 < n and unescaped[i + 1] == "{":
            out.append("\\${")
            i += 2
            continue
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _needs_parens_for_member(expr: ExprNode) -> bool:
    """Prüft, ob ein Ausdruck vor '.attr' oder '[idx]' geklammert werden muss."""
    if isinstance(expr, (BinaryOpExpr, UnaryOpExpr)):
        return True
    if isinstance(expr, NumberLiteral):
        # z. B. (42).toString() statt 42.toString()
        return True
    if isinstance(expr, CommandCall) and expr.command_id in (
        "A1",
        "A3",
        "C4",
        "E4",
        "E6",
        "K1",
        "K2",
        "K3",
        "K4",
        "K5",
        "K6",
        "L1",
        "L2",
        "L3",
        "L4",
        "L5",
        "L6",
        "L7",
        "L8",
        "L9",
        "M2",
        "M6",
    ):
        return True
    return False


class JSTranspiler:
    """Deterministischer AST-zu-JavaScript-Transpiler (ES2022+)."""

    def __init__(self, registry: JSCommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_js_registry()
        self._auto_imports: list[str] = []
        self._auto_import_set: set[str] = set()
        self._class_names: set[str] = set()
        # Stack aus Funktions-/Modul-Kontexten; jeder Kontext ist ein Stack aus Block-Scopes
        self._fn_scopes: list[list[set[str]]] = [[set()]]

    def transpile(self, program: Program) -> str:
        """Übersetzt ein Program-AST deterministisch in ES2022+ JavaScript-Quelltext."""
        self._auto_imports = []
        self._auto_import_set = set()
        self._class_names = set()
        self._fn_scopes = [[set()]]

        self._collect_class_names(program.statements)

        body_lines: list[str] = []
        for stmt in program.statements:
            body_lines.extend(self._emit_stmt(stmt, indent=0, in_class=False))

        final_lines: list[str] = []
        if self._auto_imports:
            final_lines.extend(self._auto_imports)
            if body_lines:
                final_lines.append("")

        final_lines.extend(body_lines)
        if not final_lines:
            return ""
        return "\n".join(final_lines).rstrip() + "\n"

    # -------------------------------------------------------------------------
    # Scope- und Klassen-Hilfsmethoden
    # -------------------------------------------------------------------------

    def _collect_class_names(self, stmts: list[StmtNode]) -> None:
        for stmt in stmts:
            if isinstance(stmt, CommandCall):
                if stmt.command_id == "M1" and stmt.args:
                    try:
                        self._class_names.add(_extract_ident(stmt.args[0]))
                    except ValueError:
                        pass
                if stmt.block:
                    self._collect_class_names(stmt.block)
            elif isinstance(stmt, ChainedCommand):
                for part in stmt.all_parts:
                    if part.block:
                        self._collect_class_names(part.block)

    def _add_auto_import(self, import_line: str) -> None:
        if import_line not in self._auto_import_set:
            self._auto_import_set.add(import_line)
            self._auto_imports.append(import_line)

    def _is_declared(self, name: str) -> bool:
        current_fn = self._fn_scopes[-1]
        return any(name in block_scope for block_scope in current_fn)

    def _declare(self, name: str) -> None:
        self._fn_scopes[-1][-1].add(name)

    def _push_block_scope(self, initial: list[str] | None = None) -> None:
        self._fn_scopes[-1].append(set(initial or ()))

    def _pop_block_scope(self) -> None:
        self._fn_scopes[-1].pop()

    def _push_fn_scope(self, params: list[str]) -> None:
        self._fn_scopes.append([set(params)])

    def _pop_fn_scope(self) -> None:
        self._fn_scopes.pop()

    # -------------------------------------------------------------------------
    # Statement-Emission
    # -------------------------------------------------------------------------

    def _emit_stmt(self, stmt: StmtNode, *, indent: int, in_class: bool) -> list[str]:
        pad = _INDENT * indent
        if isinstance(stmt, CommentNode):
            text = stmt.text.lstrip("#").strip()
            return [f"{pad}// {text}" if text else f"{pad}//"]

        if isinstance(stmt, CallExpr):
            return [f"{pad}{self._emit_expr(stmt)};"]

        if isinstance(stmt, ChainedCommand):
            return self._emit_chain(stmt, indent=indent)

        if isinstance(stmt, CommandCall):
            return self._emit_command_stmt(stmt, indent=indent, in_class=in_class)

        raise ValueError(f"Unbekannter Statement-Knoten: {type(stmt).__name__}")

    def _emit_block(
        self,
        block: list[StmtNode] | None,
        *,
        indent: int,
        in_class: bool = False,
    ) -> list[str]:
        if not block:
            return []
        lines: list[str] = []
        for stmt in block:
            lines.extend(self._emit_stmt(stmt, indent=indent, in_class=in_class))
        return lines

    def _emit_chain(self, chain: ChainedCommand, *, indent: int) -> list[str]:
        pad = _INDENT * indent
        head = chain.head
        lines: list[str] = []

        if head.command_id == "C1":
            cond = self._emit_expr(head.args[0])
            lines.append(f"{pad}if ({cond}) {{")
            self._push_block_scope()
            lines.extend(self._emit_block(head.block, indent=indent + 1))
            self._pop_block_scope()

            for clause in chain.clauses:
                for comment in clause.leading_comments:
                    lines.extend(self._emit_stmt(comment, indent=indent + 1, in_class=False))
                if clause.command_id == "C2":
                    c_cond = self._emit_expr(clause.args[0])
                    lines.append(f"{pad}}} else if ({c_cond}) {{")
                elif clause.command_id == "C3":
                    lines.append(f"{pad}}} else {{")
                self._push_block_scope()
                lines.extend(self._emit_block(clause.block, indent=indent + 1))
                self._pop_block_scope()

            lines.append(f"{pad}}}")
            return lines

        if head.command_id == "I1":
            lines.append(f"{pad}try {{")
            self._push_block_scope()
            lines.extend(self._emit_block(head.block, indent=indent + 1))
            self._pop_block_scope()

            for clause in chain.clauses:
                for comment in clause.leading_comments:
                    lines.extend(self._emit_stmt(comment, indent=indent + 1, in_class=False))
                if clause.command_id == "I2":
                    if clause.args:
                        err_name = _extract_ident(clause.args[0])
                        lines.append(f"{pad}}} catch ({err_name}) {{")
                        self._push_block_scope([err_name])
                    else:
                        lines.append(f"{pad}}} catch {{")
                        self._push_block_scope()
                    lines.extend(self._emit_block(clause.block, indent=indent + 1))
                    self._pop_block_scope()
                elif clause.command_id == "I3":
                    lines.append(f"{pad}}} finally {{")
                    self._push_block_scope()
                    lines.extend(self._emit_block(clause.block, indent=indent + 1))
                    self._pop_block_scope()

            lines.append(f"{pad}}}")
            return lines

        # Fallback
        lines.extend(self._emit_command_stmt(head, indent=indent, in_class=False))
        for clause in chain.clauses:
            lines.extend(self._emit_command_stmt(clause, indent=indent, in_class=False))
        return lines

    def _emit_command_stmt(
        self,
        call: CommandCall,
        *,
        indent: int,
        in_class: bool,
    ) -> list[str]:
        pad = _INDENT * indent
        cid = call.command_id
        args = call.args

        # Auto-Imports aus Registry prüfen
        spec = self._registry.get(cid)
        if spec is not None:
            for imp in spec.auto_imports:
                self._add_auto_import(imp)

        # --- Klasse A ---
        if cid == "A1":
            return [f"{pad}{self._emit_command_expr(call)};"]
        if cid == "A2":
            return [f"{pad}/* pass */"]

        # --- Klasse B ---
        if cid == "B1":
            if isinstance(args[0], AttrAccessExpr):
                target_code = self._emit_expr(args[0])
                val_code = self._emit_expr(args[1])
                return [f"{pad}{target_code} = {val_code};"]
            name = _extract_ident(args[0])
            if (
                isinstance(args[1], BinaryOpExpr)
                and args[1].op == "/"
                and isinstance(args[1].left, IdentExpr)
                and args[1].left.name == name
            ):
                rhs_code = self._emit_expr(args[1].right)
                return [f"{pad}{name} /= {rhs_code};"]
            val_code = self._emit_expr(args[1])
            if self._is_declared(name):
                return [f"{pad}{name} = {val_code};"]
            self._declare(name)
            return [f"{pad}let {name} = {val_code};"]

        if cid == "B2":
            name = _extract_ident(args[0])
            val_code = self._emit_expr(args[1])
            self._declare(name)
            return [f"{pad}const {name} = {val_code};"]

        if cid in ("B3", "B4", "B5"):
            op = {"B3": "+=", "B4": "-=", "B5": "*="}[cid]
            target_code = (
                self._emit_expr(args[0])
                if isinstance(args[0], AttrAccessExpr)
                else _extract_ident(args[0])
            )
            val_code = self._emit_expr(args[1])
            return [f"{pad}{target_code} {op} {val_code};"]

        # --- Klasse C ---
        if cid == "C1":
            cond = self._emit_expr(args[0])
            lines = [f"{pad}if ({cond}) {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        # --- Klasse D ---
        if cid == "D1":
            var_name = _extract_ident(args[0])
            iter_node = args[1]
            header: str | None = None
            if isinstance(iter_node, CommandCall) and iter_node.command_id == "D3":
                r_args = iter_node.args
                if len(r_args) == 1:
                    stop = self._emit_expr(r_args[0])
                    header = f"{pad}for (let {var_name} = 0; {var_name} < {stop}; {var_name}++) {{"
                elif len(r_args) == 2:
                    start = self._emit_expr(r_args[0])
                    stop = self._emit_expr(r_args[1])
                    header = f"{pad}for (let {var_name} = {start}; {var_name} < {stop}; {var_name}++) {{"
                elif len(r_args) == 3:
                    start = self._emit_expr(r_args[0])
                    stop = self._emit_expr(r_args[1])
                    step_node = r_args[2]
                    step = self._emit_expr(step_node)
                    if isinstance(step_node, NumberLiteral) and step_node.value > 0:
                        inc = f"{var_name}++" if step_node.value == 1 else f"{var_name} += {step}"
                        header = f"{pad}for (let {var_name} = {start}; {var_name} < {stop}; {inc}) {{"
                    elif (isinstance(step_node, NumberLiteral) and step_node.value < 0) or (
                        isinstance(step_node, UnaryOpExpr)
                        and step_node.op == "-"
                        and isinstance(step_node.operand, NumberLiteral)
                        and step_node.operand.value > 0
                    ):
                        header = f"{pad}for (let {var_name} = {start}; {var_name} > {stop}; {var_name} += {step}) {{"
            if header is None:
                iter_code = self._emit_expr(iter_node)
                header = f"{pad}for (const {var_name} of {iter_code}) {{"
            lines = [header]
            self._push_block_scope([var_name])
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "D2":
            cond = self._emit_expr(args[0])
            lines = [f"{pad}while ({cond}) {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "D4":
            return [f"{pad}break;"]
        if cid == "D5":
            return [f"{pad}continue;"]

        # --- Klasse E ---
        if cid in ("E1", "E5"):
            is_async = cid == "E5"
            fn_name = _extract_ident(args[0])
            raw_params = [_extract_ident(p) for p in args[1:]]
            # In Klassenmethoden (innerhalb M1) wird ein führendes 'self' entfernt (implizites 'this')
            if in_class and raw_params and raw_params[0] == "self":
                params = raw_params[1:]
            else:
                params = raw_params

            params_str = ", ".join(params)
            if in_class:
                header = f"{pad}{'async ' if is_async else ''}{fn_name}({params_str}) {{"
            else:
                self._declare(fn_name)
                header = f"{pad}{'async ' if is_async else ''}function {fn_name}({params_str}) {{"

            lines = [header]
            self._push_fn_scope(params)
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_fn_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "E2":
            if not args:
                return [f"{pad}return;"]
            return [f"{pad}return {self._emit_expr(args[0])};"]

        if cid in ("E3", "E6"):
            return [f"{pad}{self._emit_command_expr(call)};"]

        # --- Klasse F ---
        if cid == "F1":
            vals = ", ".join(self._emit_expr(a) for a in args)
            return [f"{pad}console.log({vals});"]
        if cid == "F2":
            vals = ", ".join(self._emit_expr(a) for a in args)
            return [f"{pad}console.error({vals});"]
        if cid == "F3":
            vals = ", ".join(self._emit_expr(a) for a in args)
            return [f"{pad}console.warn({vals});"]

        # --- Klasse G ---
        if cid == "G5":
            col = self._emit_member_target(args[0])
            idx = self._emit_expr(args[1])
            val = self._emit_expr(args[2])
            return [f"{pad}{col}[{idx}] = {val};"]
        if cid == "G7":
            arr = self._emit_member_target(args[0])
            item = self._emit_expr(args[1])
            return [f"{pad}{arr}.push({item});"]
        if cid == "G8":
            return [f"{pad}{self._emit_command_expr(call)};"]

        # --- Klasse H ---
        if cid == "H2":
            path_code = self._emit_expr(args[0])
            content_code = self._emit_expr(args[1])
            return [f'{pad}fs.writeFileSync({path_code}, String({content_code}), "utf8");']

        # --- Klasse I ---
        if cid == "I4":
            msg = self._emit_expr(args[0])
            return [f"{pad}throw new Error({msg});"]

        # --- Klasse J ---
        if cid == "J1":
            mod = _extract_module_specifier(args[0])
            alias = _extract_ident(args[1])
            self._declare(alias)
            return [f"{pad}import {alias} from {json.dumps(mod, ensure_ascii=False)};"]
        if cid == "J2":
            mod = _extract_module_specifier(args[0])
            sym = _extract_ident(args[1])
            self._declare(sym)
            return [f"{pad}import {{ {sym} }} from {json.dumps(mod, ensure_ascii=False)};"]
        if cid == "J3":
            sym = _extract_ident(args[0])
            return [f"{pad}export {{ {sym} }};"]

        # --- Klasse M ---
        if cid == "M1":
            return self._emit_class(call, indent=indent)

        if cid == "M4":
            obj = self._emit_member_target(args[0])
            attr = _extract_ident(args[1])
            if (
                isinstance(args[2], BinaryOpExpr)
                and args[2].op == "/"
                and isinstance(args[2].left, AttrAccessExpr)
                and args[2].left.attr == attr
                and self._emit_member_target(args[2].left.obj) == obj
            ):
                rhs_code = self._emit_expr(args[2].right)
                return [f"{pad}{obj}.{attr} /= {rhs_code};"]
            val = self._emit_expr(args[2])
            return [f"{pad}{obj}.{attr} = {val};"]

        if cid == "M5":
            return [f"{pad}{self._emit_command_expr(call)};"]

        # Generischer Fallback für Dual-Role-Ausdrücke
        return [f"{pad}{self._emit_command_expr(call)};"]

    def _emit_class(self, call: CommandCall, *, indent: int) -> list[str]:
        pad = _INDENT * indent
        cls_name = _extract_ident(call.args[0])
        self._declare(cls_name)

        bases: list[str] = []
        fields: list[str] = []
        for arg in call.args[1:]:
            ident = _extract_ident(arg)
            if ident[0].isupper():
                bases.append(ident)
            else:
                fields.append(ident)

        extends_part = f" extends {bases[0]}" if bases else ""
        lines = [f"{pad}class {cls_name}{extends_part} {{"]

        has_explicit_ctor = any(
            isinstance(stmt, CommandCall)
            and stmt.command_id == "E1"
            and stmt.args
            and _extract_ident(stmt.args[0]) == "constructor"
            for stmt in (call.block or [])
        )

        if fields and not has_explicit_ctor:
            ctor_pad = _INDENT * (indent + 1)
            body_pad = _INDENT * (indent + 2)
            lines.append(f"{ctor_pad}constructor({', '.join(fields)}) {{")
            if bases:
                lines.append(f"{body_pad}super();")
            for field_name in fields:
                lines.append(f"{body_pad}this.{field_name} = {field_name};")
            lines.append(f"{ctor_pad}}}")

        lines.extend(self._emit_block(call.block, indent=indent + 1, in_class=True))
        lines.append(f"{pad}}}")
        return lines

    # -------------------------------------------------------------------------
    # Expression-Emission
    # -------------------------------------------------------------------------

    def _emit_member_target(self, expr: ExprNode) -> str:
        code = self._emit_expr(expr)
        if _needs_parens_for_member(expr):
            return f"({code})"
        return code

    def _emit_expr(self, expr: ExprNode) -> str:
        if isinstance(expr, CommandCall):
            return self._emit_command_expr(expr)
        if isinstance(expr, NLiteral):
            return self._emit_n_literal(expr)
        if isinstance(expr, NumberLiteral):
            return expr.raw
        if isinstance(expr, BoolLiteral):
            return "true" if expr.value else "false"
        if isinstance(expr, NoneLiteral):
            return "null"
        if isinstance(expr, IdentExpr):
            return "this" if expr.name == "self" else expr.name
        if isinstance(expr, AttrAccessExpr):
            target = self._emit_member_target(expr.obj)
            return f"{target}.{expr.attr}"
        if isinstance(expr, CallExpr):
            args_str = ", ".join(self._emit_expr(a) for a in expr.args)
            if isinstance(expr.callee, IdentExpr) and expr.callee.name in self._class_names:
                return f"new {expr.callee.name}({args_str})"
            callee_code = self._emit_expr(expr.callee)
            return f"{callee_code}({args_str})"
        if isinstance(expr, BinaryOpExpr):
            return self._emit_binary_op(expr)
        if isinstance(expr, UnaryOpExpr):
            return self._emit_unary_op(expr)
        if isinstance(expr, SliceExpr):
            return self._emit_slice(expr)
        raise ValueError(f"Unbekannter Ausdrucksknoten: {type(expr).__name__}")

    def _emit_slice(self, expr: SliceExpr) -> str:
        start_node = None if isinstance(expr.start, NoneLiteral) else expr.start
        stop_node = None if isinstance(expr.stop, NoneLiteral) else expr.stop
        step_node = None if isinstance(expr.step, NoneLiteral) else expr.step

        if step_node is None:
            target = self._emit_member_target(expr.target)
            if start_node is None and stop_node is None:
                return f"{target}.slice()"
            if start_node is not None and stop_node is None:
                return f"{target}.slice({self._emit_expr(start_node)})"
            if start_node is None and stop_node is not None:
                return f"{target}.slice(0, {self._emit_expr(stop_node)})"
            assert start_node is not None and stop_node is not None
            return f"{target}.slice({self._emit_expr(start_node)}, {self._emit_expr(stop_node)})"

        target_expr = self._emit_expr(expr.target)
        start_code = "null" if start_node is None else self._emit_expr(start_node)
        stop_code = "null" if stop_node is None else self._emit_expr(stop_node)
        step_code = self._emit_expr(step_node)
        return (
            "((_t, _a, _b, _k) => { const _n = _t.length, _r = []; "
            "if (_k > 0) { "
            "const _s = _a == null ? 0 : (_a < 0 ? Math.max(0, _n + _a) : Math.min(_n, _a)); "
            "const _e = _b == null ? _n : (_b < 0 ? Math.max(0, _n + _b) : Math.min(_n, _b)); "
            "for (let _i = _s; _i < _e; _i += _k) _r.push(_t[_i]); "
            "} else if (_k < 0) { "
            "const _s = _a == null ? _n - 1 : (_a < 0 ? Math.max(-1, _n + _a) : Math.min(_n - 1, _a)); "
            "const _e = _b == null ? -1 : (_b < 0 ? Math.max(-1, _n + _b) : Math.min(_n - 1, _b)); "
            "for (let _i = _s; _i > _e; _i += _k) _r.push(_t[_i]); "
            "} return typeof _t === \"string\" ? _r.join(\"\") : _r; "
            f"}})({target_expr}, {start_code}, {stop_code}, {step_code})"
        )

    def _emit_n_literal(self, node: NLiteral) -> str:
        segments = split_n_interpolation(node.value)
        if segments is None:
            return json.dumps(node.value, ensure_ascii=False)

        parts: list[str] = ["`"]
        for seg in segments:
            if not seg.is_expr:
                parts.append(_escape_template_literal_text(seg.text))
            else:
                tokens, _ = tokenize(seg.text)
                inner_expr, _ = parse_expression(tokens, mode="javascript")
                if inner_expr is None:
                    parts.append("${" + seg.text.strip() + "}")
                else:
                    parts.append("${" + self._emit_expr(inner_expr) + "}")
        parts.append("`")
        return "".join(parts)

    def _emit_binary_op(self, expr: BinaryOpExpr) -> str:
        op = expr.op
        if op == "//":
            left = self._emit_expr(expr.left)
            right = self._emit_expr(expr.right)
            return f"Math.floor({left} / {right})"
        if op in ("in", "not in"):
            left = self._emit_expr(expr.left)
            if (isinstance(expr.right, CommandCall) and expr.right.command_id == "G1") or isinstance(
                expr.right, NLiteral
            ):
                right = self._emit_member_target(expr.right)
                check = f"{right}.includes({left})"
            elif isinstance(expr.right, CommandCall) and expr.right.command_id == "G3":
                right = self._emit_member_target(expr.right)
                check = f"{right}.has({left})"
            elif isinstance(expr.right, CommandCall) and expr.right.command_id == "G2":
                right_expr = self._emit_expr(expr.right)
                check = f"Object.prototype.hasOwnProperty.call({right_expr}, {left})"
            else:
                right_expr = self._emit_expr(expr.right)
                check = (
                    "((_c, _k) => Array.isArray(_c) || typeof _c === \"string\" ? _c.includes(_k) "
                    ": _c instanceof Set || _c instanceof Map ? _c.has(_k) "
                    ": _c != null && Object.prototype.hasOwnProperty.call(_c, _k))"
                    f"({right_expr}, {left})"
                )
            return f"(!{check})" if op == "not in" else check

        js_op = _JS_OP_MAP.get(op, op)
        my_prec = _OP_PRECEDENCE.get(op, 4)

        left_code = self._emit_expr(expr.left)
        if isinstance(expr.left, BinaryOpExpr):
            left_prec = _OP_PRECEDENCE.get(expr.left.op, 4)
            if left_prec < my_prec or (op == "**" and expr.left.op == "**"):
                left_code = f"({left_code})"

        right_code = self._emit_expr(expr.right)
        if isinstance(expr.right, BinaryOpExpr):
            right_prec = _OP_PRECEDENCE.get(expr.right.op, 4)
            if right_prec < my_prec or (right_prec == my_prec and op in ("-", "/", "%")):
                right_code = f"({right_code})"

        return f"{left_code} {js_op} {right_code}"

    def _emit_unary_op(self, expr: UnaryOpExpr) -> str:
        operand = self._emit_expr(expr.operand)
        if isinstance(expr.operand, BinaryOpExpr):
            operand = f"({operand})"
        if expr.op == "not":
            return f"!{operand}"
        if expr.op == "-":
            if isinstance(expr.operand, UnaryOpExpr) and expr.operand.op == "-":
                return f"-({operand})"
            return f"-{operand}"
        return f"{expr.op}{operand}"

    def _emit_command_expr(self, call: CommandCall) -> str:
        cid = call.command_id
        args = call.args

        spec = self._registry.get(cid)
        if spec is not None:
            for imp in spec.auto_imports:
                self._add_auto_import(imp)

        # --- Klasse A ---
        if cid == "A1":
            return f"await new Promise(r => setTimeout(r, {self._emit_expr(args[0])}))"
        if cid == "A3":
            return f"(typeof {self._emit_expr(args[0])})"
        if cid == "A4":
            return f"JSON.stringify({self._emit_expr(args[0])})"
        if cid == "A5":
            return f"JSON.parse({self._emit_expr(args[0])})"

        # --- Klasse B ---
        if cid == "B6":
            return f"Number({self._emit_expr(args[0])})"
        if cid == "B7":
            return f"String({self._emit_expr(args[0])})"
        if cid == "B8":
            return f"Boolean({self._emit_expr(args[0])})"
        if cid == "B9":
            return f"{self._emit_member_target(args[0])}.toUpperCase()"
        if cid == "B10":
            return f"{self._emit_member_target(args[0])}.toLowerCase()"
        if cid == "B11":
            return f"{self._emit_member_target(args[0])}.trim()"
        if cid == "B12":
            return f"{self._emit_member_target(args[0])}.split({self._emit_expr(args[1])})"
        if cid == "B13":
            return f"{self._emit_member_target(args[0])}.join({self._emit_expr(args[1])})"
        if cid == "B14":
            s = self._emit_member_target(args[0])
            old = self._emit_expr(args[1])
            new = self._emit_expr(args[2])
            return f"{s}.replaceAll({old}, {new})"

        # --- Klasse C ---
        if cid == "C4":
            cond = self._emit_expr(args[0])
            t_val = self._emit_expr(args[1])
            f_val = self._emit_expr(args[2])
            return f"({cond} ? {t_val} : {f_val})"

        # --- Klasse D ---
        if cid == "D3":
            return self._emit_range(args)

        # --- Klasse E ---
        if cid == "E3":
            fn_name = _extract_ident(args[0])
            call_args = ", ".join(self._emit_expr(a) for a in args[1:])
            return f"{fn_name}({call_args})"
        if cid == "E4":
            param = _extract_ident(args[0])
            body = self._emit_expr(args[1])
            # Objekt-Literale im Arrow-Body müssen geklammert werden
            if isinstance(args[1], CommandCall) and args[1].command_id == "G2":
                body = f"({body})"
            return f"(({param}) => {body})"
        if cid == "E6":
            return f"(await {self._emit_expr(args[0])})"

        # --- Klasse G ---
        if cid == "G1":
            items = ", ".join(self._emit_expr(a) for a in args)
            return f"[{items}]"
        if cid == "G2":
            if not args:
                return "{}"
            pairs: list[str] = []
            for i in range(0, len(args), 2):
                k_node = args[i]
                v_code = self._emit_expr(args[i + 1])
                if isinstance(k_node, NLiteral) and split_n_interpolation(k_node.value) is None:
                    k_code = json.dumps(k_node.value, ensure_ascii=False)
                elif isinstance(k_node, NumberLiteral):
                    k_code = k_node.raw
                else:
                    k_code = f"[{self._emit_expr(k_node)}]"
                pairs.append(f"{k_code}: {v_code}")
            return "{ " + ", ".join(pairs) + " }"
        if cid == "G3":
            items = ", ".join(self._emit_expr(a) for a in args)
            return f"new Set([{items}])"
        if cid == "G4":
            col = self._emit_member_target(args[0])
            idx = self._emit_expr(args[1])
            return f"{col}[{idx}]"
        if cid == "G6":
            return f"{self._emit_member_target(args[0])}.length"
        if cid == "G8":
            return f"{self._emit_member_target(args[0])}.pop()"
        if cid == "G9":
            return f"{self._emit_member_target(args[0])}.map({self._emit_expr(args[1])})"
        if cid == "G10":
            return f"{self._emit_member_target(args[0])}.filter({self._emit_expr(args[1])})"
        if cid == "G11":
            return f"Object.keys({self._emit_expr(args[0])})"
        if cid == "G12":
            return f"Object.values({self._emit_expr(args[0])})"

        # --- Klasse H ---
        if cid == "H1":
            return f'fs.readFileSync({self._emit_expr(args[0])}, "utf8")'
        if cid == "H3":
            return f"fs.existsSync({self._emit_expr(args[0])})"

        # --- Klasse K ---
        if cid == "K1":
            return "(" + " + ".join(self._emit_expr(a) for a in args) + ")"
        if cid == "K2":
            return f"({self._emit_expr(args[0])} - {self._emit_expr(args[1])})"
        if cid == "K3":
            return "(" + " * ".join(self._emit_expr(a) for a in args) + ")"
        if cid == "K4":
            return f"({self._emit_expr(args[0])} / {self._emit_expr(args[1])})"
        if cid == "K5":
            return f"({self._emit_expr(args[0])} % {self._emit_expr(args[1])})"
        if cid == "K6":
            return f"({self._emit_expr(args[0])} ** {self._emit_expr(args[1])})"
        if cid == "K7":
            return f"Math.abs({self._emit_expr(args[0])})"
        if cid == "K8":
            return f"Math.round({self._emit_expr(args[0])})"
        if cid == "K9":
            return f"Math.floor({self._emit_expr(args[0])})"
        if cid == "K10":
            return f"Math.ceil({self._emit_expr(args[0])})"
        if cid == "K11":
            return f"Math.sqrt({self._emit_expr(args[0])})"
        if cid == "K12":
            vals = ", ".join(self._emit_expr(a) for a in args)
            return f"Math.min({vals})"
        if cid == "K13":
            vals = ", ".join(self._emit_expr(a) for a in args)
            return f"Math.max({vals})"

        # --- Klasse L ---
        if cid == "L1":
            return f"({self._emit_expr(args[0])} === {self._emit_expr(args[1])})"
        if cid == "L2":
            return f"({self._emit_expr(args[0])} !== {self._emit_expr(args[1])})"
        if cid == "L3":
            return f"({self._emit_expr(args[0])} > {self._emit_expr(args[1])})"
        if cid == "L4":
            return f"({self._emit_expr(args[0])} >= {self._emit_expr(args[1])})"
        if cid == "L5":
            return f"({self._emit_expr(args[0])} < {self._emit_expr(args[1])})"
        if cid == "L6":
            return f"({self._emit_expr(args[0])} <= {self._emit_expr(args[1])})"
        if cid == "L7":
            return "(" + " && ".join(self._emit_expr(a) for a in args) + ")"
        if cid == "L8":
            return "(" + " || ".join(self._emit_expr(a) for a in args) + ")"
        if cid == "L9":
            return f"(!{self._emit_expr(args[0])})"

        # --- Klasse M ---
        if cid == "M2":
            cls_name = _extract_ident(args[0])
            ctor_args = ", ".join(self._emit_expr(a) for a in args[1:])
            return f"new {cls_name}({ctor_args})"
        if cid == "M3":
            obj = self._emit_member_target(args[0])
            attr = _extract_ident(args[1])
            return f"{obj}.{attr}"
        if cid == "M5":
            obj = self._emit_member_target(args[0])
            method = _extract_ident(args[1])
            m_args = ", ".join(self._emit_expr(a) for a in args[2:])
            return f"{obj}.{method}({m_args})"
        if cid == "M6":
            obj = self._emit_expr(args[0])
            cls_name = _extract_ident(args[1])
            return f"({obj} instanceof {cls_name})"

        raise ValueError(f"Nicht unterstützter JS-Ausdrucksbefehl: {cid}")

    def _emit_range(self, args: list[ExprNode]) -> str:
        if len(args) == 1:
            stop = self._emit_expr(args[0])
            return f"Array.from({{ length: Math.max(0, {stop}) }}, (_, _idx) => _idx)"
        if len(args) == 2:
            start = self._emit_expr(args[0])
            stop = self._emit_expr(args[1])
            return (
                f"Array.from({{ length: Math.max(0, ({stop}) - ({start})) }}, "
                f"(_, _idx) => ({start}) + _idx)"
            )
        start = self._emit_expr(args[0])
        stop = self._emit_expr(args[1])
        step = self._emit_expr(args[2])
        return (
            f"Array.from({{ length: Math.max(0, Math.ceil((({stop}) - ({start})) / ({step}))) }}, "
            f"(_, _idx) => ({start}) + _idx * ({step}))"
        )


def transpile_js_ast(
    program: Program,
    registry: JSCommandRegistry | None = None,
) -> str:
    """Bequemer Einstiegspunkt: übersetzt ein Program-AST deterministisch in JavaScript."""
    return JSTranspiler(registry=registry).transpile(program)
