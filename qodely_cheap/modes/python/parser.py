"""Rekursiver Descent-Parser mit Error-Recovery für Qodely-Cheap (Python-Modus)."""

from __future__ import annotations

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
from .tokens import Token, TokenType

_COMPARISON_TOKENS: dict[TokenType, str] = {
    TokenType.EQ: "==",
    TokenType.NE: "!=",
    TokenType.LT: "<",
    TokenType.LE: "<=",
    TokenType.GT: ">",
    TokenType.GE: ">=",
    TokenType.KW_IN: "in",
}

_CHAIN_CONTINUATIONS: dict[str, frozenset[str]] = {
    "C1": frozenset({"C2", "C3"}),
    "I1": frozenset({"I2", "I3", "I4"}),
}


class Parser:
    """Rekursiver Descent-Parser für die Qodely-Cheap-Grammatik (PAR001–PAR010)."""

    def __init__(self, tokens: list[Token]) -> None:
        self._tokens = tokens
        self._pos = 0
        self._diagnostics: list[Diagnostic] = []

    def parse(self) -> tuple[Program, list[Diagnostic]]:
        """Parst die gesamte Token-Folge in einen Program-AST und liefert (program, diagnostics)."""
        start_span = self._current().span if self._tokens else SourceSpan(1, 1, 0)
        statements: list[StmtNode] = []

        while not self._at_eof():
            tok = self._current()
            if tok.type == TokenType.COMMENT:
                statements.append(self._parse_comment())
                continue
            if tok.type == TokenType.SEMI:
                # Überflüssiges Semikolon tolerant überspringen
                self._advance()
                continue
            if tok.type == TokenType.RBRACE:
                self._add_error(
                    "PAR008",
                    "Unerwartete schließende Blockklammer '}' ohne zugehörige öffnende '{'.",
                    tok.span,
                )
                self._advance()
                continue
            if tok.type == TokenType.LPAREN:
                self._add_error(
                    "PAR009",
                    "Unerwartete öffnende Klammer '(' außerhalb eines Befehlsaufrufs.",
                    tok.span,
                    hint="Klammern dürfen nur direkt hinter einer Befehls-ID (z. B. F1(...)) stehen.",
                )
                self._synchronize_statement()
                continue
            if tok.type == TokenType.COMMAND:
                stmt = self._parse_statement()
                statements.append(stmt)
                continue
            if tok.type == TokenType.IDENT:
                call_stmt = self._parse_ident_statement(in_block=False)
                if call_stmt is not None:
                    statements.append(call_stmt)
                continue

            self._add_error(
                "PAR001",
                f"Unerwartetes Token '{tok.value}' ({tok.type.value}) auf Anweisungsebene.",
                tok.span,
                hint="Jede Anweisung muss mit einer Befehls-ID (A1–M10), einem direkten Aufruf oder einem Kommentar (# ...) beginnen.",
            )
            self._synchronize_statement()

        return Program(statements=statements, span=start_span), self._diagnostics

    def parse_expression(self) -> tuple[ExprNode | None, list[Diagnostic]]:
        """Parst einen einzelnen Ausdruck (z. B. aus {expr}-Interpolation in N\"...\")."""
        expr = self._parse_expr()
        if not self._at_eof():
            tok = self._current()
            self._add_error(
                "PAR006",
                f"Unerwartetes Token '{tok.value or tok.type.value}' nach Ausdruck.",
                tok.span,
            )
        return expr, self._diagnostics

    def _current(self) -> Token:
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return self._tokens[-1]

    def _peek(self, offset: int = 1) -> Token:
        idx = self._pos + offset
        if idx < len(self._tokens):
            return self._tokens[idx]
        return self._tokens[-1]

    def _at_eof(self) -> bool:
        return self._current().type == TokenType.EOF

    def _advance(self) -> Token:
        tok = self._current()
        if tok.type != TokenType.EOF:
            self._pos += 1
        return tok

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

    def _parse_comment(self) -> CommentNode:
        tok = self._advance()
        return CommentNode(text=tok.value, span=tok.span)

    def _parse_ident_statement(self, *, in_block: bool) -> CallExpr | None:
        start_tok = self._current()
        expr = self._parse_postfix_expr()
        if isinstance(expr, CallExpr):
            if self._current().type == TokenType.SEMI:
                self._advance()
            return expr
        context = "innerhalb eines Blocks" if in_block else "auf Anweisungsebene"
        self._add_error(
            "PAR001",
            f"Unerwarteter Ausdruck beginnend mit '{start_tok.value}' {context}.",
            start_tok.span,
            hint="Zulässig sind Befehle (A–M), direkte Funktions-/Methodenaufrufe (z. B. obj.methode(...)) oder Kommentare.",
        )
        if self._current().type == TokenType.SEMI:
            self._advance()
        elif self._current().type not in (
            TokenType.COMMAND,
            TokenType.COMMENT,
            TokenType.RBRACE,
            TokenType.EOF,
        ):
            self._synchronize_statement()
        return None

    def _parse_statement(self) -> CommandCall | ChainedCommand:
        head = self._parse_command_call(allow_block=True)

        # Prüfe auf Kettenklauseln (C1 -> C2/C3, I1 -> I2/I3/I4), auch über Zeilenumbrüche/Kommentare hinweg
        clauses: list[CommandCall] = []
        allowed_continuations = _CHAIN_CONTINUATIONS.get(head.command_id)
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

    def _parse_command_call(self, *, allow_block: bool) -> CommandCall:
        cmd_tok = self._advance()
        args: list[ExprNode] = []
        has_parens = False

        if self._current().type == TokenType.LPAREN:
            has_parens = True
            args = self._parse_arg_list()

        block: list[StmtNode] | None = None
        if self._current().type == TokenType.LBRACE:
            if not allow_block:
                brace_tok = self._current()
                self._add_error(
                    "PAR007",
                    f"Code-Block '{{ ... }}' ist bei Befehl '{cmd_tok.value}' in Ausdrucksposition nicht erlaubt.",
                    brace_tok.span,
                    hint="Blöcke dürfen ausschließlich an Anweisungen auf Statement-Ebene stehen.",
                )
                # Block dennoch konsumieren für saubere Error-Recovery
                block = self._parse_block()
            else:
                block = self._parse_block()

        return CommandCall(
            command_id=cmd_tok.value,
            args=args,
            block=block,
            span=cmd_tok.span,
            has_parens=has_parens,
        )

    def _parse_arg_list(self) -> list[ExprNode]:
        lparen = self._advance()  # '('
        args: list[ExprNode] = []

        if self._current().type == TokenType.RPAREN:
            self._advance()
            return args

        while not self._at_eof():
            if self._current().type == TokenType.COMMA:
                comma_tok = self._advance()
                self._add_error(
                    "PAR004",
                    "Unerwartetes Komma ',' ohne vorangehendes Argument in Parameterliste.",
                    comma_tok.span,
                )
                if self._current().type == TokenType.RPAREN:
                    self._advance()
                    return args
                continue

            expr = self._parse_expr()
            if expr is not None:
                args.append(expr)

            tok = self._current()
            if tok.type == TokenType.COMMA:
                comma_tok = self._advance()
                if self._current().type == TokenType.RPAREN:
                    self._add_error(
                        "PAR004",
                        "Überzähliges Komma ',' vor schließender Klammer ')'.",
                        comma_tok.span,
                    )
                    self._advance()
                    return args
                continue

            if tok.type == TokenType.RPAREN:
                self._advance()
                return args

            if tok.type in (TokenType.EOF, TokenType.LBRACE, TokenType.RBRACE, TokenType.SEMI):
                self._add_error(
                    "PAR002",
                    "Fehlende schließende Klammer ')' in Parameterliste.",
                    lparen.span,
                    hint="Prüfe, ob alle geöffneten '(' sauber mit ')' geschlossen sind.",
                )
                return args

            self._add_error(
                "PAR005",
                f"Fehlendes Komma ',' oder schließende Klammer ')' vor '{tok.value}'.",
                tok.span,
                hint="Trenne Argumente in Parameterlisten mit ','.",
            )
            self._synchronize_arg_list()
            if self._current().type == TokenType.COMMA:
                self._advance()
                continue
            if self._current().type == TokenType.RPAREN:
                self._advance()
                return args
            return args

        self._add_error(
            "PAR002",
            "Fehlende schließende Klammer ')' vor Dateiende.",
            lparen.span,
        )
        return args

    def _parse_expr(self) -> ExprNode | None:
        return self._parse_or_expr()

    def _parse_or_expr(self) -> ExprNode | None:
        left = self._parse_and_expr()
        if left is None:
            return None
        while self._current().type == TokenType.KW_OR:
            self._advance()
            right = self._parse_and_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op="or", right=right, span=left.span)
        return left

    def _parse_and_expr(self) -> ExprNode | None:
        left = self._parse_not_expr()
        if left is None:
            return None
        while self._current().type == TokenType.KW_AND:
            self._advance()
            right = self._parse_not_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op="and", right=right, span=left.span)
        return left

    def _parse_not_expr(self) -> ExprNode | None:
        if self._current().type == TokenType.KW_NOT:
            tok = self._advance()
            operand = self._parse_not_expr()
            if operand is None:
                return None
            return UnaryOpExpr(op="not", operand=operand, span=tok.span)
        return self._parse_comparison_expr()

    def _parse_comparison_expr(self) -> ExprNode | None:
        left = self._parse_add_expr()
        if left is None:
            return None
        while True:
            tok = self._current()
            op: str | None = _COMPARISON_TOKENS.get(tok.type)
            if op is not None:
                self._advance()
            elif tok.type == TokenType.KW_NOT and self._peek(1).type == TokenType.KW_IN:
                self._advance()
                self._advance()
                op = "not in"
            elif tok.type == TokenType.KW_IS:
                self._advance()
                if self._current().type == TokenType.KW_NOT:
                    self._advance()
                    op = "is not"
                else:
                    op = "is"
            else:
                break

            right = self._parse_add_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op=op, right=right, span=left.span)
        return left

    def _parse_add_expr(self) -> ExprNode | None:
        left = self._parse_mul_expr()
        if left is None:
            return None
        while self._current().type in (TokenType.PLUS, TokenType.MINUS):
            op_tok = self._advance()
            right = self._parse_mul_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op=op_tok.value, right=right, span=left.span)
        return left

    def _parse_mul_expr(self) -> ExprNode | None:
        left = self._parse_unary_expr()
        if left is None:
            return None
        while self._current().type in (
            TokenType.STAR,
            TokenType.SLASH,
            TokenType.DOUBLE_SLASH,
            TokenType.PERCENT,
        ):
            op_tok = self._advance()
            right = self._parse_unary_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op=op_tok.value, right=right, span=left.span)
        return left

    def _parse_unary_expr(self) -> ExprNode | None:
        if self._current().type == TokenType.MINUS:
            tok = self._advance()
            operand = self._parse_unary_expr()
            if operand is None:
                return None
            return UnaryOpExpr(op="-", operand=operand, span=tok.span)
        return self._parse_power_expr()

    def _parse_power_expr(self) -> ExprNode | None:
        left = self._parse_postfix_expr()
        if left is None:
            return None
        if self._current().type == TokenType.DOUBLE_STAR:
            self._advance()
            right = self._parse_unary_expr()
            if right is None:
                return left
            return BinaryOpExpr(left=left, op="**", right=right, span=left.span)
        return left

    def _parse_postfix_expr(self) -> ExprNode | None:
        expr = self._parse_primary_expr()
        if expr is None:
            return None
        while True:
            tok = self._current()
            if tok.type == TokenType.DOT:
                dot_tok = self._advance()
                attr_tok = self._current()
                if attr_tok.type != TokenType.IDENT:
                    self._add_error(
                        "PAR006",
                        f"Erwartete Attributname nach '.', erhalten: '{attr_tok.value or attr_tok.type.value}'.",
                        dot_tok.span,
                        hint="Schreibe Attributzugriffe als objekt.attribut (z. B. self.stand).",
                    )
                    break
                self._advance()
                expr = AttrAccessExpr(obj=expr, attr=attr_tok.value, span=expr.span)
                continue
            if tok.type == TokenType.LPAREN:
                args = self._parse_arg_list()
                expr = CallExpr(callee=expr, args=args, span=expr.span)
                continue
            break
        return expr

    def _parse_primary_expr(self) -> ExprNode | None:
        tok = self._current()

        if tok.type == TokenType.COMMAND:
            return self._parse_command_call(allow_block=False)

        if tok.type == TokenType.N_LITERAL:
            self._advance()
            return NLiteral(value=tok.value, span=tok.span)

        if tok.type == TokenType.NUMBER:
            self._advance()
            num_val: int | float = float(tok.value) if "." in tok.value else int(tok.value)
            return NumberLiteral(raw=tok.value, value=num_val, span=tok.span)

        if tok.type == TokenType.BOOL:
            self._advance()
            return BoolLiteral(value=(tok.value == "True"), span=tok.span)

        if tok.type == TokenType.NONE:
            self._advance()
            return NoneLiteral(span=tok.span)

        if tok.type == TokenType.IDENT:
            self._advance()
            return IdentExpr(name=tok.value, span=tok.span)

        if tok.type == TokenType.LPAREN:
            lparen = self._advance()
            inner = self._parse_expr()
            if self._current().type == TokenType.RPAREN:
                self._advance()
            else:
                self._add_error(
                    "PAR002",
                    "Fehlende schließende Klammer ')' für gruppierten Ausdruck.",
                    lparen.span,
                    hint="Schließe jeden geklammerten Ausdruck mit ')'.",
                )
            return inner

        self._add_error(
            "PAR006",
            f"Ungültiger Ausdruck: unerwartetes Token '{tok.value or tok.type.value}' in Argumentposition.",
            tok.span,
            hint='Erlaubt sind Befehle (A–M), N"...", Zahlen, True/False, None, Bezeichner, Aufrufe oder geklammerte Ausdrücke.',
        )
        if tok.type not in (TokenType.EOF, TokenType.RPAREN, TokenType.COMMA, TokenType.RBRACE, TokenType.LBRACE, TokenType.SEMI):
            self._advance()
        return None

    def _parse_block(self) -> list[StmtNode]:
        lbrace = self._advance()  # '{'
        body: list[StmtNode] = []

        while not self._at_eof() and self._current().type != TokenType.RBRACE:
            tok = self._current()
            if tok.type == TokenType.COMMENT:
                body.append(self._parse_comment())
                continue
            if tok.type == TokenType.SEMI:
                self._advance()
                continue
            if tok.type == TokenType.LPAREN:
                self._add_error(
                    "PAR009",
                    "Unerwartete öffnende Klammer '(' im Block ohne vorangehenden Befehl.",
                    tok.span,
                )
                self._synchronize_statement()
                continue
            if tok.type == TokenType.COMMAND:
                body.append(self._parse_statement())
                continue
            if tok.type == TokenType.IDENT:
                call_stmt = self._parse_ident_statement(in_block=True)
                if call_stmt is not None:
                    body.append(call_stmt)
                continue

            self._add_error(
                "PAR001",
                f"Unerwartetes Token '{tok.value}' ({tok.type.value}) innerhalb eines Blocks.",
                tok.span,
                hint="Innerhalb von '{ ... }' sind nur Befehlsanweisungen, direkte Aufrufe oder Kommentare zulässig.",
            )
            self._synchronize_statement()

        if self._current().type == TokenType.RBRACE:
            self._advance()
        else:
            self._add_error(
                "PAR003",
                "Fehlende schließende Blockklammer '}' vor Dateiende.",
                lbrace.span,
                hint="Prüfe, ob jeder geöffnete '{'-Block mit '}' geschlossen ist.",
            )

        return body

    def _synchronize_statement(self) -> None:
        """Springt nach einem Syntaxfehler bis zum nächsten wahrscheinlichen Satzbeginn."""
        if not self._at_eof():
            self._advance()
        while not self._at_eof():
            tok = self._current()
            if tok.type in (TokenType.COMMAND, TokenType.COMMENT, TokenType.RBRACE):
                return
            if tok.type == TokenType.SEMI:
                self._advance()
                return
            self._advance()

    def _synchronize_arg_list(self) -> None:
        """Springt innerhalb einer Parameterliste bis zum nächsten Trenn- oder Endtoken."""
        while not self._at_eof():
            tok = self._current()
            if tok.type in (
                TokenType.COMMA,
                TokenType.RPAREN,
                TokenType.LBRACE,
                TokenType.RBRACE,
                TokenType.SEMI,
            ):
                return
            self._advance()


def parse(tokens: list[Token]) -> tuple[Program, list[Diagnostic]]:
    """Parst eine Token-Folge deterministisch in (Program, diagnostics)."""
    return Parser(tokens).parse()


def parse_expression(tokens: list[Token]) -> tuple[ExprNode | None, list[Diagnostic]]:
    """Parst eine Token-Folge deterministisch als einzelnen Ausdruck."""
    return Parser(tokens).parse_expression()
