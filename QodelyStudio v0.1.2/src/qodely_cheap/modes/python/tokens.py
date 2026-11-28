"""Token-Typen und Token-Datenstruktur für den Python-Modus von Qodely-Cheap."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from qodely_cheap.common.diagnostics import SourceSpan


class TokenType(StrEnum):
    """Alle gültigen lexikalischen Token-Typen der Qodely-Cheap-Syntax."""

    COMMAND = "COMMAND"
    N_LITERAL = "N_LITERAL"
    NUMBER = "NUMBER"
    BOOL = "BOOL"
    NONE = "NONE"
    IDENT = "IDENT"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    LBRACE = "LBRACE"
    RBRACE = "RBRACE"
    LBRACKET = "LBRACKET"
    RBRACKET = "RBRACKET"
    COMMA = "COMMA"
    SEMI = "SEMI"
    DOT = "DOT"
    DOTDOT = "DOTDOT"
    QUESTION = "QUESTION"
    COLON = "COLON"
    ASSIGN = "ASSIGN"
    PLUS_ASSIGN = "PLUS_ASSIGN"
    MINUS_ASSIGN = "MINUS_ASSIGN"
    STAR_ASSIGN = "STAR_ASSIGN"
    SLASH_ASSIGN = "SLASH_ASSIGN"
    ARROW = "ARROW"
    PLUS = "PLUS"
    MINUS = "MINUS"
    STAR = "STAR"
    SLASH = "SLASH"
    DOUBLE_SLASH = "DOUBLE_SLASH"
    PERCENT = "PERCENT"
    DOUBLE_STAR = "DOUBLE_STAR"
    EQ = "EQ"
    NE = "NE"
    GT = "GT"
    GE = "GE"
    LT = "LT"
    LE = "LE"
    KW_AND = "KW_AND"
    KW_OR = "KW_OR"
    KW_NOT = "KW_NOT"
    KW_IN = "KW_IN"
    KW_IS = "KW_IS"
    COMMENT = "COMMENT"
    EOF = "EOF"


@dataclass(frozen=True, slots=True)
class Token:
    """Ein einzelnes lexikalisches Token mit Typ, Wert und Quellcode-Position."""

    type: TokenType
    value: str
    span: SourceSpan
