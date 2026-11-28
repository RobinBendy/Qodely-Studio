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
    RangeExpr,
    SliceExpr,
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

_ASSIGN_TOKENS: frozenset[TokenType] = frozenset(
    {
        TokenType.ASSIGN,
        TokenType.PLUS_ASSIGN,
        TokenType.MINUS_ASSIGN,
        TokenType.STAR_ASSIGN,
        TokenType.SLASH_ASSIGN,
    }
)

_COMPOUND_INDEX_OPS: dict[TokenType, str] = {
    TokenType.PLUS_ASSIGN: "+",
    TokenType.MINUS_ASSIGN: "-",
    TokenType.STAR_ASSIGN: "*",
    TokenType.SLASH_ASSIGN: "/",
}

# Befehle mit Code-Block, die auf Statement-Ebene auch ohne '(' ... ')' Argumente akzeptieren
_PAREN_FREE_BLOCK_COMMANDS: frozenset[str] = frozenset(
    {"C1", "C2", "D1", "D2", "D3", "E1", "M1", "I2"}
)

# Anweisungsbefehle ohne Code-Block, die Argumente auf derselben Zeile ohne '(' ... ')' akzeptieren
_PAREN_FREE_STMT_COMMANDS: frozenset[str] = frozenset(
    {"F1", "F2", "F6", "E2", "E4", "I5", "A1", "A3", "A4", "A5", "A6", "A7", "J1", "J2", "J3", "J4"}
)

# Im JavaScript- und Java-Modus sind zusätzlich I4 (throw), F3 und F4 klammerlose Statements
_PAREN_FREE_STMT_COMMANDS_JS_JAVA: frozenset[str] = _PAREN_FREE_STMT_COMMANDS | frozenset(
    {"I4", "F3", "F4"}
)


