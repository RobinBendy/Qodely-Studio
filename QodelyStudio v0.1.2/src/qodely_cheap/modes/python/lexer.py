"""Deterministischer, zustandsfreier Lexer für Qodely-Cheap (Python-Modus).

Zerlegt UTF-8-Quelltext zeichenweise (ohne Regex-Replace) in eine deterministische
Token-Folge mit 1-basierten Zeilen- und Spaltenangaben sowie Diagnosecodes LEX001–LEX010.
"""

from __future__ import annotations

from qodely_cheap.common.diagnostics import Diagnostic, SourceSpan

from .tokens import Token, TokenType

_VALID_COMMAND_CLASSES = frozenset("ABCDEFGHIJKLM")
# 1-Buchstaben-Kürzel für Top-Befehle (kollisionsfrei zu Kleinbuchstaben-Variablen, N"..." und X)
_SINGLE_LETTER_COMMAND_MAP: dict[str, str] = {
    "A": "A1",
    "B": "B1",
    "C": "C1",
    "D": "D1",
    "E": "E1",
    "F": "F1",
    "G": "G1",
    "H": "H1",
    "I": "I1",
    "J": "J1",
    "K": "K1",
    "L": "L1",
    "M": "M1",
    "P": "F1",  # Print-Alias
    "R": "E2",  # Return-Alias
    "Q": "C2",  # Elif-Alias
    "O": "C3",  # Else-Alias ("Otherwise/Oder")
    "W": "D2",  # While-Alias (im Java-Modus auf D3 gemappt)
}
_ESCAPE_MAP: dict[str, str] = {
    '"': '"',
    "\\": "\\",
    "n": "\n",
    "t": "\t",
    "r": "\r",
}
_KEYWORD_OPERATORS: dict[str, TokenType] = {
    "and": TokenType.KW_AND,
    "or": TokenType.KW_OR,
    "not": TokenType.KW_NOT,
    "in": TokenType.KW_IN,
    "is": TokenType.KW_IS,
}
_VALUE_END_TOKENS: frozenset[TokenType] = frozenset(
    {
        TokenType.NUMBER,
        TokenType.IDENT,
        TokenType.N_LITERAL,
        TokenType.BOOL,
        TokenType.NONE,
        TokenType.RPAREN,
        TokenType.RBRACKET,
        TokenType.RBRACE,
    }
)


def _is_ascii_upper(ch: str) -> bool:
    return "A" <= ch <= "Z"


def _is_ascii_lower(ch: str) -> bool:
    return "a" <= ch <= "z"


def _is_ascii_digit(ch: str) -> bool:
    return "0" <= ch <= "9"


def _is_word_char(ch: str) -> bool:
    return _is_ascii_upper(ch) or _is_ascii_lower(ch) or _is_ascii_digit(ch) or ch == "_"


