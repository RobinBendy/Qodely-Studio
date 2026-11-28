"""Strukturierte AST-Knoten für den Python-Modus von Qodely-Cheap."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypeAlias

from qodely_cheap.common.diagnostics import SourceSpan


@dataclass(frozen=True, slots=True)
class CommentNode:
    """Ein Zeilenkommentar (# ...), der in den Zielcode übernommen wird."""

    text: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class NLiteral:
    """Ein Namen- oder Textliteral (N\"...\"); niemals für Zahlen zulässig."""

    value: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class NumberLiteral:
    """Ein numerisches Ganz- oder Gleitkommaliteral mit originaler Textdarstellung."""

    raw: str
    value: int | float
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BoolLiteral:
    """Ein boolesches Literal (True oder False)."""

    value: bool
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class NoneLiteral:
    """Das Python-None-Literal."""

    span: SourceSpan


@dataclass(frozen=True, slots=True)
class IdentExpr:
    """Eine direkte Bezeichnerreferenz (Variable, Klasse, Modul oder Funktion)."""

    name: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class AttrAccessExpr:
    """Attributzugriff per Punkt-Notation (z. B. self.stand, konto.inhaber)."""

    obj: ExprNode
    attr: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CallExpr:
    """Direkter Funktions-, Konstruktor- oder Methodenaufruf (z. B. Konto(N\"Ada\", 100))."""

    callee: ExprNode
    args: list[ExprNode]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BinaryOpExpr:
    """Binärer Infix-Ausdruck mit Python-Operatorpräzedenz."""

    left: ExprNode
    op: str
    right: ExprNode
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class UnaryOpExpr:
    """Unärer Präfix-Ausdruck (not x oder -x)."""

    op: str
    operand: ExprNode
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class SliceExpr:
    """Slice-Ausdruck (z. B. xs[a:b], xs[:b], xs[a:], xs[::2]) für JS/Java-Modi."""

    target: ExprNode
    start: ExprNode | None
    stop: ExprNode | None
    step: ExprNode | None
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class RangeExpr:
    """Bereichs-Ausdruck (z. B. 1..6 oder 1..10..2) für den Java-Modus."""

    start: ExprNode
    stop: ExprNode
    step: ExprNode | None
    span: SourceSpan


@dataclass(slots=True)
class CommandCall:
    """Ein einzelner Befehlsaufruf (Statement oder Expression), optional mit Block."""

    command_id: str
    args: list[ExprNode]
    block: list[StmtNode] | None
    span: SourceSpan
    has_parens: bool = False
    leading_comments: list[CommentNode] = field(default_factory=list)


@dataclass(slots=True)
class ChainedCommand:
    """Eine verkettete Kontrollstruktur (z. B. C1->C2->C3 oder I1->I2->I4->I3)."""

    head: CommandCall
    clauses: list[CommandCall]
    span: SourceSpan

    @property
    def all_parts(self) -> list[CommandCall]:
        """Liefert Kopf-Befehl und alle Kettenklauseln in Reihenfolge."""
        return [self.head, *self.clauses]


ExprNode: TypeAlias = (
    CommandCall
    | NLiteral
    | NumberLiteral
    | BoolLiteral
    | NoneLiteral
    | IdentExpr
    | AttrAccessExpr
    | CallExpr
    | BinaryOpExpr
    | UnaryOpExpr
    | SliceExpr
    | RangeExpr
)

StmtNode: TypeAlias = CommandCall | ChainedCommand | CallExpr | CommentNode


@dataclass(slots=True)
class Program:
    """Wurzelknoten eines geparsten Qodely-Cheap-Programms."""

    statements: list[StmtNode]
    span: SourceSpan