class Parser:
    """Rekursiver Descent-Parser für die Qodely-Cheap-Grammatik (PAR001–PAR010)."""

    _MODE: str = "python"

    def __init__(self, tokens: list[Token], *, mode: str | None = None) -> None:
        self._tokens = tokens
        self._pos = 0
        self._diagnostics: list[Diagnostic] = []
        self._in_paren_free_block_header = False
        if mode is not None:
            self._MODE = mode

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
                hint="Jede Anweisung muss mit einer Befehls-ID (A1–M10 / 1-Buchstaben-Kürzel), einer Zuweisung (x = ...), einem Aufruf oder einem Kommentar (# ...) beginnen.",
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

    def _desugar_assignment(
        self,
        target: ExprNode,
        op_tok: Token,
        value: ExprNode,
    ) -> CommandCall | None:
        """Übersetzt kompakte Zuweisungen (`x=1`, `x+=2`, `xs[0]=9`) deterministisch in kanonische AST-Befehle."""
        # Index-Zuweisung (inkl. Verbundoperatoren +=, -=, *=, /=):
        # xs[i] = val / xs[i] += val -> G6 (Python/Java) bzw. G5 (JavaScript)
        if (
            isinstance(target, CommandCall)
            and target.command_id in ("G5", "G4")
            and len(target.args) == 2
        ):
            set_cmd = "G5" if self._MODE == "javascript" else "G6"
            if op_tok.type == TokenType.ASSIGN:
                rhs_val = value
            else:
                bin_op = _COMPOUND_INDEX_OPS[op_tok.type]
                rhs_val = BinaryOpExpr(left=target, op=bin_op, right=value, span=op_tok.span)
            return CommandCall(
                command_id=set_cmd,
                args=[target.args[0], target.args[1], rhs_val],
                block=None,
                span=target.span,
                has_parens=True,
            )

        if not isinstance(target, (IdentExpr, AttrAccessExpr)):
            self._add_error(
                "PAR001",
                "Ungültiges Zuweisungsziel vor Zuweisungsoperator.",
                op_tok.span,
                hint="Zulässige Ziele sind Variablen (x = ...), Attribute (self.a = ...) oder Indizes (xs[0] = ...).",
            )
            return None

        if self._MODE == "javascript":
            if op_tok.type == TokenType.ASSIGN:
                if isinstance(target, AttrAccessExpr):
                    return CommandCall(
                        command_id="M4",
                        args=[target.obj, NLiteral(value=target.attr, span=target.span), value],
                        block=None,
                        span=target.span,
                        has_parens=True,
                    )
                cmd_id = "B1"
            elif op_tok.type == TokenType.PLUS_ASSIGN:
                cmd_id = "B3"
            elif op_tok.type == TokenType.MINUS_ASSIGN:
                cmd_id = "B4"
            elif op_tok.type == TokenType.STAR_ASSIGN:
                cmd_id = "B5"
            else:
                # /= im JS-Modus: target = target / value
                div_expr = BinaryOpExpr(left=target, op="/", right=value, span=op_tok.span)
                if isinstance(target, AttrAccessExpr):
                    return CommandCall(
                        command_id="M4",
                        args=[target.obj, NLiteral(value=target.attr, span=target.span), div_expr],
                        block=None,
                        span=target.span,
                        has_parens=True,
                    )
                return CommandCall(
                    command_id="B1",
                    args=[target, div_expr],
                    block=None,
                    span=target.span,
                    has_parens=True,
                )
        elif self._MODE == "java":
            if op_tok.type == TokenType.ASSIGN:
                if isinstance(target, AttrAccessExpr):
                    return CommandCall(
                        command_id="M5",
                        args=[target.obj, NLiteral(value=target.attr, span=target.span), value],
                        block=None,
                        span=target.span,
                        has_parens=True,
                    )
                cmd_id = "B1"
            elif op_tok.type == TokenType.PLUS_ASSIGN:
                cmd_id = "B4"
            elif op_tok.type == TokenType.MINUS_ASSIGN:
                cmd_id = "B5"
            elif op_tok.type == TokenType.STAR_ASSIGN:
                cmd_id = "B6"
            else:
                cmd_id = "B7"
        else:
            py_map = {
                TokenType.ASSIGN: "B1",
                TokenType.PLUS_ASSIGN: "B2",
                TokenType.MINUS_ASSIGN: "B3",
                TokenType.STAR_ASSIGN: "B4",
                TokenType.SLASH_ASSIGN: "B5",
            }
            cmd_id = py_map[op_tok.type]

        return CommandCall(
            command_id=cmd_id,
            args=[target, value],
            block=None,
            span=target.span,
            has_parens=True,
        )

    def _parse_ident_statement(self, *, in_block: bool) -> CallExpr | CommandCall | None:
        start_tok = self._current()
        expr = self._parse_postfix_expr()
        if expr is not None and self._current().type in _ASSIGN_TOKENS:
            op_tok = self._advance()
            rhs = self._parse_expr()
            if self._current().type == TokenType.SEMI:
                self._advance()
            if rhs is None:
                return None
            return self._desugar_assignment(expr, op_tok, rhs)

        if isinstance(expr, CallExpr):
            if self._current().type == TokenType.SEMI:
                self._advance()
            return expr
        context = "innerhalb eines Blocks" if in_block else "auf Anweisungsebene"
        self._add_error(
            "PAR001",
            f"Unerwarteter Ausdruck beginnend mit '{start_tok.value}' {context}.",
            start_tok.span,
            hint="Zulässig sind Befehle (A–M), direkte Zuweisungen (x = ...), direkte Aufrufe (z. B. obj.methode(...)) oder Kommentare.",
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

    def _parse_paren_free_args(self, cmd_line: int, *, stop_at_lbrace: bool) -> list[ExprNode]:
        """Parst klammerlose Argumente auf derselben Zeile (z. B. `F N"Hi"`, `D i, 1..6 { ... }`)."""
        stop_types = {TokenType.EOF, TokenType.SEMI, TokenType.RBRACE, TokenType.COMMENT, TokenType.ARROW}
        if stop_at_lbrace:
            stop_types.add(TokenType.LBRACE)

        args: list[ExprNode] = []
        tok = self._current()
        if tok.span.line != cmd_line or tok.type in stop_types:
            return args

        prev_flag = self._in_paren_free_block_header
        if stop_at_lbrace:
            self._in_paren_free_block_header = True
        try:
            while not self._at_eof():
                expr = self._parse_expr()
                if expr is not None:
                    args.append(expr)
                if self._current().type == TokenType.COMMA:
                    self._advance()
                    continue
                break
        finally:
            self._in_paren_free_block_header = prev_flag
        return args

    def _parse_command_call(self, *, allow_block: bool) -> CommandCall:
        cmd_tok = self._advance()
        cmd_id = cmd_tok.value
        # 1-Buchstaben-While-Alias 'W' (span.length == 1) wird im Java-Modus auf D3 gemappt
        if self._MODE == "java" and cmd_id == "D2" and cmd_tok.span.length == 1:
            cmd_id = "D3"

        args: list[ExprNode] = []
        has_parens = False

        paren_free_stmts = (
            _PAREN_FREE_STMT_COMMANDS_JS_JAVA
            if self._MODE in ("javascript", "java")
            else _PAREN_FREE_STMT_COMMANDS
        )
        if self._current().type == TokenType.LPAREN:
            has_parens = True
            args = self._parse_arg_list()
        elif allow_block and cmd_id in _PAREN_FREE_BLOCK_COMMANDS:
            args = self._parse_paren_free_args(cmd_tok.span.line, stop_at_lbrace=True)
        elif allow_block and cmd_id in paren_free_stmts:
            args = self._parse_paren_free_args(cmd_tok.span.line, stop_at_lbrace=False)

        # Im Java-Modus entpackt D1(var, start..stop[..step]) direkt in D1(var, start, stop[, step])
        if (
            self._MODE == "java"
            and cmd_id == "D1"
            and len(args) == 2
            and isinstance(args[1], RangeExpr)
        ):
            rng = args[1]
            unpacked: list[ExprNode] = [args[0], rng.start, rng.stop]
            if rng.step is not None:
                unpacked.append(rng.step)
            args = unpacked

        block: list[StmtNode] | None = None
        if allow_block and cmd_id == "E1" and self._current().type == TokenType.ARROW:
            arrow_tok = self._advance()
            ret_expr = self._parse_expr()
            if ret_expr is not None:
                block = [
                    CommandCall(
                        command_id="E2",
                        args=[ret_expr],
                        block=None,
                        span=arrow_tok.span,
                        has_parens=True,
                    )
                ]
            else:
                block = []
        elif self._current().type == TokenType.LBRACE and (allow_block or not self._in_paren_free_block_header):
            if not allow_block:
                brace_tok = self._current()
                self._add_error(
                    "PAR007",
                    f"Code-Block '{{ ... }}' ist bei Befehl '{cmd_id}' in Ausdrucksposition nicht erlaubt.",
                    brace_tok.span,
                    hint="Blöcke dürfen ausschließlich an Anweisungen auf Statement-Ebene stehen.",
                )
                # Block dennoch konsumieren für saubere Error-Recovery
                block = self._parse_block()
            else:
                block = self._parse_block()

        return CommandCall(
            command_id=cmd_id,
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
        expr = self._parse_or_expr()
        if expr is None:
            return None
        if self._current().type == TokenType.QUESTION:
            q_tok = self._advance()
            then_expr = self._parse_expr()
            if self._current().type != TokenType.COLON:
                self._add_error(
                    "PAR006",
                    "Erwartete ':' im ternären Ausdruck 'bedingung ? dann : sonst'.",
                    q_tok.span,
                    hint="Schreibe ternäre Ausdrücke als: bedingung ? wert_wahr : wert_falsch.",
                )
                return expr
            self._advance()
            else_expr = self._parse_expr()
            if then_expr is None or else_expr is None:
                return expr
            return CommandCall(
                command_id="C4",
                args=[expr, then_expr, else_expr],
                block=None,
                span=expr.span,
                has_parens=True,
            )
        return expr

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
        left = self._parse_range_expr()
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

            right = self._parse_range_expr()
            if right is None:
                return left
            left = BinaryOpExpr(left=left, op=op, right=right, span=left.span)
        return left

    def _parse_range_expr(self) -> ExprNode | None:
        left = self._parse_add_expr()
        if left is None:
            return None
        if self._current().type == TokenType.DOTDOT:
            self._advance()
            stop = self._parse_add_expr()
            if stop is None:
                return left
            step: ExprNode | None = None
            if self._current().type == TokenType.DOTDOT:
                self._advance()
                step = self._parse_add_expr()
            if self._MODE == "java":
                return RangeExpr(start=left, stop=stop, step=step, span=left.span)
            range_args: list[ExprNode] = [left, stop]
            if step is not None:
                range_args.append(step)
            return CommandCall(
                command_id="D3",
                args=range_args,
                block=None,
                span=left.span,
                has_parens=True,
            )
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
            if tok.type == TokenType.LBRACKET:
                expr = self._parse_subscript_or_slice(expr)
                continue
            break
        return expr

    def _parse_subscript_or_slice(self, target: ExprNode) -> ExprNode:
        lbrack = self._advance()  # '['
        is_slice = False
        start_expr: ExprNode | None = None
        stop_expr: ExprNode | None = None
        step_expr: ExprNode | None = None

        if self._current().type == TokenType.COLON:
            is_slice = True
        else:
            start_expr = self._parse_expr()
            if self._current().type == TokenType.COLON:
                is_slice = True

        if is_slice:
            self._advance()  # erstes ':'
            if self._current().type not in (TokenType.COLON, TokenType.RBRACKET, TokenType.EOF):
                stop_expr = self._parse_expr()
            if self._current().type == TokenType.COLON:
                self._advance()  # zweites ':'
                if self._current().type not in (TokenType.RBRACKET, TokenType.EOF):
                    step_expr = self._parse_expr()
            if self._current().type == TokenType.RBRACKET:
                self._advance()
            else:
                self._add_error("PAR002", "Fehlende schließende Klammer ']' in Slice-Ausdruck.", lbrack.span)
            if self._MODE in ("javascript", "java"):
                return SliceExpr(
                    target=target,
                    start=start_expr,
                    stop=stop_expr,
                    step=step_expr,
                    span=target.span,
                )
            slice_args: list[ExprNode] = [
                target,
                start_expr if start_expr is not None else NoneLiteral(span=lbrack.span),
                stop_expr if stop_expr is not None else NoneLiteral(span=lbrack.span),
            ]
            if step_expr is not None:
                slice_args.append(step_expr)
            return CommandCall(
                command_id="G7",
                args=slice_args,
                block=None,
                span=target.span,
                has_parens=True,
            )

        if self._current().type == TokenType.RBRACKET:
            self._advance()
        else:
            self._add_error("PAR002", "Fehlende schließende Klammer ']' in Index-Ausdruck.", lbrack.span)

        idx_cmd = "G4" if self._MODE == "javascript" else "G5"
        idx_arg = start_expr if start_expr is not None else NoneLiteral(span=lbrack.span)
        return CommandCall(
            command_id=idx_cmd,
            args=[target, idx_arg],
            block=None,
            span=target.span,
            has_parens=True,
        )

    def _parse_list_literal(self) -> CommandCall:
        lbrack = self._advance()  # '['
        items: list[ExprNode] = []
        if self._current().type == TokenType.RBRACKET:
            self._advance()
            return CommandCall(command_id="G1", args=items, block=None, span=lbrack.span, has_parens=True)

        while not self._at_eof():
            item = self._parse_expr()
            if item is not None:
                items.append(item)
            if self._current().type == TokenType.COMMA:
                self._advance()
                if self._current().type == TokenType.RBRACKET:
                    self._advance()
                    return CommandCall(command_id="G1", args=items, block=None, span=lbrack.span, has_parens=True)
                continue
            if self._current().type == TokenType.RBRACKET:
                self._advance()
                return CommandCall(command_id="G1", args=items, block=None, span=lbrack.span, has_parens=True)
            self._add_error("PAR002", "Fehlende schließende Klammer ']' im Listen-Literal.", lbrack.span)
            break
        return CommandCall(command_id="G1", args=items, block=None, span=lbrack.span, has_parens=True)

    def _parse_dict_literal(self) -> CommandCall:
        lbrace = self._advance()  # '{'
        kv_args: list[ExprNode] = []
        if self._current().type == TokenType.RBRACE:
            self._advance()
            return CommandCall(command_id="G2", args=kv_args, block=None, span=lbrace.span, has_parens=True)

        while not self._at_eof():
            key_expr = self._parse_expr()
            if self._current().type != TokenType.COLON:
                self._add_error(
                    "PAR006",
                    "Erwartete ':' zwischen Schlüssel und Wert im Dict-Literal '{k: v}'.",
                    self._current().span,
                )
                break
            self._advance()  # ':'
            val_expr = self._parse_expr()
            if key_expr is not None and val_expr is not None:
                kv_args.append(key_expr)
                kv_args.append(val_expr)
            if self._current().type == TokenType.COMMA:
                self._advance()
                if self._current().type == TokenType.RBRACE:
                    self._advance()
                    return CommandCall(command_id="G2", args=kv_args, block=None, span=lbrace.span, has_parens=True)
                continue
            if self._current().type == TokenType.RBRACE:
                self._advance()
                return CommandCall(command_id="G2", args=kv_args, block=None, span=lbrace.span, has_parens=True)
            self._add_error("PAR003", "Fehlende schließende Klammer '}' im Dict-Literal.", lbrace.span)
            break
        return CommandCall(command_id="G2", args=kv_args, block=None, span=lbrace.span, has_parens=True)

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

        if tok.type == TokenType.LBRACKET:
            return self._parse_list_literal()

        if tok.type == TokenType.LBRACE:
            return self._parse_dict_literal()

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
            hint='Erlaubt sind Befehle (A–M), N"...", Zahlen, Listen [...], Dicts {...}, True/False, None, Bezeichner oder Ausdrücke.',
        )
        if tok.type not in (TokenType.EOF, TokenType.RPAREN, TokenType.COMMA, TokenType.RBRACE, TokenType.LBRACE, TokenType.SEMI, TokenType.RBRACKET):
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


def parse_expression(tokens: list[Token], *, mode: str = "python") -> tuple[ExprNode | None, list[Diagnostic]]:
    """Parst eine Token-Folge deterministisch als einzelnen Ausdruck."""
    return Parser(tokens, mode=mode).parse_expression()