class Lexer:
    """Zeichenbasierter Scanner für Qodely-Cheap-Quelltext."""

    def __init__(self, source: str) -> None:
        self._source = source
        self._length = len(source)
        self._pos = 0
        self._line = 1
        self._col = 1
        self._tokens: list[Token] = []
        self._diagnostics: list[Diagnostic] = []

    def tokenize(self) -> tuple[list[Token], list[Diagnostic]]:
        """Tokenisiert den gesamten Quelltext und liefert (tokens, diagnostics)."""
        while self._pos < self._length:
            ch = self._source[self._pos]

            if ch in (" ", "\t", "\r", "\n"):
                self._skip_whitespace()
                continue

            if ch == "#":
                self._scan_comment()
                continue

            if ch == "(":
                self._emit_single(TokenType.LPAREN, "(")
                continue
            if ch == ")":
                self._emit_single(TokenType.RPAREN, ")")
                continue
            if ch == "{":
                self._emit_single(TokenType.LBRACE, "{")
                continue
            if ch == "}":
                self._emit_single(TokenType.RBRACE, "}")
                continue
            if ch == "[":
                self._emit_single(TokenType.LBRACKET, "[")
                continue
            if ch == "]":
                self._emit_single(TokenType.RBRACKET, "]")
                continue
            if ch == ",":
                self._emit_single(TokenType.COMMA, ",")
                continue
            if ch == ";":
                self._emit_single(TokenType.SEMI, ";")
                continue
            if ch == "?":
                self._emit_single(TokenType.QUESTION, "?")
                continue
            if ch == ":":
                self._emit_single(TokenType.COLON, ":")
                continue
            if ch == ".":
                if self._peek(1) == ".":
                    self._emit_double(TokenType.DOTDOT, "..")
                else:
                    self._emit_single(TokenType.DOT, ".")
                continue
            if ch == "+":
                if self._peek(1) == "=":
                    self._emit_double(TokenType.PLUS_ASSIGN, "+=")
                else:
                    self._emit_single(TokenType.PLUS, "+")
                continue
            if ch == "*":
                if self._peek(1) == "*":
                    self._emit_double(TokenType.DOUBLE_STAR, "**")
                elif self._peek(1) == "=":
                    self._emit_double(TokenType.STAR_ASSIGN, "*=")
                else:
                    self._emit_single(TokenType.STAR, "*")
                continue
            if ch == "/":
                if self._peek(1) == "/":
                    self._emit_double(TokenType.DOUBLE_SLASH, "//")
                elif self._peek(1) == "=":
                    self._emit_double(TokenType.SLASH_ASSIGN, "/=")
                else:
                    self._emit_single(TokenType.SLASH, "/")
                continue
            if ch == "%":
                self._emit_single(TokenType.PERCENT, "%")
                continue
            if ch == "=":
                if self._peek(1) == "=":
                    self._emit_double(TokenType.EQ, "==")
                elif self._peek(1) == ">":
                    self._emit_double(TokenType.ARROW, "=>")
                else:
                    self._emit_single(TokenType.ASSIGN, "=")
                continue
            if ch == "!" and self._peek(1) == "=":
                self._emit_double(TokenType.NE, "!=")
                continue
            if ch == ">":
                if self._peek(1) == "=":
                    self._emit_double(TokenType.GE, ">=")
                else:
                    self._emit_single(TokenType.GT, ">")
                continue
            if ch == "<":
                if self._peek(1) == "=":
                    self._emit_double(TokenType.LE, "<=")
                else:
                    self._emit_single(TokenType.LT, "<")
                continue

            if ch in ('"', "'"):
                self._scan_forbidden_raw_string(ch)
                continue

            if ch == "-":
                if self._peek(1) == "=":
                    self._emit_double(TokenType.MINUS_ASSIGN, "-=")
                elif (
                    _is_ascii_digit(self._peek(1))
                    and self._last_significant_token_type() not in _VALUE_END_TOKENS
                ):
                    self._scan_number()
                else:
                    self._emit_single(TokenType.MINUS, "-")
                continue

            if _is_ascii_digit(ch):
                self._scan_number()
                continue

            if ch in ("N", "n") and self._peek(1) == '"':
                self._scan_n_literal()
                continue

            if _is_ascii_upper(ch):
                self._scan_upper_word()
                continue

            if _is_ascii_lower(ch) or ch == "_":
                self._scan_ident()
                continue

            start_line, start_col = self._line, self._col
            self._advance()
            self._add_error(
                "LEX010",
                f"Unerwartetes Zeichen {ch!r}.",
                start_line,
                start_col,
                1,
                hint="Verwende ausschließlich gültige Qodely-Cheap-Befehle (A–M / a–m), N\"...\"/n\"...\", Zahlen, Bezeichner oder Trennzeichen.",
            )

        self._tokens.append(
            Token(
                type=TokenType.EOF,
                value="",
                span=SourceSpan(line=self._line, column=self._col, length=0),
            )
        )
        return self._tokens, self._diagnostics

    def _peek(self, offset: int = 0) -> str:
        idx = self._pos + offset
        if idx < self._length:
            return self._source[idx]
        return ""

    def _advance(self) -> str:
        ch = self._source[self._pos]
        self._pos += 1
        if ch == "\n":
            self._line += 1
            self._col = 1
        else:
            self._col += 1
        return ch

    def _skip_whitespace(self) -> None:
        while self._pos < self._length:
            ch = self._source[self._pos]
            if ch == "\r":
                self._pos += 1
                if self._pos < self._length and self._source[self._pos] == "\n":
                    self._pos += 1
                self._line += 1
                self._col = 1
            elif ch == "\n":
                self._pos += 1
                self._line += 1
                self._col = 1
            elif ch in (" ", "\t"):
                self._pos += 1
                self._col += 1
            else:
                break

    def _emit_single(self, token_type: TokenType, text: str) -> None:
        span = SourceSpan(line=self._line, column=self._col, length=1)
        self._advance()
        self._tokens.append(Token(type=token_type, value=text, span=span))

    def _emit_double(self, token_type: TokenType, text: str) -> None:
        span = SourceSpan(line=self._line, column=self._col, length=2)
        self._advance()
        self._advance()
        self._tokens.append(Token(type=token_type, value=text, span=span))

    def _last_significant_token_type(self) -> TokenType | None:
        for tok in reversed(self._tokens):
            if tok.type != TokenType.COMMENT:
                return tok.type
        return None

    def _add_error(
        self,
        code: str,
        message: str,
        line: int,
        column: int,
        length: int,
        *,
        hint: str | None = None,
    ) -> None:
        self._diagnostics.append(
            Diagnostic(
                code=code,
                severity="error",
                message=message,
                line=line,
                column=column,
                length=max(1, length),
                hint=hint,
            )
        )

    def _scan_comment(self) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos
        while self._pos < self._length and self._source[self._pos] not in ("\n", "\r"):
            self._advance()
        text = self._source[start_pos : self._pos]
        self._tokens.append(
            Token(
                type=TokenType.COMMENT,
                value=text,
                span=SourceSpan(line=start_line, column=start_col, length=len(text)),
            )
        )

    def _scan_forbidden_raw_string(self, quote: str) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos
        self._advance()  # öffnendes Anführungszeichen
        while self._pos < self._length:
            ch = self._source[self._pos]
            if ch in ("\n", "\r"):
                break
            if ch == "\\" and self._pos + 1 < self._length and self._source[self._pos + 1] not in ("\n", "\r"):
                self._advance()
                self._advance()
                continue
            self._advance()
            if ch == quote:
                break
        raw_len = self._pos - start_pos
        self._add_error(
            "LEX001",
            f"Rohstring ohne N-Präfix ist in Qodely-Cheap nicht erlaubt ({self._source[start_pos:self._pos]}).",
            start_line,
            start_col,
            raw_len,
            hint='Verwende N"..." für alle Namen- und Textliterale.',
        )

    def _scan_n_literal(self) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos
        self._advance()  # 'N'
        self._advance()  # '"'

        chars: list[str] = []
        closed = False
        while self._pos < self._length:
            ch = self._source[self._pos]
            if ch in ("\n", "\r"):
                break
            if ch == '"':
                self._advance()
                closed = True
                break
            if ch == "\\":
                esc_line, esc_col = self._line, self._col
                self._advance()
                if self._pos >= self._length or self._source[self._pos] in ("\n", "\r"):
                    self._add_error(
                        "LEX009",
                        'Unvollständige Escape-Sequenz am Ende eines N"..."-Literals.',
                        esc_line,
                        esc_col,
                        1,
                        hint='Schließe das Literal sauber mit einem abschließenden " ab.',
                    )
                    return
                esc_char = self._advance()
                mapped = _ESCAPE_MAP.get(esc_char)
                if mapped is None:
                    self._add_error(
                        "LEX004",
                        f"Unbekannte Escape-Sequenz '\\{esc_char}' in N\"...\"-Literal.",
                        esc_line,
                        esc_col,
                        2,
                        hint='Erlaubte Escapes sind \\", \\\\, \\n, \\t und \\r.',
                    )
                    chars.append(esc_char)
                else:
                    chars.append(mapped)
                continue
            chars.append(self._advance())

        if not closed:
            raw_len = self._pos - start_pos
            self._add_error(
                "LEX003",
                'Ungeschlossenes N"..."-Literal (schließendes Anführungszeichen fehlt).',
                start_line,
                start_col,
                raw_len,
                hint='Beende jedes N"..."-Literal in derselben Zeile mit ".',
            )
            return

        total_len = self._pos - start_pos
        self._tokens.append(
            Token(
                type=TokenType.N_LITERAL,
                value="".join(chars),
                span=SourceSpan(line=start_line, column=start_col, length=total_len),
            )
        )

    def _scan_number(self) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos

        if self._source[self._pos] == "-":
            if not _is_ascii_digit(self._peek(1)):
                self._advance()
                self._add_error(
                    "LEX008",
                    "Unerwartetes Minuszeichen '-' ohne nachfolgende Ziffer.",
                    start_line,
                    start_col,
                    1,
                    hint="Nutze K2(a, b) für Subtraktion oder K8(x) für Negation; negative Zahlen direkt ohne Leerzeichen wie -5.",
                )
                return
            self._advance()

        while self._pos < self._length and _is_ascii_digit(self._source[self._pos]):
            self._advance()

        if self._pos < self._length and self._source[self._pos] == "." and self._peek(1) != ".":
            if not _is_ascii_digit(self._peek(1)):
                self._advance()
                raw = self._source[start_pos : self._pos]
                self._add_error(
                    "LEX008",
                    f"Ungültiges Zahlenliteral '{raw}': Nach dem Dezimalpunkt fehlt mindestens eine Ziffer.",
                    start_line,
                    start_col,
                    len(raw),
                    hint="Schreibe Gleitkommazahlen vollständig, z. B. 3.0 oder 3.14.",
                )
                return
            self._advance()  # '.'
            while self._pos < self._length and _is_ascii_digit(self._source[self._pos]):
                self._advance()
            # Zweiter Dezimalpunkt wie 1.2.3 abfangen
            if self._pos < self._length and self._source[self._pos] == ".":
                while self._pos < self._length and (
                    _is_ascii_digit(self._source[self._pos]) or self._source[self._pos] == "."
                ):
                    self._advance()
                raw = self._source[start_pos : self._pos]
                self._add_error(
                    "LEX008",
                    f"Ungültiges Zahlenliteral '{raw}' mit mehreren Dezimalpunkten.",
                    start_line,
                    start_col,
                    len(raw),
                )
                return

        if self._pos < self._length and (
            _is_ascii_lower(self._source[self._pos])
            or _is_ascii_upper(self._source[self._pos])
            or self._source[self._pos] == "_"
        ):
            while self._pos < self._length and _is_word_char(self._source[self._pos]):
                self._advance()
            raw = self._source[start_pos : self._pos]
            self._add_error(
                "LEX008",
                f"Ungültiges Zahlenliteral '{raw}': Direkt angehängte Buchstaben oder Unterstriche sind nicht erlaubt.",
                start_line,
                start_col,
                len(raw),
            )
            return

        raw = self._source[start_pos : self._pos]
        self._tokens.append(
            Token(
                type=TokenType.NUMBER,
                value=raw,
                span=SourceSpan(line=start_line, column=start_col, length=len(raw)),
            )
        )

    def _scan_upper_word(self) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos
        while self._pos < self._length and _is_word_char(self._source[self._pos]):
            self._advance()
        word = self._source[start_pos : self._pos]
        span = SourceSpan(line=start_line, column=start_col, length=len(word))

        if word in ("True", "False"):
            self._tokens.append(Token(type=TokenType.BOOL, value=word, span=span))
            return

        if word == "None":
            self._tokens.append(Token(type=TokenType.NONE, value=word, span=span))
            return

        first = word[0]
        rest = word[1:]

        # Attributzugriff nach '.' (z. B. obj.F) bleibt immer Bezeichner
        if self._last_significant_token_type() == TokenType.DOT:
            self._tokens.append(Token(type=TokenType.IDENT, value=word, span=span))
            return

        # N(...) oder N1 / N0 oder alleinstehendes N explizit abweisen
        if first == "N":
            if word == "N" and self._peek(0) == "(":
                self._add_error(
                    "LEX002",
                    "Ungültige Schreibweise 'N(...)': N ist kein Befehl und steht niemals für Zahlen.",
                    start_line,
                    start_col,
                    len(word) + 1,
                    hint='Schreibe Namen und Text als N"..." und Zahlen direkt als 10 oder 3.14.',
                )
                return
            if rest and rest.isdigit():
                self._add_error(
                    "LEX002",
                    f"Ungültige Befehls-ID '{word}': Klasse N existiert nur als Literal N\"...\" für Namen und Text.",
                    start_line,
                    start_col,
                    len(word),
                    hint='Verwende N"..." für Namen/Text oder Befehle der Klassen A–M.',
                )
                return
            if not rest:
                self._add_error(
                    "LEX002",
                    f"Ungültige N-Schreibweise '{word}'.",
                    start_line,
                    start_col,
                    len(word),
                    hint='Nutze N"..." für Namen/Text oder exakt "None" für das None-Literal.',
                )
                return
            # Großgeschriebener Bezeichner mit N-Anfang (z. B. NameError, Node)
            self._tokens.append(Token(type=TokenType.IDENT, value=word, span=span))
            return

        # 1-Buchstaben-Kürzel für Top-Befehle (A–M -> A1–M1, P -> F1, R -> E2, Q -> C2, O -> C3, W -> D2)
        if not rest and first in _SINGLE_LETTER_COMMAND_MAP:
            mapped = _SINGLE_LETTER_COMMAND_MAP[first]
            self._tokens.append(Token(type=TokenType.COMMAND, value=mapped, span=span))
            return

        # Gültige Klasse A–M + Ziffern
        if first in _VALID_COMMAND_CLASSES and rest and rest.isdigit():
            if rest[0] == "0":
                self._add_error(
                    "LEX006",
                    f"Ungültige Befehlsnummer in '{word}': Befehlsnummern beginnen bei 1 ohne führende Null.",
                    start_line,
                    start_col,
                    len(word),
                    hint=f"Nutze z. B. '{first}1' statt '{word}'.",
                )
                return
            self._tokens.append(Token(type=TokenType.COMMAND, value=word, span=span))
            return

        # Unbekannte Klasse O–Z + Ziffern (z. B. Z1)
        if rest and rest.isdigit():
            self._add_error(
                "LEX005",
                f"Unbekannte Befehlsklasse '{first}' in '{word}'.",
                start_line,
                start_col,
                len(word),
                hint="Gültige Befehlsklassen sind ausschließlich A bis M (sowie N\"...\" für Namen/Text).",
            )
            return

        # Großgeschriebener Bezeichner mit mindestens einem Buchstaben/Unterstrich nach dem 1. Zeichen
        if rest:
            self._tokens.append(Token(type=TokenType.IDENT, value=word, span=span))
            return

        self._add_error(
            "LEX007",
            f"Ungültiges Großbuchstaben-Token '{word}'.",
            start_line,
            start_col,
            len(word),
            hint='Befehle folgen [A-Ma-m][1-9][0-9]* oder 1-Buchstaben-Kürzeln (A–M, P, R, Q, O, W); Strings nutzen N"..."/n"...".',
        )

    def _scan_ident(self) -> None:
        start_line, start_col = self._line, self._col
        start_pos = self._pos
        while self._pos < self._length and _is_word_char(self._source[self._pos]):
            self._advance()
        word = self._source[start_pos : self._pos]
        span = SourceSpan(line=start_line, column=start_col, length=len(word))

        # Kleingeschriebene Befehls-Kürzel [a-m][1-9][0-9]* (z. B. b3 == B3),
        # außer unmittelbar nach '.' (Attributzugriff wie obj.b3 bleibt Bezeichner).
        first_upper = word[0].upper()
        rest = word[1:]
        if (
            first_upper in _VALID_COMMAND_CLASSES
            and rest
            and rest.isdigit()
            and rest[0] != "0"
            and self._last_significant_token_type() != TokenType.DOT
        ):
            self._tokens.append(
                Token(type=TokenType.COMMAND, value=f"{first_upper}{rest}", span=span)
            )
            return

        tok_type = _KEYWORD_OPERATORS.get(word, TokenType.IDENT)
        self._tokens.append(
            Token(
                type=tok_type,
                value=word,
                span=span,
            )
        )


def tokenize(source: str) -> tuple[list[Token], list[Diagnostic]]:
    """Tokenisiert Qodely-Cheap-Quelltext deterministisch in (tokens, diagnostics)."""
    return Lexer(source).tokenize()
