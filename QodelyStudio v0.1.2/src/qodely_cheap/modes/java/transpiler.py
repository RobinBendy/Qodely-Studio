"""Deterministischer Qodely-Cheap -> Java (17/21) Transpiler.

Übersetzt einen validierten Qodely-Cheap-AST strikt deterministisch in sauberes,
idiomatisches Java 17/21 (ohne Preview-Features, 4-Space-Einrückung, automatische
Typinferenz für Methoden/Felder/Lambdas sowie deduplizierte, sortierte Imports).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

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

from .registry import JavaCommandRegistry, get_default_java_registry

_INDENT = "    "
_UNKNOWN = "UNKNOWN"
_NULL_TYPE = "NULL"

_PRIMITIVE_TYPES: frozenset[str] = frozenset(
    {"boolean", "byte", "char", "double", "float", "int", "long", "short"}
)

_NUMERIC_TYPES: frozenset[str] = frozenset({"int", "long", "double", "float"})

_CHECKED_IO_COMMANDS: frozenset[str] = frozenset({"J1", "J2", "J4", "J5"})

_JAVA_OP_MAP: dict[str, str] = {
    "+": "+",
    "-": "-",
    "*": "*",
    "/": "/",
    "%": "%",
    "==": "==",
    "!=": "!=",
    "<": "<",
    "<=": "<=",
    ">": ">",
    ">=": ">=",
    "and": "&&",
    "or": "||",
    "is": "==",
    "is not": "!=",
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


def _extract_dotted(node: ExprNode) -> str:
    """Extrahiert einen gepunkteten Java-Namen aus NLiteral, IdentExpr oder AttrAccessExpr."""
    if isinstance(node, NLiteral):
        return node.value
    if isinstance(node, IdentExpr):
        return node.name
    if isinstance(node, AttrAccessExpr):
        return f"{_extract_dotted(node.obj)}.{node.attr}"
    raise ValueError(f"Erwartete gepunkteten Namen, erhielt {type(node).__name__}.")


def _box_type(java_type: str) -> str:
    """Wandelt primitive Java-Typen in ihre Wrapper-Typen für Generics um."""
    mapping = {
        "int": "Integer",
        "double": "Double",
        "long": "Long",
        "boolean": "Boolean",
        "float": "Float",
        "char": "Character",
        "byte": "Byte",
        "short": "Short",
        _UNKNOWN: "Object",
        _NULL_TYPE: "Object",
        "void": "Void",
    }
    return mapping.get(java_type, java_type)


def _unify_types(t1: str, t2: str) -> str:
    """Vereinigt zwei inferierte Java-Typen deterministisch."""
    if t1 == _UNKNOWN:
        return t2
    if t2 == _UNKNOWN:
        return t1
    if t1 == t2:
        return t1
    if t1 == _NULL_TYPE:
        return "Object" if t2 in _PRIMITIVE_TYPES else t2
    if t2 == _NULL_TYPE:
        return "Object" if t1 in _PRIMITIVE_TYPES else t1
    pair = {t1, t2}
    if pair == {"int", "double"} or pair == {"long", "double"} or pair == {"float", "double"}:
        return "double"
    if pair == {"int", "long"}:
        return "long"
    if pair == {"int", "float"}:
        return "float"
    if t1.startswith("List<") and t2.startswith("List<"):
        inner1 = t1[5:-1]
        inner2 = t2[5:-1]
        unified = _unify_types(inner1, inner2)
        return f"List<{_UNKNOWN if unified == _UNKNOWN else _box_type(unified)}>"
    if t1.startswith("Set<") and t2.startswith("Set<"):
        inner1 = t1[4:-1]
        inner2 = t2[4:-1]
        unified = _unify_types(inner1, inner2)
        return f"Set<{_UNKNOWN if unified == _UNKNOWN else _box_type(unified)}>"
    if t1.startswith("Map<") and t2.startswith("Map<"):
        k1, v1 = _split_map_types(t1)
        k2, v2 = _split_map_types(t2)
        uk = _unify_types(k1, k2)
        uv = _unify_types(v1, v2)
        return f"Map<{_UNKNOWN if uk == _UNKNOWN else _box_type(uk)}, {_UNKNOWN if uv == _UNKNOWN else _box_type(uv)}>"
    return "Object"


def _extract_generic_arg(container_type: str, prefix: str) -> str | None:
    if container_type.startswith(prefix) and container_type.endswith(">"):
        return container_type[len(prefix) : -1]
    return None


def _split_map_types(map_type: str) -> tuple[str, str]:
    inner = _extract_generic_arg(map_type, "Map<")
    if inner is None:
        return ("Object", "Object")
    depth = 0
    for i, ch in enumerate(inner):
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        elif ch == "," and depth == 0:
            return (inner[:i].strip(), inner[i + 1 :].strip())
    return ("Object", "Object")


def _unbox_type(boxed: str) -> str:
    mapping = {
        "Integer": "int",
        "Double": "double",
        "Long": "long",
        "Boolean": "boolean",
        "Float": "float",
    }
    return mapping.get(boxed, boxed)


def _needs_parens_for_member(expr: ExprNode) -> bool:
    """Prüft, ob ein Ausdruck vor '.method()' geklammert werden muss."""
    if isinstance(expr, (BinaryOpExpr, UnaryOpExpr)):
        return True
    if isinstance(expr, CommandCall) and expr.command_id in ("B9", "C4", "E4", "E6", "M2", "M4"):
        return True
    return False


def _is_foreach_target(target_node: ExprNode, target_type: str) -> bool:
    """Erkennt, ob das 2. Argument von D1(var, target) eine Collection/String (for-each) statt einer Zahl ist."""
    if isinstance(target_node, (NLiteral, SliceExpr, RangeExpr)):
        return True
    if isinstance(target_node, CommandCall) and target_node.command_id in (
        "G1",
        "G2",
        "G3",
        "G11",
        "G12",
        "G14",
        "G15",
        "H5",
        "J4",
    ):
        return True
    if (
        target_type in ("String", "List", "Set", "Map")
        or target_type.startswith(("List<", "Set<", "Map<"))
        or target_type.endswith("[]")
    ):
        return True
    return False


@dataclass(slots=True)
class _MethodInfo:
    """Typ- und Metadaten einer E1-Methode (statisch oder Instanzmethode)."""

    name: str
    params: list[str]
    param_types: dict[str, str] = field(default_factory=dict)
    return_type: str = _UNKNOWN
    has_value_return: bool = False
    used_as_value: bool = False
    throws_checked: bool = False
    node: CommandCall | None = None
    owner_class: str | None = None


@dataclass(slots=True)
class _ClassInfo:
    """Typ- und Metadaten einer M1-Klassendefinition."""

    name: str
    base: str | None
    declared_fields: list[str]
    own_fields: list[str] = field(default_factory=list)
    ctor_params: list[str] = field(default_factory=list)
    super_args: list[str] = field(default_factory=list)
    field_types: dict[str, str] = field(default_factory=dict)
    methods: dict[str, _MethodInfo] = field(default_factory=dict)
    needs_noarg_ctor: bool = False
    node: CommandCall | None = None


class _JavaTypeAnalyzer:
    """Deterministische statische Typanalyse für kompaktes Qodely-Cheap -> Java 17/21."""

    def __init__(self) -> None:
        self.classes: dict[str, _ClassInfo] = {}
        self.top_methods: dict[str, _MethodInfo] = {}
        self.main_vars: dict[str, str] = {}
        self.main_widened_vars: dict[str, str] = {}
        self._decl_initial_type: dict[int, str] = {}
        self._decl_final_type: dict[int, str] = {}
        self.main_throws_checked: bool = False
        self.uses_scanner: bool = False
        self._ctor_arg_counts: dict[str, set[int]] = {}
        # Aktueller Statement-Level-Aufruf (Ergebnis wird verworfen, zählt nicht als Wertverwendung)
        self._stmt_level_expr: ExprNode | None = None

    def get_widened_decl_type(
        self,
        decl_call: CommandCall | None,
        initial_type: str,
    ) -> str | None:
        """Liefert den verbreiterten Deklarationstyp für eine lokale Variable (oder None bei unverändertem Typ)."""
        if decl_call is None:
            return None
        final_t = self._decl_final_type.get(id(decl_call))
        if not final_t or final_t in (_UNKNOWN, _NULL_TYPE):
            return None
        if final_t == initial_type:
            return None
        # Java-Generics sind invariant: abweichende Collection-Typen sauber auf Object verbreitern
        if final_t.startswith(("List<", "Set<", "Map<")) and initial_type != final_t:
            return "Object"
        return self._finalize_type(final_t)

    def analyze(self, program: Program) -> None:
        """Analysiert das gesamte Programm in deterministischen Fixpunkt-Durchläufen."""
        self._decl_initial_type = {}
        self._decl_final_type = {}
        self._collect_declarations(program.statements)
        self._resolve_inheritance_layout(program.statements)

        # 3 deterministische Fixpunkt-Iterationen reichen für tiefe Aufrufketten & OOP
        for _ in range(3):
            self.main_vars = {}
            self._analyze_stmts(
                program.statements,
                env=self.main_vars,
                decl_nodes={},
                current_class=None,
                current_method=None,
                is_top_level=True,
            )
            for m_info in self.top_methods.values():
                self._analyze_method_body(m_info, owner_class=None)
            for c_info in self.classes.values():
                for m_info in c_info.methods.values():
                    self._analyze_method_body(m_info, owner_class=c_info.name)

        self._finalize_types()

    def _collect_declarations(self, stmts: list[StmtNode]) -> None:
        for stmt in stmts:
            if not isinstance(stmt, CommandCall):
                continue
            if stmt.command_id == "M1" and stmt.args:
                cls_name = _extract_ident(stmt.args[0])
                base: str | None = None
                fields: list[str] = []
                for arg in stmt.args[1:]:
                    ident = _extract_ident(arg)
                    if ident[0].isupper():
                        base = ident
                    else:
                        fields.append(ident)
                c_info = _ClassInfo(
                    name=cls_name,
                    base=base,
                    declared_fields=fields,
                    field_types={f: _UNKNOWN for f in fields},
                    node=stmt,
                )
                for inner in stmt.block or []:
                    if isinstance(inner, CommandCall) and inner.command_id == "E1" and inner.args:
                        m_name = _extract_ident(inner.args[0])
                        raw_params = [_extract_ident(p) for p in inner.args[1:]]
                        if raw_params and raw_params[0] == "self":
                            params = raw_params[1:]
                        else:
                            params = raw_params
                        c_info.methods[m_name] = _MethodInfo(
                            name=m_name,
                            params=params,
                            param_types={p: _UNKNOWN for p in params},
                            node=inner,
                            owner_class=cls_name,
                        )
                self.classes[cls_name] = c_info
            elif stmt.command_id == "E1" and stmt.args:
                m_name = _extract_ident(stmt.args[0])
                params = [_extract_ident(p) for p in stmt.args[1:]]
                self.top_methods[m_name] = _MethodInfo(
                    name=m_name,
                    params=params,
                    param_types={p: _UNKNOWN for p in params},
                    node=stmt,
                    owner_class=None,
                )

    def _collect_ctor_call_counts(self, stmts: list[StmtNode]) -> None:
        def walk_expr(expr: ExprNode) -> None:
            if isinstance(expr, CommandCall):
                if expr.command_id == "M2" and expr.args:
                    cls_name = _extract_ident(expr.args[0])
                    self._ctor_arg_counts.setdefault(cls_name, set()).add(len(expr.args) - 1)
                for a in expr.args:
                    walk_expr(a)
                if expr.block:
                    self._collect_ctor_call_counts(expr.block)
            elif isinstance(expr, CallExpr):
                if isinstance(expr.callee, IdentExpr) and expr.callee.name in self.classes:
                    self._ctor_arg_counts.setdefault(expr.callee.name, set()).add(len(expr.args))
                walk_expr(expr.callee)
                for a in expr.args:
                    walk_expr(a)
            elif isinstance(expr, AttrAccessExpr):
                walk_expr(expr.obj)
            elif isinstance(expr, BinaryOpExpr):
                walk_expr(expr.left)
                walk_expr(expr.right)
            elif isinstance(expr, UnaryOpExpr):
                walk_expr(expr.operand)
            elif isinstance(expr, SliceExpr):
                walk_expr(expr.target)
                if expr.start is not None:
                    walk_expr(expr.start)
                if expr.stop is not None:
                    walk_expr(expr.stop)
                if expr.step is not None:
                    walk_expr(expr.step)
            elif isinstance(expr, RangeExpr):
                walk_expr(expr.start)
                walk_expr(expr.stop)
                if expr.step is not None:
                    walk_expr(expr.step)

        for stmt in stmts:
            if isinstance(stmt, CommandCall):
                for a in stmt.args:
                    walk_expr(a)
                if stmt.block:
                    self._collect_ctor_call_counts(stmt.block)
            elif isinstance(stmt, ChainedCommand):
                for part in stmt.all_parts:
                    for a in part.args:
                        walk_expr(a)
                    if part.block:
                        self._collect_ctor_call_counts(part.block)
            elif isinstance(stmt, CallExpr):
                walk_expr(stmt)

    def _get_all_base_fields(self, cls_name: str, visited: set[str] | None = None) -> list[str]:
        if visited is None:
            visited = set()
        if cls_name in visited or cls_name not in self.classes:
            return []
        visited.add(cls_name)
        c_info = self.classes[cls_name]
        inherited = self._get_all_base_fields(c_info.base, visited) if c_info.base else []
        result = list(inherited)
        for f in c_info.declared_fields:
            if f not in result:
                result.append(f)
        return result

    def _resolve_inheritance_layout(self, stmts: list[StmtNode]) -> None:
        self._collect_ctor_call_counts(stmts)
        for c_info in self.classes.values():
            if not c_info.base or c_info.base not in self.classes:
                c_info.own_fields = list(c_info.declared_fields)
                c_info.ctor_params = list(c_info.declared_fields)
                c_info.super_args = []
                continue

            base_fields = self._get_all_base_fields(c_info.base)
            own_fields = [f for f in c_info.declared_fields if f not in base_fields]
            c_info.own_fields = own_fields

            if not base_fields:
                c_info.ctor_params = list(own_fields)
                c_info.super_args = []
                continue

            call_counts = self._ctor_arg_counts.get(c_info.name, set())
            full_count = len(base_fields) + len(own_fields)
            own_only_count = len(own_fields)

            # Standard: Sub erbt Basiskonstruktor-Parameter vor den eigenen Feldern,
            # außer Aufrufe übergeben explizit nur die eigenen Felder.
            if call_counts and full_count not in call_counts and own_only_count in call_counts:
                c_info.ctor_params = list(own_fields)
                c_info.super_args = []
                self.classes[c_info.base].needs_noarg_ctor = True
            else:
                c_info.ctor_params = [*base_fields, *own_fields]
                c_info.super_args = list(base_fields)

    def lookup_field_type(self, cls_name: str, field_name: str) -> str:
        """Sucht den Typ eines Klassenfelds inkl. Basisklassen."""
        seen: set[str] = set()
        curr: str | None = cls_name
        while curr and curr not in seen and curr in self.classes:
            seen.add(curr)
            c_info = self.classes[curr]
            if field_name in c_info.field_types:
                return c_info.field_types[field_name]
            curr = c_info.base
        return _UNKNOWN

    def set_field_type(self, cls_name: str, field_name: str, new_type: str) -> None:
        """Aktualisiert den Feldtyp in der deklarierenden Klasse."""
        if new_type == _UNKNOWN:
            return
        seen: set[str] = set()
        curr: str | None = cls_name
        while curr and curr not in seen and curr in self.classes:
            seen.add(curr)
            c_info = self.classes[curr]
            if field_name in c_info.field_types:
                c_info.field_types[field_name] = _unify_types(
                    c_info.field_types[field_name], new_type
                )
                return
            curr = c_info.base

    def lookup_method(self, cls_name: str, method_name: str) -> _MethodInfo | None:
        """Sucht eine Methode in einer Klasse inkl. Basisklassen."""
        seen: set[str] = set()
        curr: str | None = cls_name
        while curr and curr not in seen and curr in self.classes:
            seen.add(curr)
            c_info = self.classes[curr]
            if method_name in c_info.methods:
                return c_info.methods[method_name]
            curr = c_info.base
        return None

    def _analyze_method_body(
        self,
        m_info: _MethodInfo,
        *,
        owner_class: str | None,
    ) -> None:
        if m_info.node is None or not m_info.node.block:
            return
        env: dict[str, str] = dict(m_info.param_types)
        self._analyze_stmts(
            m_info.node.block,
            env=env,
            decl_nodes={},
            current_class=owner_class,
            current_method=m_info,
            is_top_level=False,
        )
        # Rückkopplung aus Body-Constraints in die Parameter-Typen
        for p in m_info.params:
            if p in env and env[p] != _UNKNOWN:
                m_info.param_types[p] = _unify_types(m_info.param_types[p], env[p])

    def _mark_throws_checked(self, current_method: _MethodInfo | None) -> None:
        if current_method is not None:
            current_method.throws_checked = True
        else:
            self.main_throws_checked = True

    def _analyze_stmts(
        self,
        stmts: list[StmtNode],
        *,
        env: dict[str, str],
        decl_nodes: dict[str, CommandCall],
        current_class: str | None,
        current_method: _MethodInfo | None,
        is_top_level: bool,
    ) -> None:
        for stmt in stmts:
            if isinstance(stmt, CommentNode):
                continue
            if isinstance(stmt, CallExpr):
                prev_stmt_expr = self._stmt_level_expr
                self._stmt_level_expr = stmt
                try:
                    self.infer_expr_type(stmt, env, current_class, current_method)
                finally:
                    self._stmt_level_expr = prev_stmt_expr
                continue
            if isinstance(stmt, ChainedCommand):
                for part in stmt.all_parts:
                    self._analyze_command_stmt(
                        part,
                        env=env,
                        decl_nodes=decl_nodes,
                        current_class=current_class,
                        current_method=current_method,
                        is_top_level=False,
                    )
                continue
            if isinstance(stmt, CommandCall):
                if is_top_level and stmt.command_id in ("M1", "E1"):
                    continue
                self._analyze_command_stmt(
                    stmt,
                    env=env,
                    decl_nodes=decl_nodes,
                    current_class=current_class,
                    current_method=current_method,
                    is_top_level=is_top_level,
                )

    def _record_widening(self, name: str, new_type: str, decl_nodes: dict[str, CommandCall]) -> None:
        decl_call = decl_nodes.get(name)
        if decl_call is None or new_type == _UNKNOWN:
            return
        decl_id = id(decl_call)
        prev = self._decl_final_type.get(decl_id, _UNKNOWN)
        self._decl_final_type[decl_id] = _unify_types(prev, new_type)

    def _analyze_foreach_loop(
        self,
        call: CommandCall,
        *,
        env: dict[str, str],
        decl_nodes: dict[str, CommandCall],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> None:
        args = call.args
        loop_var = _extract_ident(args[0])
        iter_t = self.infer_expr_type(args[1], env, current_class, current_method)
        elem_t = _UNKNOWN
        if iter_t.startswith("List<"):
            raw_elem = _extract_generic_arg(iter_t, "List<") or _UNKNOWN
            elem_t = _UNKNOWN if raw_elem == _UNKNOWN else _unbox_type(raw_elem)
        elif iter_t.startswith("Set<"):
            raw_elem = _extract_generic_arg(iter_t, "Set<") or _UNKNOWN
            elem_t = _UNKNOWN if raw_elem == _UNKNOWN else _unbox_type(raw_elem)
        elif iter_t.startswith("Map<"):
            k_t, _v_t = _split_map_types(iter_t)
            elem_t = _UNKNOWN if k_t == _UNKNOWN else _unbox_type(k_t)
        elif iter_t == "String":
            elem_t = "char"
        elif iter_t.endswith("[]"):
            elem_t = iter_t[:-2]
        child_env = dict(env)
        child_env[loop_var] = elem_t
        child_decls = {k: v for k, v in decl_nodes.items() if k != loop_var}
        self._analyze_stmts(
            call.block or [],
            env=child_env,
            decl_nodes=child_decls,
            current_class=current_class,
            current_method=current_method,
            is_top_level=False,
        )
        inferred_elem = child_env.get(loop_var, _UNKNOWN)
        if inferred_elem != _UNKNOWN and (
            iter_t == _UNKNOWN or iter_t == f"List<{_UNKNOWN}>"
        ):
            self._constrain_target(
                args[1], f"List<{_box_type(inferred_elem)}>", env, current_class, current_method
            )
        self._merge_back_env(env, child_env, exclude={loop_var})

    def _analyze_command_stmt(
        self,
        call: CommandCall,
        *,
        env: dict[str, str],
        decl_nodes: dict[str, CommandCall],
        current_class: str | None,
        current_method: _MethodInfo | None,
        is_top_level: bool,
    ) -> None:
        cid = call.command_id
        args = call.args

        if cid in _CHECKED_IO_COMMANDS:
            self._mark_throws_checked(current_method)
        if cid == "F5":
            self.uses_scanner = True

        # Variablen & Zuweisungen
        if cid in ("B1", "B2", "B3") and len(args) >= 2:
            val_t = self.infer_expr_type(args[1], env, current_class, current_method)
            if isinstance(args[0], AttrAccessExpr):
                self._assign_attr_type(args[0], val_t, env, current_class, current_method)
            else:
                name = _extract_ident(args[0])
                if cid == "B1" and name not in env:
                    decl_nodes[name] = call
                    self._decl_initial_type[id(call)] = val_t
                    widened = _unify_types(self._decl_final_type.get(id(call), _UNKNOWN), val_t)
                    self._decl_final_type[id(call)] = widened
                    env[name] = widened
                elif cid == "B2":
                    env[name] = val_t
                else:
                    prev_t = env.get(name, _UNKNOWN)
                    unified = _unify_types(prev_t, val_t)
                    if is_top_level and prev_t == "int" and unified == "double":
                        self.main_widened_vars[name] = "double"
                    env[name] = unified
                    self._record_widening(name, unified, decl_nodes)
            return

        if cid == "B11" and len(args) >= 3:
            tname = _extract_dotted(args[0])
            name = _extract_ident(args[1])
            self.infer_expr_type(args[2], env, current_class, current_method)
            env[name] = tname
            return

        if cid in ("B4", "B5", "B6", "B7", "B8") and len(args) >= 2:
            rhs_t = self.infer_expr_type(args[1], env, current_class, current_method)
            lhs_t = self.infer_expr_type(args[0], env, current_class, current_method)
            if cid == "B4":
                if lhs_t == "String" or rhs_t == "String":
                    target_t = "String"
                elif lhs_t in _NUMERIC_TYPES or rhs_t in _NUMERIC_TYPES:
                    target_t = _unify_types(lhs_t, rhs_t)
                else:
                    target_t = "int"
            else:
                target_t = _unify_types(lhs_t, rhs_t)
                if target_t not in _NUMERIC_TYPES:
                    target_t = "int"

            # Rückwärts-Propagierung für Parameter/Felder
            self._constrain_target(args[0], target_t, env, current_class, current_method)
            self._constrain_target(args[1], target_t, env, current_class, current_method)
            if isinstance(args[0], (IdentExpr, NLiteral)):
                vname = _extract_ident(args[0])
                if is_top_level and env.get(vname) == "int" and target_t == "double":
                    self.main_widened_vars[vname] = "double"
                self._record_widening(vname, target_t, decl_nodes)
            return

        if cid == "M5" and len(args) >= 3:
            obj_t = self.infer_expr_type(args[0], env, current_class, current_method)
            val_t = self.infer_expr_type(args[2], env, current_class, current_method)
            field_name = _extract_ident(args[1])
            if obj_t in self.classes:
                self.set_field_type(obj_t, field_name, val_t)
            return

        if cid == "E2":
            if current_method is not None and args:
                current_method.has_value_return = True
                ret_t = self.infer_expr_type(args[0], env, current_class, current_method)
                current_method.return_type = _unify_types(current_method.return_type, ret_t)
            return

        if cid == "D1" and len(args) >= 2:
            if len(args) == 2:
                target_t = self.infer_expr_type(args[1], env, current_class, current_method)
                if _is_foreach_target(args[1], target_t):
                    self._analyze_foreach_loop(
                        call,
                        env=env,
                        decl_nodes=decl_nodes,
                        current_class=current_class,
                        current_method=current_method,
                    )
                    return
            loop_var = _extract_ident(args[0])
            for bound in args[1:]:
                self.infer_expr_type(bound, env, current_class, current_method)
                self._constrain_target(bound, "int", env, current_class, current_method)
            reuses_outer = loop_var in env and env[loop_var] in _NUMERIC_TYPES
            child_env = dict(env)
            if not reuses_outer:
                child_env[loop_var] = "int"
            child_decls = dict(decl_nodes) if reuses_outer else {k: v for k, v in decl_nodes.items() if k != loop_var}
            self._analyze_stmts(
                call.block or [],
                env=child_env,
                decl_nodes=child_decls,
                current_class=current_class,
                current_method=current_method,
                is_top_level=False,
            )
            self._merge_back_env(env, child_env, exclude=set() if reuses_outer else {loop_var})
            return

        if cid == "D2" and len(args) >= 2:
            self._analyze_foreach_loop(
                call,
                env=env,
                decl_nodes=decl_nodes,
                current_class=current_class,
                current_method=current_method,
            )
            return

        if cid == "I2":
            child_env = dict(env)
            exc_var: str | None = None
            if len(args) == 1:
                exc_var = _extract_ident(args[0])
                child_env[exc_var] = "Exception"
            elif len(args) == 2:
                exc_var = _extract_ident(args[1])
                child_env[exc_var] = _extract_dotted(args[0])
            child_decls = {k: v for k, v in decl_nodes.items() if k != exc_var}
            self._analyze_stmts(
                call.block or [],
                env=child_env,
                decl_nodes=child_decls,
                current_class=current_class,
                current_method=current_method,
                is_top_level=False,
            )
            self._merge_back_env(env, child_env, exclude={exc_var} if exc_var else set())
            return

        if cid in ("C1", "C2", "D3", "D4") and args:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self._constrain_target(args[0], "boolean", env, current_class, current_method)
        elif cid in ("E3", "E5", "G4", "G6", "G7", "G10", "G13", "F1", "F2", "F3", "F4", "A7", "I4", "J2", "J5"):
            self._analyze_command_args(call, env, current_class, current_method)
        else:
            for arg in args:
                self.infer_expr_type(arg, env, current_class, current_method)

        if call.block:
            child_env = dict(env)
            child_decls = dict(decl_nodes)
            self._analyze_stmts(
                call.block,
                env=child_env,
                decl_nodes=child_decls,
                current_class=current_class,
                current_method=current_method,
                is_top_level=False,
            )
            self._merge_back_env(env, child_env, exclude=set())

    def _merge_back_env(
        self,
        parent_env: dict[str, str],
        child_env: dict[str, str],
        *,
        exclude: set[str],
    ) -> None:
        for k, v in child_env.items():
            if k in parent_env and k not in exclude and v != _UNKNOWN:
                parent_env[k] = _unify_types(parent_env[k], v)

    def _assign_attr_type(
        self,
        attr: AttrAccessExpr,
        val_t: str,
        env: dict[str, str],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> None:
        if isinstance(attr.obj, IdentExpr) and attr.obj.name == "self" and current_class:
            self.set_field_type(current_class, attr.attr, val_t)
        else:
            obj_t = self.infer_expr_type(attr.obj, env, current_class, current_method)
            if obj_t in self.classes:
                self.set_field_type(obj_t, attr.attr, val_t)

    def _constrain_target(
        self,
        expr: ExprNode,
        expected_type: str,
        env: dict[str, str],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> None:
        if expected_type == _UNKNOWN:
            return
        if isinstance(expr, IdentExpr):
            if expr.name in env:
                env[expr.name] = _unify_types(env[expr.name], expected_type)
            if current_method and expr.name in current_method.param_types:
                current_method.param_types[expr.name] = _unify_types(
                    current_method.param_types[expr.name], expected_type
                )
        elif isinstance(expr, AttrAccessExpr):
            if isinstance(expr.obj, IdentExpr) and expr.obj.name == "self" and current_class:
                self.set_field_type(current_class, expr.attr, expected_type)

    def _analyze_command_args(
        self,
        call: CommandCall,
        env: dict[str, str],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> None:
        cid = call.command_id
        args = call.args
        if cid == "E3" and args:
            fn_name = _extract_ident(args[0])
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in args[1:]
            ]
            self._propagate_call_types(fn_name, arg_types, current_class, current_method)
            return
        if cid == "E5" and len(args) >= 2:
            obj_t = self.infer_expr_type(args[0], env, current_class, current_method)
            m_name = _extract_ident(args[1])
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in args[2:]
            ]
            self._propagate_method_call_types(obj_t, m_name, arg_types, current_method)
            return
        if cid == "G4" and len(args) >= 2:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            item_t = self.infer_expr_type(args[1], env, current_class, current_method)
            inner = _UNKNOWN if item_t == _UNKNOWN else _box_type(item_t)
            if col_t.startswith("Set<"):
                self._constrain_target(args[0], f"Set<{inner}>", env, current_class, current_method)
            else:
                self._constrain_target(args[0], f"List<{inner}>", env, current_class, current_method)
            return
        if cid == "G10" and args:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            if col_t == _UNKNOWN:
                self._constrain_target(args[0], f"List<{_UNKNOWN}>", env, current_class, current_method)
            return
        if cid == "G13" and len(args) >= 3:
            self.infer_expr_type(args[0], env, current_class, current_method)
            k_t = self.infer_expr_type(args[1], env, current_class, current_method)
            v_t = self.infer_expr_type(args[2], env, current_class, current_method)
            kb = _UNKNOWN if k_t == _UNKNOWN else _box_type(k_t)
            vb = _UNKNOWN if v_t == _UNKNOWN else _box_type(v_t)
            self._constrain_target(args[0], f"Map<{kb}, {vb}>", env, current_class, current_method)
            return
        for a in args:
            self.infer_expr_type(a, env, current_class, current_method)

    def _propagate_call_types(
        self,
        fn_name: str,
        arg_types: list[str],
        current_class: str | None,
        caller_method: _MethodInfo | None,
    ) -> _MethodInfo | None:
        m_info: _MethodInfo | None = None
        if current_class is not None:
            m_info = self.lookup_method(current_class, fn_name)
        if m_info is None:
            m_info = self.top_methods.get(fn_name)
        if m_info is None:
            return None
        for param_name, arg_t in zip(m_info.params, arg_types, strict=False):
            if arg_t != _UNKNOWN:
                m_info.param_types[param_name] = _unify_types(
                    m_info.param_types[param_name], arg_t
                )
        if m_info.throws_checked:
            self._mark_throws_checked(caller_method)
        return m_info

    def _propagate_method_call_types(
        self,
        obj_type: str,
        method_name: str,
        arg_types: list[str],
        caller_method: _MethodInfo | None,
    ) -> _MethodInfo | None:
        m_info: _MethodInfo | None = None
        if obj_type in self.classes:
            m_info = self.lookup_method(obj_type, method_name)
        elif obj_type == _UNKNOWN:
            # Eindeutigen Methodennamen über Klassen auflösen, falls genau eine Klasse ihn definiert
            matches = [
                c.methods[method_name]
                for c in self.classes.values()
                if method_name in c.methods
            ]
            if len(matches) == 1:
                m_info = matches[0]
        if m_info is None:
            return None
        for param_name, arg_t in zip(m_info.params, arg_types, strict=False):
            if arg_t != _UNKNOWN:
                m_info.param_types[param_name] = _unify_types(
                    m_info.param_types[param_name], arg_t
                )
        if m_info.throws_checked:
            self._mark_throws_checked(caller_method)
        return m_info

    def _propagate_ctor_types(
        self,
        cls_name: str,
        arg_types: list[str],
    ) -> None:
        c_info = self.classes.get(cls_name)
        if c_info is None:
            return
        for field_name, arg_t in zip(c_info.ctor_params, arg_types, strict=False):
            if arg_t != _UNKNOWN:
                self.set_field_type(cls_name, field_name, arg_t)

    def infer_expr_type(
        self,
        expr: ExprNode,
        env: dict[str, str],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> str:
        """Inferiert den Java-Typ eines Ausdrucksknotens."""
        if isinstance(expr, NumberLiteral):
            return "double" if isinstance(expr.value, float) else "int"
        if isinstance(expr, BoolLiteral):
            return "boolean"
        if isinstance(expr, NoneLiteral):
            return _NULL_TYPE
        if isinstance(expr, NLiteral):
            segments = split_n_interpolation(expr.value)
            if segments is not None:
                for seg in segments:
                    if seg.is_expr:
                        tokens, _ = tokenize(seg.text)
                        inner_expr, _ = parse_expression(tokens, mode="java")
                        if inner_expr is not None:
                            self.infer_expr_type(inner_expr, env, current_class, current_method)
            return "String"
        if isinstance(expr, IdentExpr):
            if expr.name == "self" and current_class:
                return current_class
            return env.get(expr.name, _UNKNOWN)
        if isinstance(expr, AttrAccessExpr):
            if isinstance(expr.obj, IdentExpr) and expr.obj.name == "self" and current_class:
                return self.lookup_field_type(current_class, expr.attr)
            obj_t = self.infer_expr_type(expr.obj, env, current_class, current_method)
            if obj_t in self.classes:
                return self.lookup_field_type(obj_t, expr.attr)
            return _UNKNOWN
        if isinstance(expr, UnaryOpExpr):
            op_t = self.infer_expr_type(expr.operand, env, current_class, current_method)
            if expr.op == "not":
                self._constrain_target(expr.operand, "boolean", env, current_class, current_method)
                return "boolean"
            if expr.op in ("-", "+"):
                if op_t == _UNKNOWN:
                    self._constrain_target(expr.operand, "int", env, current_class, current_method)
                    return "int"
                return op_t
            return op_t
        if isinstance(expr, BinaryOpExpr):
            lt = self.infer_expr_type(expr.left, env, current_class, current_method)
            rt = self.infer_expr_type(expr.right, env, current_class, current_method)
            op = expr.op
            if op in ("and", "or"):
                self._constrain_target(expr.left, "boolean", env, current_class, current_method)
                self._constrain_target(expr.right, "boolean", env, current_class, current_method)
                return "boolean"
            if op in ("==", "!=", "is", "is not", "in", "not in"):
                return "boolean"
            if op in ("<", "<=", ">", ">="):
                num_t = _unify_types(lt, rt)
                if num_t not in _NUMERIC_TYPES:
                    num_t = "int"
                self._constrain_target(expr.left, num_t, env, current_class, current_method)
                self._constrain_target(expr.right, num_t, env, current_class, current_method)
                return "boolean"
            if op == "**":
                self._constrain_target(expr.left, "double", env, current_class, current_method)
                self._constrain_target(expr.right, "double", env, current_class, current_method)
                return "double"
            if op == "+":
                if lt == "String" or rt == "String":
                    return "String"
                num_t = _unify_types(lt, rt)
                if num_t not in _NUMERIC_TYPES:
                    num_t = "int"
                self._constrain_target(expr.left, num_t, env, current_class, current_method)
                self._constrain_target(expr.right, num_t, env, current_class, current_method)
                return num_t
            if op in ("-", "*", "/", "//", "%"):
                num_t = _unify_types(lt, rt)
                if num_t not in _NUMERIC_TYPES:
                    num_t = "int"
                self._constrain_target(expr.left, num_t, env, current_class, current_method)
                self._constrain_target(expr.right, num_t, env, current_class, current_method)
                return num_t
            return _unify_types(lt, rt)
        if isinstance(expr, CallExpr):
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in expr.args
            ]
            is_value_ctx = expr is not self._stmt_level_expr
            if isinstance(expr.callee, IdentExpr):
                callee_name = expr.callee.name
                if callee_name in self.classes:
                    self._propagate_ctor_types(callee_name, arg_types)
                    return callee_name
                m_info = self._propagate_call_types(
                    callee_name, arg_types, current_class, current_method
                )
                if m_info is not None:
                    if is_value_ctx:
                        m_info.used_as_value = True
                    return m_info.return_type
                return _UNKNOWN
            if isinstance(expr.callee, AttrAccessExpr):
                obj_t = self.infer_expr_type(expr.callee.obj, env, current_class, current_method)
                m_name = expr.callee.attr
                m_info = self._propagate_method_call_types(obj_t, m_name, arg_types, current_method)
                if m_info is not None:
                    if is_value_ctx:
                        m_info.used_as_value = True
                    return m_info.return_type
                if m_name in ("getMessage", "toString", "toUpperCase", "toLowerCase", "trim"):
                    return "String"
                if m_name in ("length", "size", "hashCode"):
                    return "int"
                if m_name in ("isEmpty", "equals", "contains", "startsWith", "endsWith"):
                    return "boolean"
                return _UNKNOWN
            self.infer_expr_type(expr.callee, env, current_class, current_method)
            return _UNKNOWN
        if isinstance(expr, SliceExpr):
            target_t = self.infer_expr_type(expr.target, env, current_class, current_method)
            for bound in (expr.start, expr.stop, expr.step):
                if bound is not None and not isinstance(bound, NoneLiteral):
                    self.infer_expr_type(bound, env, current_class, current_method)
                    self._constrain_target(bound, "int", env, current_class, current_method)
            if target_t == "String" or isinstance(expr.target, NLiteral):
                return "String"
            if target_t.startswith("List<"):
                return target_t
            return target_t
        if isinstance(expr, RangeExpr):
            self.infer_expr_type(expr.start, env, current_class, current_method)
            self._constrain_target(expr.start, "int", env, current_class, current_method)
            self.infer_expr_type(expr.stop, env, current_class, current_method)
            self._constrain_target(expr.stop, "int", env, current_class, current_method)
            if expr.step is not None:
                self.infer_expr_type(expr.step, env, current_class, current_method)
                self._constrain_target(expr.step, "int", env, current_class, current_method)
            return "List<Integer>"
        if isinstance(expr, CommandCall):
            return self._infer_command_expr_type(expr, env, current_class, current_method)
        return _UNKNOWN

    def _infer_command_expr_type(
        self,
        call: CommandCall,
        env: dict[str, str],
        current_class: str | None,
        current_method: _MethodInfo | None,
    ) -> str:
        cid = call.command_id
        args = call.args

        if cid in _CHECKED_IO_COMMANDS:
            self._mark_throws_checked(current_method)
        if cid == "F5":
            self.uses_scanner = True

        if cid == "A8":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "String"
        if cid == "B9" and len(args) >= 2:
            self.infer_expr_type(args[0], env, current_class, current_method)
            return _extract_dotted(args[1])
        if cid == "B10" and len(args) >= 2:
            t1 = self.infer_expr_type(args[0], env, current_class, current_method)
            t2 = self.infer_expr_type(args[1], env, current_class, current_method)
            return _unify_types(t1, t2)
        if cid == "C4" and len(args) >= 3:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self._constrain_target(args[0], "boolean", env, current_class, current_method)
            t1 = self.infer_expr_type(args[1], env, current_class, current_method)
            t2 = self.infer_expr_type(args[2], env, current_class, current_method)
            return _unify_types(t1, t2)
        if cid == "E3" and args:
            fn_name = _extract_ident(args[0])
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in args[1:]
            ]
            m_info = self._propagate_call_types(fn_name, arg_types, current_class, current_method)
            if m_info is not None:
                m_info.used_as_value = True
            return m_info.return_type if m_info is not None else _UNKNOWN
        if cid == "E4" and len(args) >= 2:
            p = _extract_ident(args[0])
            lam_env = dict(env)
            lam_env[p] = _UNKNOWN
            ret_t = self.infer_expr_type(args[1], lam_env, current_class, current_method)
            p_t = lam_env[p]
            return f"Function<{_box_type(p_t)}, {_box_type(ret_t)}>"
        if cid == "E6" and len(args) >= 3:
            p1 = _extract_ident(args[0])
            p2 = _extract_ident(args[1])
            lam_env = dict(env)
            lam_env[p1] = _UNKNOWN
            lam_env[p2] = _UNKNOWN
            ret_t = self.infer_expr_type(args[2], lam_env, current_class, current_method)
            return f"BiFunction<{_box_type(lam_env[p1])}, {_box_type(lam_env[p2])}, {_box_type(ret_t)}>"
        if cid == "E5" and len(args) >= 2:
            obj_t = self.infer_expr_type(args[0], env, current_class, current_method)
            m_name = _extract_ident(args[1])
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in args[2:]
            ]
            m_info = self._propagate_method_call_types(obj_t, m_name, arg_types, current_method)
            if m_info is not None:
                m_info.used_as_value = True
                return m_info.return_type
            if m_name in ("toUpperCase", "toLowerCase", "trim", "toString", "getMessage"):
                return "String"
            return _UNKNOWN
        if cid == "F5":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "String"
        if cid == "G1":
            if not args:
                return "List<Object>"
            elem_t = _UNKNOWN
            for a in args:
                elem_t = _unify_types(elem_t, self.infer_expr_type(a, env, current_class, current_method))
            return f"List<{_box_type(elem_t)}>"
        if cid == "G2":
            if not args:
                return "Map<Object, Object>"
            k_t = _UNKNOWN
            v_t = _UNKNOWN
            for i in range(0, len(args) - 1, 2):
                k_t = _unify_types(k_t, self.infer_expr_type(args[i], env, current_class, current_method))
                v_t = _unify_types(v_t, self.infer_expr_type(args[i + 1], env, current_class, current_method))
            return f"Map<{_box_type(k_t)}, {_box_type(v_t)}>"
        if cid == "G3":
            if not args:
                return "Set<Object>"
            elem_t = _UNKNOWN
            for a in args:
                elem_t = _unify_types(elem_t, self.infer_expr_type(a, env, current_class, current_method))
            return f"Set<{_box_type(elem_t)}>"
        if cid == "G5" and len(args) >= 2:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            self.infer_expr_type(args[1], env, current_class, current_method)
            if col_t.startswith("List<"):
                return _unbox_type(_extract_generic_arg(col_t, "List<") or "Object")
            if col_t.startswith("Map<"):
                _kt, vt = _split_map_types(col_t)
                return _unbox_type(vt)
            return _UNKNOWN
        if cid == "G7" and len(args) >= 2:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self.infer_expr_type(args[1], env, current_class, current_method)
            return "Object"
        if cid == "G8" and args:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            if col_t == _UNKNOWN:
                self._constrain_target(args[0], f"List<{_UNKNOWN}>", env, current_class, current_method)
            return "int"
        if cid == "G9" and len(args) >= 2:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self.infer_expr_type(args[1], env, current_class, current_method)
            return "boolean"
        if cid == "G11" and len(args) >= 2:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            elem_t = _unbox_type(_extract_generic_arg(col_t, "List<") or _extract_generic_arg(col_t, "Set<") or "Object")
            if isinstance(args[1], CommandCall) and args[1].command_id == "E4" and len(args[1].args) >= 2:
                p = _extract_ident(args[1].args[0])
                lam_env = dict(env)
                lam_env[p] = elem_t
                res_t = self.infer_expr_type(args[1].args[1], lam_env, current_class, current_method)
                return f"List<{_box_type(res_t)}>"
            self.infer_expr_type(args[1], env, current_class, current_method)
            return "List<Object>"
        if cid == "G12" and len(args) >= 2:
            col_t = self.infer_expr_type(args[0], env, current_class, current_method)
            elem_t = _unbox_type(_extract_generic_arg(col_t, "List<") or _extract_generic_arg(col_t, "Set<") or "Object")
            if isinstance(args[1], CommandCall) and args[1].command_id == "E4" and len(args[1].args) >= 2:
                p = _extract_ident(args[1].args[0])
                lam_env = dict(env)
                lam_env[p] = elem_t
                self.infer_expr_type(args[1].args[1], lam_env, current_class, current_method)
            else:
                self.infer_expr_type(args[1], env, current_class, current_method)
            return f"List<{_box_type(elem_t)}>"
        if cid == "G14" and args:
            map_t = self.infer_expr_type(args[0], env, current_class, current_method)
            kt, _vt = _split_map_types(map_t)
            return f"List<{kt}>"
        if cid == "G15" and args:
            map_t = self.infer_expr_type(args[0], env, current_class, current_method)
            _kt, vt = _split_map_types(map_t)
            return f"List<{vt}>"
        if cid == "H1" and args:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self._constrain_target(args[0], "String", env, current_class, current_method)
            return "int"
        if cid in ("H2", "H3", "H4", "H6", "H7", "H11", "H12"):
            for i, a in enumerate(args):
                self.infer_expr_type(a, env, current_class, current_method)
                if i == 0:
                    self._constrain_target(a, "String", env, current_class, current_method)
            return "String"
        if cid == "H5" and len(args) >= 2:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self.infer_expr_type(args[1], env, current_class, current_method)
            self._constrain_target(args[0], "String", env, current_class, current_method)
            return "List<String>"
        if cid in ("H8", "H9", "H10") and len(args) >= 2:
            self.infer_expr_type(args[0], env, current_class, current_method)
            self.infer_expr_type(args[1], env, current_class, current_method)
            self._constrain_target(args[0], "String", env, current_class, current_method)
            return "boolean"
        if cid == "J1":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "String"
        if cid == "J3":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "boolean"
        if cid == "J4":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "List<String>"
        if cid == "K1" and args:
            t = self.infer_expr_type(args[0], env, current_class, current_method)
            return t if t in _NUMERIC_TYPES else "int"
        if cid == "K2" and args:
            self.infer_expr_type(args[0], env, current_class, current_method)
            return "long"
        if cid in ("K3", "K4", "K5", "K6", "K9", "K10"):
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "double"
        if cid in ("K7", "K8") and len(args) >= 2:
            t1 = self.infer_expr_type(args[0], env, current_class, current_method)
            t2 = self.infer_expr_type(args[1], env, current_class, current_method)
            u = _unify_types(t1, t2)
            return u if u in _NUMERIC_TYPES else "int"
        if cid == "L1":
            return "LocalDate"
        if cid == "L2":
            return "LocalTime"
        if cid == "L3":
            return "LocalDateTime"
        if cid == "L4":
            return "Instant"
        if cid in ("L5", "L6"):
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "String"
        if cid == "L7":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "int"
        if cid == "L8":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "double"
        if cid == "L9":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "boolean"
        if cid == "M2" and args:
            cls_name = _extract_ident(args[0])
            arg_types = [
                self.infer_expr_type(a, env, current_class, current_method)
                for a in args[1:]
            ]
            self._propagate_ctor_types(cls_name, arg_types)
            return cls_name
        if cid == "M3" and args:
            first_ident = _extract_ident(args[0]) if isinstance(args[0], (IdentExpr, NLiteral)) else None
            if first_ident == "super":
                if current_class and current_class in self.classes and len(args) >= 2:
                    base = self.classes[current_class].base
                    m_name = _extract_ident(args[1])
                    arg_types = [
                        self.infer_expr_type(a, env, current_class, current_method)
                        for a in args[2:]
                    ]
                    if base:
                        m_info = self._propagate_method_call_types(base, m_name, arg_types, current_method)
                        if m_info is not None:
                            return m_info.return_type
                return _UNKNOWN
            obj_t = self.infer_expr_type(args[0], env, current_class, current_method)
            if len(args) >= 2 and obj_t in self.classes:
                return self.lookup_field_type(obj_t, _extract_ident(args[1]))
            return _UNKNOWN
        if cid == "M4":
            for a in args:
                self.infer_expr_type(a, env, current_class, current_method)
            return "boolean"
        for a in args:
            self.infer_expr_type(a, env, current_class, current_method)
        return _UNKNOWN

    def _finalize_type(self, java_type: str) -> str:
        if java_type in (_UNKNOWN, _NULL_TYPE):
            return "Object"
        if java_type.startswith("List<"):
            inner = java_type[5:-1]
            return f"List<{_box_type(self._finalize_type(inner))}>"
        if java_type.startswith("Set<"):
            inner = java_type[4:-1]
            return f"Set<{_box_type(self._finalize_type(inner))}>"
        if java_type.startswith("Map<"):
            kt, vt = _split_map_types(java_type)
            return f"Map<{_box_type(self._finalize_type(kt))}, {_box_type(self._finalize_type(vt))}>"
        return java_type

    def _finalize_types(self) -> None:
        """Löst verbleibende UNKNOWN-Typen deterministisch auf konkrete Java-Typen auf."""
        for c_info in self.classes.values():
            for f, t in list(c_info.field_types.items()):
                c_info.field_types[f] = self._finalize_type(t)
            for m_info in c_info.methods.values():
                self._finalize_method(m_info)
        for m_info in self.top_methods.values():
            self._finalize_method(m_info)

    def _finalize_method(self, m_info: _MethodInfo) -> None:
        for p, t in list(m_info.param_types.items()):
            m_info.param_types[p] = self._finalize_type(t)
        if not m_info.has_value_return:
            m_info.return_type = "Object" if m_info.used_as_value else "void"
        else:
            m_info.return_type = self._finalize_type(m_info.return_type)


class JavaTranspiler:
    """Deterministischer AST-zu-Java-Transpiler (Java 17 / Java 21, ohne Preview-Features)."""

    def __init__(self, registry: JavaCommandRegistry | None = None) -> None:
        self._registry = registry if registry is not None else get_default_java_registry()
        self._analyzer = _JavaTypeAnalyzer()
        self._package_line: str | None = None
        self._imports: set[str] = set()
        self._static_imports: set[str] = set()
        self._class_names: set[str] = set()
        self._fn_scopes: list[list[set[str]]] = [[set()]]
        self._type_scopes: list[dict[str, str]] = [{}]
        self._var_renames: list[list[dict[str, str]]] = [[{}]]
        self._current_class: str | None = None
        self._current_method: _MethodInfo | None = None
        self._uses_slice_list: bool = False
        self._uses_slice_str: bool = False
        self._uses_range_step: bool = False

    def transpile(self, program: Program) -> str:
        """Übersetzt ein Program-AST deterministisch in kompilierbaren Java-Quelltext."""
        self._analyzer = _JavaTypeAnalyzer()
        self._package_line = None
        self._imports = set()
        self._static_imports = set()
        self._class_names = set()
        self._fn_scopes = [[set()]]
        self._type_scopes = [{}]
        self._var_renames = [[{}]]
        self._current_class = None
        self._current_method = None
        self._uses_slice_list = False
        self._uses_slice_str = False
        self._uses_range_step = False

        self._analyzer.analyze(program)
        self._class_names = set(self._analyzer.classes.keys())

        class_stmts: list[CommandCall] = []
        method_stmts: list[CommandCall] = []
        main_stmts: list[StmtNode] = []

        for stmt in program.statements:
            if isinstance(stmt, CommandCall) and stmt.command_id == "A1" and stmt.args:
                pkg = _extract_dotted(stmt.args[0])
                self._package_line = f"package {pkg};"
                continue
            if isinstance(stmt, CommandCall) and stmt.command_id == "A2" and stmt.args:
                target = _extract_dotted(stmt.args[0])
                self._imports.add(f"import {target};")
                continue
            if isinstance(stmt, CommandCall) and stmt.command_id == "A3" and stmt.args:
                target = _extract_dotted(stmt.args[0])
                self._static_imports.add(f"import static {target};")
                continue
            if isinstance(stmt, CommandCall) and stmt.command_id == "M1":
                class_stmts.append(stmt)
                continue
            if isinstance(stmt, CommandCall) and stmt.command_id == "E1":
                method_stmts.append(stmt)
                continue
            main_stmts.append(stmt)

        # Member-Abschnitte in public class Main generieren
        member_blocks: list[list[str]] = []

        if self._analyzer.uses_scanner:
            self._add_import("import java.util.Scanner;")
            member_blocks.append(
                [
                    f"{_INDENT}private static final Scanner _SCANNER = new Scanner(System.in);",
                    "",
                    f"{_INDENT}private static String _readLine(String prompt) {{",
                    f"{_INDENT * 2}if (prompt != null && !prompt.isEmpty()) {{",
                    f"{_INDENT * 3}System.out.print(prompt);",
                    f"{_INDENT * 2}}}",
                    f'{_INDENT * 2}return _SCANNER.hasNextLine() ? _SCANNER.nextLine() : "";',
                    f"{_INDENT}}}",
                ]
            )

        for cls_call in class_stmts:
            member_blocks.append(self._emit_class(cls_call, indent=1))

        for fn_call in method_stmts:
            member_blocks.append(self._emit_method(fn_call, indent=1, in_class=False))

        # main-Methode generieren
        self._fn_scopes = [[set()]]
        self._type_scopes = [{}]
        self._var_renames = [[{}]]
        self._current_class = None
        self._current_method = None
        throws_clause = " throws Exception" if self._analyzer.main_throws_checked else ""
        main_lines = [f"{_INDENT}public static void main(String[] args){throws_clause} {{"]
        for stmt in main_stmts:
            main_lines.extend(self._emit_stmt(stmt, indent=2, in_class=False, is_main=True))
        main_lines.append(f"{_INDENT}}}")

        # Bedarfsweise kompakte Hilfsmethoden (Slice / Range mit Step) nur einfügen, wenn genutzt
        for helper_block in self._build_runtime_helpers():
            member_blocks.append(helper_block)

        member_blocks.append(main_lines)

        # Datei zusammenbauen: package -> sortierte imports -> public class Main
        out: list[str] = []
        if self._package_line is not None:
            out.append(self._package_line)
            out.append("")

        sorted_imports = sorted(self._imports) + sorted(self._static_imports)
        if sorted_imports:
            out.extend(sorted_imports)
            out.append("")

        out.append("public class Main {")
        for idx, block in enumerate(member_blocks):
            if idx > 0:
                out.append("")
            out.extend(block)
        out.append("}")

        return "\n".join(out).rstrip() + "\n"

    def _build_runtime_helpers(self) -> list[list[str]]:
        helpers: list[list[str]] = []
        if self._uses_slice_list:
            self._add_import("import java.util.ArrayList;")
            self._add_import("import java.util.List;")
            helpers.append(
                [
                    f"{_INDENT}private static <T> ArrayList<T> _sliceList(List<T> list, Integer start, Integer stop, int step) {{",
                    f"{_INDENT * 2}int n = list.size();",
                    f"{_INDENT * 2}var res = new ArrayList<T>();",
                    f"{_INDENT * 2}if (step > 0) {{",
                    f"{_INDENT * 3}int s = start == null ? 0 : (start < 0 ? Math.max(0, n + start) : Math.min(n, start));",
                    f"{_INDENT * 3}int e = stop == null ? n : (stop < 0 ? Math.max(0, n + stop) : Math.min(n, stop));",
                    f"{_INDENT * 3}for (int i = s; i < e; i += step) res.add(list.get(i));",
                    f"{_INDENT * 2}}} else if (step < 0) {{",
                    f"{_INDENT * 3}int s = start == null ? n - 1 : (start < 0 ? Math.max(-1, n + start) : Math.min(n - 1, start));",
                    f"{_INDENT * 3}int e = stop == null ? -1 : (stop < 0 ? Math.max(-1, n + stop) : Math.min(n - 1, stop));",
                    f"{_INDENT * 3}for (int i = s; i > e; i += step) res.add(list.get(i));",
                    f"{_INDENT * 2}}}",
                    f"{_INDENT * 2}return res;",
                    f"{_INDENT}}}",
                ]
            )
        if self._uses_slice_str:
            helpers.append(
                [
                    f"{_INDENT}private static String _sliceStr(String str, Integer start, Integer stop, int step) {{",
                    f"{_INDENT * 2}int n = str.length();",
                    f"{_INDENT * 2}var sb = new StringBuilder();",
                    f"{_INDENT * 2}if (step > 0) {{",
                    f"{_INDENT * 3}int s = start == null ? 0 : (start < 0 ? Math.max(0, n + start) : Math.min(n, start));",
                    f"{_INDENT * 3}int e = stop == null ? n : (stop < 0 ? Math.max(0, n + stop) : Math.min(n, stop));",
                    f"{_INDENT * 3}for (int i = s; i < e; i += step) sb.append(str.charAt(i));",
                    f"{_INDENT * 2}}} else if (step < 0) {{",
                    f"{_INDENT * 3}int s = start == null ? n - 1 : (start < 0 ? Math.max(-1, n + start) : Math.min(n - 1, start));",
                    f"{_INDENT * 3}int e = stop == null ? -1 : (stop < 0 ? Math.max(-1, n + stop) : Math.min(n - 1, stop));",
                    f"{_INDENT * 3}for (int i = s; i > e; i += step) sb.append(str.charAt(i));",
                    f"{_INDENT * 2}}}",
                    f"{_INDENT * 2}return sb.toString();",
                    f"{_INDENT}}}",
                ]
            )
        if self._uses_range_step:
            self._add_import("import java.util.ArrayList;")
            helpers.append(
                [
                    f"{_INDENT}private static ArrayList<Integer> _range(int start, int stop, int step) {{",
                    f"{_INDENT * 2}var res = new ArrayList<Integer>();",
                    f"{_INDENT * 2}if (step > 0) {{",
                    f"{_INDENT * 3}for (int i = start; i < stop; i += step) res.add(i);",
                    f"{_INDENT * 2}}} else if (step < 0) {{",
                    f"{_INDENT * 3}for (int i = start; i > stop; i += step) res.add(i);",
                    f"{_INDENT * 2}}}",
                    f"{_INDENT * 2}return res;",
                    f"{_INDENT}}}",
                ]
            )
        return helpers

    # -------------------------------------------------------------------------
    # Scope- und Import-Hilfsmethoden
    # -------------------------------------------------------------------------

    def _add_import(self, import_line: str) -> None:
        if import_line.startswith("import static "):
            self._static_imports.add(import_line)
        else:
            self._imports.add(import_line)

    def _is_declared(self, name: str) -> bool:
        return any(name in block_scope for block_scope in self._fn_scopes[-1])

    def _declare(self, name: str, java_type: str = _UNKNOWN) -> None:
        self._fn_scopes[-1][-1].add(name)
        if java_type != _UNKNOWN:
            self._type_scopes[-1][name] = java_type

    def _resolve_var_name(self, name: str) -> str:
        for rename_map in reversed(self._var_renames[-1]):
            if name in rename_map:
                return rename_map[name]
        return name

    def _alloc_loop_var(self, base_name: str) -> str:
        candidate = f"_{base_name}_loop"
        counter = 1
        while self._is_declared(candidate):
            counter += 1
            candidate = f"_{base_name}_loop{counter}"
        return candidate

    def _push_block_scope(
        self,
        initial: dict[str, str] | None = None,
        *,
        renames: dict[str, str] | None = None,
    ) -> None:
        names = set(initial.keys()) if initial else set()
        self._fn_scopes[-1].append(names)
        self._var_renames[-1].append(dict(renames) if renames else {})
        if initial:
            for k, v in initial.items():
                if v != _UNKNOWN:
                    self._type_scopes[-1][k] = v

    def _pop_block_scope(self) -> None:
        self._fn_scopes[-1].pop()
        self._var_renames[-1].pop()

    def _push_fn_scope(self, param_types: dict[str, str]) -> None:
        self._fn_scopes.append([set(param_types.keys())])
        self._type_scopes.append(dict(param_types))
        self._var_renames.append([{}])

    def _pop_fn_scope(self) -> None:
        self._fn_scopes.pop()
        self._type_scopes.pop()
        self._var_renames.pop()

    def _expr_type(self, expr: ExprNode) -> str:
        return self._analyzer.infer_expr_type(
            expr,
            self._type_scopes[-1],
            self._current_class,
            self._current_method,
        )

    # -------------------------------------------------------------------------
    # Klassen- und Methoden-Emission
    # -------------------------------------------------------------------------

    def _ensure_type_imports(self, java_type: str) -> None:
        """Fügt benötigte Standard-Imports für inferierte Typen in Signaturen/Feldern hinzu."""
        if java_type.startswith("List<") or java_type == "List":
            self._add_import("import java.util.List;")
        elif java_type.startswith("Map<") or java_type == "Map":
            self._add_import("import java.util.Map;")
        elif java_type.startswith("Set<") or java_type == "Set":
            self._add_import("import java.util.Set;")
        elif java_type.startswith("Function<"):
            self._add_import("import java.util.function.Function;")
        elif java_type.startswith("BiFunction<"):
            self._add_import("import java.util.function.BiFunction;")
        elif java_type == "LocalDate":
            self._add_import("import java.time.LocalDate;")
        elif java_type == "LocalTime":
            self._add_import("import java.time.LocalTime;")
        elif java_type == "LocalDateTime":
            self._add_import("import java.time.LocalDateTime;")
        elif java_type == "Instant":
            self._add_import("import java.time.Instant;")

    def _emit_class(self, call: CommandCall, *, indent: int) -> list[str]:
        pad = _INDENT * indent
        cls_name = _extract_ident(call.args[0])
        c_info = self._analyzer.classes[cls_name]
        extends_part = f" extends {c_info.base}" if c_info.base else ""
        lines = [f"{pad}static class {cls_name}{extends_part} {{"]

        inner_pad = _INDENT * (indent + 1)
        body_pad = _INDENT * (indent + 2)

        # Felder (nur eigene Felder, geerbte Felder kommen aus der Basisklasse)
        for field_name in c_info.own_fields:
            f_type = c_info.field_types.get(field_name, "Object")
            self._ensure_type_imports(f_type)
            lines.append(f"{inner_pad}{f_type} {field_name};")

        # Optionaler geschützter No-Arg-Konstruktor für Subklassen ohne super(args)
        if c_info.needs_noarg_ctor and c_info.ctor_params:
            if c_info.own_fields:
                lines.append("")
            lines.append(f"{inner_pad}protected {cls_name}() {{")
            lines.append(f"{inner_pad}}}")

        # Auto-Konstruktor
        if c_info.ctor_params:
            if c_info.own_fields or c_info.needs_noarg_ctor:
                lines.append("")
            ctor_sig_parts: list[str] = []
            for p_name in c_info.ctor_params:
                p_type = self._analyzer.lookup_field_type(cls_name, p_name)
                if p_type in (_UNKNOWN, _NULL_TYPE):
                    p_type = "Object"
                self._ensure_type_imports(p_type)
                ctor_sig_parts.append(f"{p_type} {p_name}")
            lines.append(f"{inner_pad}{cls_name}({', '.join(ctor_sig_parts)}) {{")
            if c_info.super_args:
                lines.append(f"{body_pad}super({', '.join(c_info.super_args)});")
            for f_name in c_info.own_fields:
                lines.append(f"{body_pad}this.{f_name} = {f_name};")
            lines.append(f"{inner_pad}}}")

        prev_class = self._current_class
        self._current_class = cls_name
        has_members_before = bool(c_info.own_fields or c_info.ctor_params or c_info.needs_noarg_ctor)
        for stmt in call.block or []:
            if isinstance(stmt, CommandCall) and stmt.command_id == "E1":
                if has_members_before:
                    lines.append("")
                lines.extend(self._emit_method(stmt, indent=indent + 1, in_class=True))
                has_members_before = True
            elif isinstance(stmt, CommentNode):
                lines.extend(self._emit_stmt(stmt, indent=indent + 1, in_class=True, is_main=False))
            elif isinstance(stmt, CommandCall) and stmt.command_id == "A4":
                lines.append(f"{inner_pad}/* pass */")
                has_members_before = True
            else:
                lines.extend(self._emit_stmt(stmt, indent=indent + 1, in_class=True, is_main=False))
                has_members_before = True
        self._current_class = prev_class

        lines.append(f"{pad}}}")
        return lines

    def _emit_method(
        self,
        call: CommandCall,
        *,
        indent: int,
        in_class: bool,
    ) -> list[str]:
        pad = _INDENT * indent
        fn_name = _extract_ident(call.args[0])
        if in_class and self._current_class is not None:
            m_info = self._analyzer.classes[self._current_class].methods[fn_name]
            modifiers = "public"
        else:
            m_info = self._analyzer.top_methods[fn_name]
            modifiers = "static"

        ret_type = m_info.return_type
        self._ensure_type_imports(ret_type)
        param_strs: list[str] = []
        for p in m_info.params:
            p_type = m_info.param_types.get(p, "Object")
            self._ensure_type_imports(p_type)
            param_strs.append(f"{p_type} {p}")
        throws_part = " throws Exception" if m_info.throws_checked else ""
        header = f"{pad}{modifiers} {ret_type} {fn_name}({', '.join(param_strs)}){throws_part} {{"

        prev_method = self._current_method
        self._current_method = m_info
        self._push_fn_scope(m_info.param_types)
        lines = [header]
        for stmt in call.block or []:
            lines.extend(self._emit_stmt(stmt, indent=indent + 1, in_class=False, is_main=False))
        if ret_type != "void" and not m_info.has_value_return:
            body = [s for s in (call.block or []) if not isinstance(s, CommentNode)]
            last = body[-1] if body else None
            ends_terminal = isinstance(last, CommandCall) and last.command_id in ("E2", "I4")
            if not ends_terminal:
                lines.append(f"{pad}{_INDENT}return null;")
        self._pop_fn_scope()
        self._current_method = prev_method

        lines.append(f"{pad}}}")
        return lines

    # -------------------------------------------------------------------------
    # Statement-Emission
    # -------------------------------------------------------------------------

    def _emit_stmt(
        self,
        stmt: StmtNode,
        *,
        indent: int,
        in_class: bool,
        is_main: bool,
    ) -> list[str]:
        pad = _INDENT * indent
        if isinstance(stmt, CommentNode):
            text = stmt.text.lstrip("#").strip()
            return [f"{pad}// {text}" if text else f"{pad}//"]

        if isinstance(stmt, CallExpr):
            return [f"{pad}{self._emit_expr(stmt)};"]

        if isinstance(stmt, ChainedCommand):
            return self._emit_chain(stmt, indent=indent, is_main=is_main)

        if isinstance(stmt, CommandCall):
            return self._emit_command_stmt(stmt, indent=indent, in_class=in_class, is_main=is_main)

        raise ValueError(f"Unbekannter Statement-Knoten: {type(stmt).__name__}")

    def _emit_block(
        self,
        block: list[StmtNode] | None,
        *,
        indent: int,
        is_main: bool = False,
    ) -> list[str]:
        if not block:
            return []
        lines: list[str] = []
        for stmt in block:
            lines.extend(self._emit_stmt(stmt, indent=indent, in_class=False, is_main=is_main))
        return lines

    def _emit_chain(
        self,
        chain: ChainedCommand,
        *,
        indent: int,
        is_main: bool,
    ) -> list[str]:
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
                    lines.extend(self._emit_stmt(comment, indent=indent + 1, in_class=False, is_main=False))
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
                    lines.extend(self._emit_stmt(comment, indent=indent + 1, in_class=False, is_main=False))
                if clause.command_id == "I2":
                    if len(clause.args) == 0:
                        exc_type, err_name = "Exception", "_e"
                    elif len(clause.args) == 1:
                        exc_type, err_name = "Exception", _extract_ident(clause.args[0])
                    else:
                        exc_type = _extract_dotted(clause.args[0])
                        err_name = _extract_ident(clause.args[1])
                    lines.append(f"{pad}}} catch ({exc_type} {err_name}) {{")
                    self._push_block_scope({err_name: exc_type})
                    lines.extend(self._emit_block(clause.block, indent=indent + 1))
                    self._pop_block_scope()
                elif clause.command_id == "I3":
                    lines.append(f"{pad}}} finally {{")
                    self._push_block_scope()
                    lines.extend(self._emit_block(clause.block, indent=indent + 1))
                    self._pop_block_scope()

            lines.append(f"{pad}}}")
            return lines

        lines.extend(self._emit_command_stmt(head, indent=indent, in_class=False, is_main=is_main))
        for clause in chain.clauses:
            lines.extend(self._emit_command_stmt(clause, indent=indent, in_class=False, is_main=is_main))
        return lines

    def _emit_var_decl(
        self,
        *,
        pad: str,
        name: str,
        val_node: ExprNode,
        is_final: bool,
        is_main: bool,
        decl_call: CommandCall | None = None,
    ) -> list[str]:
        val_code = self._emit_expr(val_node)
        inferred = self._expr_type(val_node)
        prefix = "final " if is_final else ""

        # Fall 1: None-Literal -> var nicht erlaubt in Java
        if isinstance(val_node, NoneLiteral):
            self._declare(name, "Object")
            return [f"{pad}{prefix}Object {name} = null;"]

        # Fall 2: Lambda-Ausdruck -> expliziter Funktions-Interface-Typ erforderlich
        if isinstance(val_node, CommandCall) and val_node.command_id == "E4":
            func_type = self._infer_lambda_interface_type(val_node)
            self._add_import("import java.util.function.Function;")
            self._declare(name, func_type)
            return [f"{pad}{prefix}{func_type} {name} = {val_code};"]

        if isinstance(val_node, CommandCall) and val_node.command_id == "E6":
            bi_type = self._infer_bilambda_interface_type(val_node)
            self._add_import("import java.util.function.BiFunction;")
            self._declare(name, bi_type)
            return [f"{pad}{prefix}{bi_type} {name} = {val_code};"]

        # Fall 3: Variable wird später im selben Scope oder Kindblock verbreitert (z. B. int -> double oder Object)
        if not is_final:
            widened = self._analyzer.get_widened_decl_type(decl_call, inferred)
            if widened is None and is_main and name in self._analyzer.main_widened_vars:
                widened = self._analyzer.main_widened_vars[name]
            if widened is not None:
                self._ensure_type_imports(widened)
                self._declare(name, widened)
                return [f"{pad}{widened} {name} = {val_code};"]

        self._declare(name, inferred)
        return [f"{pad}{prefix}var {name} = {val_code};"]

    def _infer_lambda_interface_type(self, lam: CommandCall) -> str:
        p = _extract_ident(lam.args[0])
        lam_env = dict(self._type_scopes[-1])
        lam_env[p] = _UNKNOWN
        ret_t = self._analyzer.infer_expr_type(
            lam.args[1], lam_env, self._current_class, self._current_method
        )
        p_t = _box_type(lam_env[p])
        r_t = _box_type(ret_t)
        return f"Function<{p_t}, {r_t}>"

    def _infer_bilambda_interface_type(self, lam: CommandCall) -> str:
        p1 = _extract_ident(lam.args[0])
        p2 = _extract_ident(lam.args[1])
        lam_env = dict(self._type_scopes[-1])
        lam_env[p1] = _UNKNOWN
        lam_env[p2] = _UNKNOWN
        ret_t = self._analyzer.infer_expr_type(
            lam.args[2], lam_env, self._current_class, self._current_method
        )
        return f"BiFunction<{_box_type(lam_env[p1])}, {_box_type(lam_env[p2])}, {_box_type(ret_t)}>"

    def _emit_command_stmt(
        self,
        call: CommandCall,
        *,
        indent: int,
        in_class: bool,
        is_main: bool,
    ) -> list[str]:
        pad = _INDENT * indent
        cid = call.command_id
        args = call.args

        spec = self._registry.get(cid)
        if spec is not None:
            for imp in spec.auto_imports:
                self._add_import(imp)

        # --- Klasse A ---
        if cid == "A1":
            return []
        if cid == "A2":
            self._add_import(f"import {_extract_dotted(args[0])};")
            return []
        if cid == "A3":
            self._add_import(f"import static {_extract_dotted(args[0])};")
            return []
        if cid == "A4":
            return [f"{pad}/* pass */"]
        if cid == "A5":
            ms = self._emit_expr(args[0])
            return [
                f"{pad}try {{ Thread.sleep({ms}); }} catch (InterruptedException _e) {{ Thread.currentThread().interrupt(); }}"
            ]
        if cid == "A6":
            code = self._emit_expr(args[0]) if args else "0"
            return [f"{pad}System.exit({code});"]
        if cid == "A7":
            cond = self._emit_expr(args[0])
            if len(args) >= 2:
                msg = self._emit_expr(args[1])
                return [f"{pad}assert {cond} : {msg};"]
            return [f"{pad}assert {cond};"]

        # --- Klasse B ---
        if cid == "B1":
            if isinstance(args[0], AttrAccessExpr):
                target = self._emit_expr(args[0])
                return [f"{pad}{target} = {self._emit_expr(args[1])};"]
            name = _extract_ident(args[0])
            if self._is_declared(name):
                val_code = self._emit_expr(args[1])
                resolved = self._resolve_var_name(name)
                return [f"{pad}{resolved} = {val_code};"]
            return self._emit_var_decl(
                pad=pad,
                name=name,
                val_node=args[1],
                is_final=False,
                is_main=is_main,
                decl_call=call,
            )

        if cid == "B2":
            name = _extract_ident(args[0])
            return self._emit_var_decl(
                pad=pad,
                name=name,
                val_node=args[1],
                is_final=True,
                is_main=is_main,
                decl_call=call,
            )

        if cid == "B3":
            target = (
                self._emit_expr(args[0])
                if isinstance(args[0], AttrAccessExpr)
                else self._resolve_var_name(_extract_ident(args[0]))
            )
            return [f"{pad}{target} = {self._emit_expr(args[1])};"]

        if cid in ("B4", "B5", "B6", "B7", "B8"):
            op = {"B4": "+=", "B5": "-=", "B6": "*=", "B7": "/=", "B8": "%="}[cid]
            target = (
                self._emit_expr(args[0])
                if isinstance(args[0], AttrAccessExpr)
                else self._resolve_var_name(_extract_ident(args[0]))
            )
            val_code = self._emit_expr(args[1])
            return [f"{pad}{target} {op} {val_code};"]

        if cid == "B11":
            tname = _extract_dotted(args[0])
            name = _extract_ident(args[1])
            val_code = self._emit_expr(args[2])
            self._declare(name, tname)
            return [f"{pad}{tname} {name} = {val_code};"]

        # --- Klasse C ---
        if cid == "C1":
            cond = self._emit_expr(args[0])
            lines = [f"{pad}if ({cond}) {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "C5":
            sel = self._emit_expr(args[0])
            lines = [f"{pad}switch ({sel}) {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "C6":
            val = self._emit_expr(args[0])
            lines = [f"{pad}case {val} -> {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "C7":
            lines = [f"{pad}default -> {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        # --- Klasse D ---
        if cid == "D1":
            if len(args) == 2 and _is_foreach_target(args[1], self._expr_type(args[1])):
                return self._emit_foreach(call, indent=indent)
            var_name = _extract_ident(args[0])
            already_declared = self._is_declared(var_name)
            existing_t = self._type_scopes[-1].get(var_name, _UNKNOWN) if already_declared else _UNKNOWN
            reuses_outer = already_declared and existing_t in _NUMERIC_TYPES
            if reuses_outer:
                emit_var = self._resolve_var_name(var_name)
                init_prefix = ""
                renames: dict[str, str] | None = None
                block_initial: dict[str, str] | None = None
            elif already_declared:
                emit_var = self._alloc_loop_var(var_name)
                init_prefix = "int "
                renames = {var_name: emit_var}
                block_initial = {emit_var: "int"}
            else:
                emit_var = var_name
                init_prefix = "int "
                renames = None
                block_initial = {var_name: "int"}

            if len(args) == 2:
                stop_code = self._emit_expr(args[1])
                header = f"{pad}for ({init_prefix}{emit_var} = 0; {emit_var} < {stop_code}; {emit_var}++) {{"
            elif len(args) == 3:
                start_code = self._emit_expr(args[1])
                stop_code = self._emit_expr(args[2])
                header = f"{pad}for ({init_prefix}{emit_var} = {start_code}; {emit_var} < {stop_code}; {emit_var}++) {{"
            else:
                start_code = self._emit_expr(args[1])
                stop_code = self._emit_expr(args[2])
                step_node = args[3]
                step_code = self._emit_expr(step_node)
                if isinstance(step_node, NumberLiteral) and step_node.value < 0:
                    cond_part = f"{emit_var} > {stop_code}"
                elif isinstance(step_node, UnaryOpExpr) and step_node.op == "-":
                    cond_part = f"{emit_var} > {stop_code}"
                elif isinstance(step_node, NumberLiteral) and step_node.value > 0:
                    cond_part = f"{emit_var} < {stop_code}"
                else:
                    cond_part = f"({step_code}) > 0 ? {emit_var} < {stop_code} : {emit_var} > {stop_code}"
                header = f"{pad}for ({init_prefix}{emit_var} = {start_code}; {cond_part}; {emit_var} += {step_code}) {{"
            lines = [header]
            self._push_block_scope(block_initial, renames=renames)
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "D2":
            return self._emit_foreach(call, indent=indent)

        if cid == "D3":
            cond = self._emit_expr(args[0])
            lines = [f"{pad}while ({cond}) {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}}")
            return lines

        if cid == "D4":
            cond = self._emit_expr(args[0])
            lines = [f"{pad}do {{"]
            self._push_block_scope()
            lines.extend(self._emit_block(call.block, indent=indent + 1))
            self._pop_block_scope()
            lines.append(f"{pad}}} while ({cond});")
            return lines

        if cid == "D5":
            return [f"{pad}break;"]
        if cid == "D6":
            return [f"{pad}continue;"]

        # --- Klasse E ---
        if cid == "E1":
            return self._emit_method(call, indent=indent, in_class=in_class)
        if cid == "E2":
            if not args:
                if self._current_method is not None and self._current_method.return_type != "void":
                    return [f"{pad}return null;"]
                return [f"{pad}return;"]
            return [f"{pad}return {self._emit_expr(args[0])};"]
        if cid in ("E3", "E5"):
            return [f"{pad}{self._emit_command_expr(call)};"]

        # --- Klasse F ---
        if cid == "F1":
            return [f"{pad}System.out.println({self._emit_print_args(args)});"]
        if cid == "F2":
            arg_code = "(Object) null" if isinstance(args[0], NoneLiteral) else self._emit_expr(args[0])
            return [f"{pad}System.out.print({arg_code});"]
        if cid == "F3":
            all_args = ", ".join(self._emit_expr(a) for a in args)
            return [f"{pad}System.out.printf({all_args});"]
        if cid == "F4":
            return [f"{pad}System.err.println({self._emit_print_args(args)});"]

        # --- Klasse G ---
        if cid == "G4":
            col = self._emit_member_target(args[0])
            item = self._emit_expr(args[1])
            return [f"{pad}{col}.add({item});"]
        if cid == "G6":
            col_t = self._expr_type(args[0])
            col = self._emit_member_target(args[0])
            key = self._emit_expr(args[1])
            val = self._emit_expr(args[2])
            method = "put" if col_t.startswith("Map<") else "set"
            return [f"{pad}{col}.{method}({key}, {val});"]
        if cid == "G7":
            return [f"{pad}{self._emit_command_expr(call)};"]
        if cid == "G10":
            return [f"{pad}Collections.sort({self._emit_expr(args[0])});"]
        if cid == "G13":
            col = self._emit_member_target(args[0])
            key = self._emit_expr(args[1])
            val = self._emit_expr(args[2])
            return [f"{pad}{col}.put({key}, {val});"]

        # --- Klasse I ---
        if cid == "I4":
            if len(args) == 1:
                msg = self._emit_expr(args[0])
                return [f"{pad}throw new RuntimeException({msg});"]
            exc_type = _extract_dotted(args[0])
            msg = self._emit_expr(args[1])
            return [f"{pad}throw new {exc_type}({msg});"]

        # --- Klasse J ---
        if cid == "J2":
            p = self._emit_expr(args[0])
            return [f"{pad}Files.writeString(Path.of({p}), {self._emit_string_value_of(args[1])});"]
        if cid == "J5":
            p = self._emit_expr(args[0])
            return [f"{pad}Files.deleteIfExists(Path.of({p}));"]

        # --- Klasse M ---
        if cid == "M1":
            return self._emit_class(call, indent=indent)
        if cid == "M5":
            obj = self._emit_member_target(args[0])
            field_name = _extract_ident(args[1])
            val = self._emit_expr(args[2])
            return [f"{pad}{obj}.{field_name} = {val};"]

        return [f"{pad}{self._emit_command_expr(call)};"]

    def _emit_foreach(self, call: CommandCall, *, indent: int) -> list[str]:
        pad = _INDENT * indent
        args = call.args
        var_name = _extract_ident(args[0])
        iter_type = self._expr_type(args[1])
        iter_code = self._emit_expr(args[1])
        elem_type = _UNKNOWN
        if iter_type.startswith("Map<"):
            iter_code = f"{self._emit_member_target(args[1])}.keySet()"
            kt, _vt = _split_map_types(iter_type)
            elem_type = _unbox_type(kt)
        elif iter_type == "String" or isinstance(args[1], NLiteral):
            iter_code = f"{self._emit_member_target(args[1])}.toCharArray()"
            elem_type = "char"
        elif iter_type.startswith("List<"):
            elem_type = _unbox_type(_extract_generic_arg(iter_type, "List<") or "Object")
        elif iter_type.startswith("Set<"):
            elem_type = _unbox_type(_extract_generic_arg(iter_type, "Set<") or "Object")
        elif iter_type.endswith("[]"):
            elem_type = iter_type[:-2]

        if self._is_declared(var_name):
            emit_var = self._alloc_loop_var(var_name)
            renames: dict[str, str] | None = {var_name: emit_var}
            block_initial = {emit_var: elem_type}
        else:
            emit_var = var_name
            renames = None
            block_initial = {var_name: elem_type}

        lines = [f"{pad}for (var {emit_var} : {iter_code}) {{"]
        self._push_block_scope(block_initial, renames=renames)
        lines.extend(self._emit_block(call.block, indent=indent + 1))
        self._pop_block_scope()
        lines.append(f"{pad}}}")
        return lines

    def _emit_string_value_of(self, expr: ExprNode) -> str:
        if isinstance(expr, NoneLiteral):
            return "String.valueOf((Object) null)"
        return f"String.valueOf({self._emit_expr(expr)})"

    def _emit_print_args(self, args: list[ExprNode]) -> str:
        if not args:
            return ""
        if len(args) == 1:
            if isinstance(args[0], NoneLiteral):
                return "(Object) null"
            return self._emit_expr(args[0])
        parts = [self._emit_string_value_of(a) for a in args]
        return ' + " " + '.join(parts)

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
            return "this" if expr.name == "self" else self._resolve_var_name(expr.name)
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
        if isinstance(expr, RangeExpr):
            return self._emit_range(expr)
        raise ValueError(f"Unbekannter Ausdrucksknoten: {type(expr).__name__}")

    def _emit_slice(self, expr: SliceExpr) -> str:
        target_t = self._expr_type(expr.target)
        start_node = None if isinstance(expr.start, NoneLiteral) else expr.start
        stop_node = None if isinstance(expr.stop, NoneLiteral) else expr.stop
        step_node = None if isinstance(expr.step, NoneLiteral) else expr.step

        def _is_nonneg_int_lit(node: ExprNode | None) -> bool:
            return (
                isinstance(node, NumberLiteral)
                and isinstance(node.value, int)
                and node.value >= 0
            )

        is_str = target_t == "String" or isinstance(expr.target, NLiteral)
        if step_node is None:
            target = self._emit_member_target(expr.target)
            if is_str:
                if start_node is None and stop_node is None:
                    return f"{target}.substring(0)"
                if _is_nonneg_int_lit(start_node) and stop_node is None:
                    assert start_node is not None
                    return f"{target}.substring({self._emit_expr(start_node)})"
                if start_node is None and _is_nonneg_int_lit(stop_node):
                    assert stop_node is not None
                    return f"{target}.substring(0, {self._emit_expr(stop_node)})"
                if _is_nonneg_int_lit(start_node) and _is_nonneg_int_lit(stop_node):
                    assert start_node is not None and stop_node is not None
                    return f"{target}.substring({self._emit_expr(start_node)}, {self._emit_expr(stop_node)})"
            else:
                if start_node is None and stop_node is None:
                    self._add_import("import java.util.ArrayList;")
                    return f"new ArrayList<>({self._emit_expr(expr.target)})"
                if _is_nonneg_int_lit(start_node) and stop_node is None and isinstance(expr.target, IdentExpr):
                    assert start_node is not None
                    self._add_import("import java.util.ArrayList;")
                    return f"new ArrayList<>({target}.subList({self._emit_expr(start_node)}, {target}.size()))"
                if start_node is None and _is_nonneg_int_lit(stop_node):
                    assert stop_node is not None
                    self._add_import("import java.util.ArrayList;")
                    return f"new ArrayList<>({target}.subList(0, {self._emit_expr(stop_node)}))"
                if _is_nonneg_int_lit(start_node) and _is_nonneg_int_lit(stop_node):
                    assert start_node is not None and stop_node is not None
                    self._add_import("import java.util.ArrayList;")
                    return f"new ArrayList<>({target}.subList({self._emit_expr(start_node)}, {self._emit_expr(stop_node)}))"

        target_expr = self._emit_expr(expr.target)
        start_code = "null" if start_node is None else self._emit_expr(start_node)
        stop_code = "null" if stop_node is None else self._emit_expr(stop_node)
        step_code = "1" if step_node is None else self._emit_expr(step_node)
        if is_str:
            self._uses_slice_str = True
            return f"_sliceStr({target_expr}, {start_code}, {stop_code}, {step_code})"
        self._uses_slice_list = True
        self._add_import("import java.util.ArrayList;")
        self._add_import("import java.util.List;")
        return f"_sliceList({target_expr}, {start_code}, {stop_code}, {step_code})"

    def _emit_range(self, expr: RangeExpr) -> str:
        start_code = self._emit_expr(expr.start)
        stop_code = self._emit_expr(expr.stop)
        if expr.step is None:
            self._add_import("import java.util.ArrayList;")
            self._add_import("import java.util.stream.Collectors;")
            self._add_import("import java.util.stream.IntStream;")
            return (
                f"IntStream.range({start_code}, {stop_code})"
                ".boxed().collect(Collectors.toCollection(ArrayList::new))"
            )
        step_code = self._emit_expr(expr.step)
        self._uses_range_step = True
        self._add_import("import java.util.ArrayList;")
        return f"_range({start_code}, {stop_code}, {step_code})"

    def _emit_n_literal(self, node: NLiteral) -> str:
        segments = split_n_interpolation(node.value)
        if segments is None:
            return json.dumps(node.value, ensure_ascii=False)

        parts: list[tuple[bool, str, str]] = []
        for seg in segments:
            if not seg.is_expr:
                unescaped = seg.text.replace("{{", "{").replace("}}", "}")
                parts.append((False, json.dumps(unescaped, ensure_ascii=False), "String"))
            else:
                tokens, _ = tokenize(seg.text)
                inner_expr, _ = parse_expression(tokens, mode="java")
                if inner_expr is None:
                    parts.append((True, f"({seg.text.strip()})", _UNKNOWN))
                else:
                    emitted = self._emit_expr(inner_expr)
                    inferred = self._expr_type(inner_expr)
                    parts.append((True, f"({emitted})", inferred))

        if not parts:
            return '""'

        # Einzelner Ausdruck ohne Textsegmente: sicherstellen, dass Ergebnis String ist
        if len(parts) == 1:
            is_expr, code, typ = parts[0]
            if not is_expr:
                return code
            if typ == "String":
                return code
            return f"String.valueOf{code}"

        # Wenn die ersten beiden Teile keine String-Literale/Strings sind (z. B. N"{a}{b}" mit int),
        # verhindert führendes "" +, dass Java sie numerisch addiert.
        first_is_str = (not parts[0][0]) or parts[0][2] == "String"
        second_is_str = (not parts[1][0]) or parts[1][2] == "String"
        expr_parts = [p[1] for p in parts]
        if not first_is_str and not second_is_str:
            expr_parts.insert(0, '""')
        return " + ".join(expr_parts)

    def _emit_binary_op(self, expr: BinaryOpExpr) -> str:
        op = expr.op
        if op == "**":
            left = self._emit_expr(expr.left)
            right = self._emit_expr(expr.right)
            return f"Math.pow({left}, {right})"
        if op == "//":
            lt = self._expr_type(expr.left)
            rt = self._expr_type(expr.right)
            left = self._emit_expr(expr.left)
            right = self._emit_expr(expr.right)
            if lt in ("double", "float") or rt in ("double", "float"):
                return f"Math.floor((double) ({left}) / ({right}))"
            return f"Math.floorDiv({left}, {right})"
        if op in ("in", "not in"):
            left = self._emit_expr(expr.left)
            right_target = self._emit_member_target(expr.right)
            rt = self._expr_type(expr.right)
            if rt == "String":
                contains_expr = f"{right_target}.contains(String.valueOf({left}))"
            elif rt.startswith("Map<"):
                contains_expr = f"{right_target}.containsKey({left})"
            else:
                contains_expr = f"{right_target}.contains({left})"
            return f"(!{contains_expr})" if op == "not in" else contains_expr

        if op in ("==", "!="):
            lt = self._expr_type(expr.left)
            rt = self._expr_type(expr.right)
            if (
                not isinstance(expr.left, NoneLiteral)
                and not isinstance(expr.right, NoneLiteral)
                and (
                    lt == "String"
                    or rt == "String"
                    or (lt == "Object" and rt in _PRIMITIVE_TYPES)
                    or (rt == "Object" and lt in _PRIMITIVE_TYPES)
                )
            ):
                self._add_import("import java.util.Objects;")
                left = self._emit_expr(expr.left)
                right = self._emit_expr(expr.right)
                eq_call = f"Objects.equals({left}, {right})"
                return f"(!{eq_call})" if op == "!=" else eq_call

        java_op = _JAVA_OP_MAP.get(op, op)
        my_prec = _OP_PRECEDENCE.get(op, 4)

        left_code = self._emit_expr(expr.left)
        if isinstance(expr.left, BinaryOpExpr):
            left_prec = _OP_PRECEDENCE.get(expr.left.op, 4)
            if left_prec < my_prec:
                left_code = f"({left_code})"

        right_code = self._emit_expr(expr.right)
        if isinstance(expr.right, BinaryOpExpr):
            right_prec = _OP_PRECEDENCE.get(expr.right.op, 4)
            if right_prec < my_prec or (right_prec == my_prec and op in ("-", "/", "%")):
                right_code = f"({right_code})"

        return f"{left_code} {java_op} {right_code}"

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

    def _emit_collection_ctor(self, wrapper: str, args: list[ExprNode]) -> str:
        if not args:
            return f"new {wrapper}<Object>()"
        has_null = any(isinstance(a, NoneLiteral) for a in args)
        elem_types = {self._expr_type(a) for a in args}
        elem_types.discard(_UNKNOWN)
        heterogeneous = len(elem_types) > 1 or _NULL_TYPE in elem_types
        items = ", ".join(self._emit_expr(a) for a in args)
        if has_null:
            self._add_import("import java.util.Arrays;")
            return f"new {wrapper}<Object>(Arrays.asList({items}))"
        self._add_import("import java.util.List;")
        if heterogeneous:
            return f"new {wrapper}<Object>(List.of({items}))"
        return f"new {wrapper}<>(List.of({items}))"

    def _emit_map_ctor(self, args: list[ExprNode]) -> str:
        if not args:
            return "new LinkedHashMap<Object, Object>()"
        self._add_import("import java.util.Map;")
        pairs = [(args[i], args[i + 1]) for i in range(0, len(args), 2)]
        has_null = any(isinstance(k, NoneLiteral) or isinstance(v, NoneLiteral) for k, v in pairs)
        if has_null:
            self._add_import("import java.util.function.Supplier;")
            puts = " ".join(
                f"_m.put({self._emit_expr(k)}, {self._emit_expr(v)});" for k, v in pairs
            )
            return f"((Supplier<LinkedHashMap<Object, Object>>) () -> {{ var _m = new LinkedHashMap<Object, Object>(); {puts} return _m; }}).get()"

        k_types = {self._expr_type(k) for k, _ in pairs} - {_UNKNOWN}
        v_types = {self._expr_type(v) for _, v in pairs} - {_UNKNOWN}
        heterogeneous = len(k_types) > 1 or len(v_types) > 1

        if len(pairs) <= 10 and not heterogeneous:
            flat = ", ".join(
                f"{self._emit_expr(k)}, {self._emit_expr(v)}" for k, v in pairs
            )
            return f"new LinkedHashMap<>(Map.of({flat}))"

        k_boxed = _box_type(next(iter(k_types))) if len(k_types) == 1 else "Object"
        v_boxed = _box_type(next(iter(v_types))) if len(v_types) == 1 else "Object"
        entries = ", ".join(
            f"Map.entry(({k_boxed}) {self._emit_expr(k)}, ({v_boxed}) {self._emit_expr(v)})"
            if heterogeneous
            else f"Map.entry({self._emit_expr(k)}, {self._emit_expr(v)})"
            for k, v in pairs
        )
        if heterogeneous:
            return f"new LinkedHashMap<{k_boxed}, {v_boxed}>(Map.ofEntries({entries}))"
        return f"new LinkedHashMap<>(Map.ofEntries({entries}))"

    def _emit_command_expr(self, call: CommandCall) -> str:
        cid = call.command_id
        args = call.args

        spec = self._registry.get(cid)
        if spec is not None:
            for imp in spec.auto_imports:
                self._add_import(imp)

        # --- Klasse A ---
        if cid == "A8":
            return f"((Object) ({self._emit_expr(args[0])})).getClass().getSimpleName()"

        # --- Klasse B ---
        if cid == "B9":
            expr_code = self._emit_expr(args[0])
            tname = _extract_dotted(args[1])
            return f"(({tname}) ({expr_code}))"
        if cid == "B10":
            return f"Objects.requireNonNullElse({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"

        # --- Klasse C ---
        if cid == "C4":
            cond = self._emit_expr(args[0])
            t_val = self._emit_expr(args[1])
            f_val = self._emit_expr(args[2])
            return f"({cond} ? {t_val} : {f_val})"

        # --- Klasse E ---
        if cid == "E3":
            fn_name = _extract_ident(args[0])
            call_args = ", ".join(self._emit_expr(a) for a in args[1:])
            return f"{fn_name}({call_args})"
        if cid == "E4":
            param = _extract_ident(args[0])
            body = self._emit_expr(args[1])
            return f"({param} -> {body})"
        if cid == "E5":
            obj = self._emit_member_target(args[0])
            method = _extract_ident(args[1])
            call_args = ", ".join(self._emit_expr(a) for a in args[2:])
            return f"{obj}.{method}({call_args})"
        if cid == "E6":
            p1 = _extract_ident(args[0])
            p2 = _extract_ident(args[1])
            body = self._emit_expr(args[2])
            return f"(({p1}, {p2}) -> {body})"

        # --- Klasse F ---
        if cid == "F5":
            prompt = self._emit_expr(args[0]) if args else '""'
            return f"_readLine({prompt})"

        # --- Klasse G ---
        if cid == "G1":
            return self._emit_collection_ctor("ArrayList", args)
        if cid == "G2":
            return self._emit_map_ctor(args)
        if cid == "G3":
            return self._emit_collection_ctor("LinkedHashSet", args)
        if cid == "G5":
            return f"{self._emit_member_target(args[0])}.get({self._emit_expr(args[1])})"
        if cid == "G7":
            return f"{self._emit_member_target(args[0])}.remove({self._emit_expr(args[1])})"
        if cid == "G8":
            return f"{self._emit_member_target(args[0])}.size()"
        if cid == "G9":
            col_t = self._expr_type(args[0])
            method = "containsKey" if col_t.startswith("Map<") else "contains"
            return f"{self._emit_member_target(args[0])}.{method}({self._emit_expr(args[1])})"
        if cid == "G11":
            return f"{self._emit_member_target(args[0])}.stream().map({self._emit_expr(args[1])}).toList()"
        if cid == "G12":
            return f"{self._emit_member_target(args[0])}.stream().filter({self._emit_expr(args[1])}).toList()"
        if cid == "G14":
            return f"new ArrayList<>({self._emit_member_target(args[0])}.keySet())"
        if cid == "G15":
            return f"new ArrayList<>({self._emit_member_target(args[0])}.values())"

        # --- Klasse H ---
        if cid == "H1":
            return f"{self._emit_member_target(args[0])}.length()"
        if cid == "H2":
            return f"{self._emit_member_target(args[0])}.toUpperCase()"
        if cid == "H3":
            return f"{self._emit_member_target(args[0])}.toLowerCase()"
        if cid == "H4":
            return f"{self._emit_member_target(args[0])}.trim()"
        if cid == "H5":
            s = self._emit_member_target(args[0])
            sep = self._emit_expr(args[1])
            return f"new ArrayList<>(Arrays.asList({s}.split(Pattern.quote({sep}))))"
        if cid == "H6":
            return f"String.join({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if cid == "H7":
            s = self._emit_member_target(args[0])
            return f"{s}.replace({self._emit_expr(args[1])}, {self._emit_expr(args[2])})"
        if cid == "H8":
            return f"{self._emit_member_target(args[0])}.contains({self._emit_expr(args[1])})"
        if cid == "H9":
            return f"{self._emit_member_target(args[0])}.startsWith({self._emit_expr(args[1])})"
        if cid == "H10":
            return f"{self._emit_member_target(args[0])}.endsWith({self._emit_expr(args[1])})"
        if cid == "H11":
            s = self._emit_member_target(args[0])
            if len(args) == 2:
                return f"{s}.substring({self._emit_expr(args[1])})"
            return f"{s}.substring({self._emit_expr(args[1])}, {self._emit_expr(args[2])})"
        if cid == "H12":
            all_args = ", ".join(self._emit_expr(a) for a in args)
            return f"String.format({all_args})"

        # --- Klasse J ---
        if cid == "J1":
            return f"Files.readString(Path.of({self._emit_expr(args[0])}))"
        if cid == "J3":
            return f"Files.exists(Path.of({self._emit_expr(args[0])}))"
        if cid == "J4":
            return f"Files.readAllLines(Path.of({self._emit_expr(args[0])}))"

        # --- Klasse K ---
        if cid == "K1":
            return f"Math.abs({self._emit_expr(args[0])})"
        if cid == "K2":
            return f"Math.round({self._emit_expr(args[0])})"
        if cid == "K3":
            return f"Math.floor({self._emit_expr(args[0])})"
        if cid == "K4":
            return f"Math.ceil({self._emit_expr(args[0])})"
        if cid == "K5":
            return f"Math.sqrt({self._emit_expr(args[0])})"
        if cid == "K6":
            return f"Math.pow({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if cid == "K7":
            return f"Math.min({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if cid == "K8":
            return f"Math.max({self._emit_expr(args[0])}, {self._emit_expr(args[1])})"
        if cid == "K9":
            return "Math.random()"
        if cid == "K10":
            return "Math.PI"

        # --- Klasse L ---
        if cid == "L1":
            return "LocalDate.now()"
        if cid == "L2":
            return "LocalTime.now()"
        if cid == "L3":
            return "LocalDateTime.now()"
        if cid == "L4":
            return "Instant.now()"
        if cid == "L5":
            return "UUID.randomUUID().toString()"
        if cid == "L6":
            return self._emit_string_value_of(args[0])
        if cid == "L7":
            return f"Integer.parseInt({self._emit_expr(args[0])})"
        if cid == "L8":
            return f"Double.parseDouble({self._emit_expr(args[0])})"
        if cid == "L9":
            return f"Boolean.parseBoolean({self._emit_expr(args[0])})"

        # --- Klasse M ---
        if cid == "M2":
            cls_name = _extract_ident(args[0])
            ctor_args = ", ".join(self._emit_expr(a) for a in args[1:])
            return f"new {cls_name}({ctor_args})"
        if cid == "M3":
            first_ident = (
                _extract_ident(args[0])
                if isinstance(args[0], (IdentExpr, NLiteral))
                else None
            )
            if first_ident == "super":
                if len(args) == 1:
                    return "super()"
                method = _extract_ident(args[1])
                s_args = ", ".join(self._emit_expr(a) for a in args[2:])
                return f"super.{method}({s_args})"
            obj = self._emit_member_target(args[0])
            field_name = _extract_ident(args[1])
            return f"{obj}.{field_name}"
        if cid == "M4":
            obj = self._emit_expr(args[0])
            cls_name = _extract_dotted(args[1])
            return f"({obj} instanceof {cls_name})"

        raise ValueError(f"Unbekannter Java-Ausdrucksbefehl: {cid}")


def transpile_java_ast(
    program: Program,
    registry: JavaCommandRegistry | None = None,
) -> str:
    """Übersetzt einen validierten Program-AST deterministisch in Java 17/21."""
    return JavaTranspiler(registry=registry).transpile(program)
