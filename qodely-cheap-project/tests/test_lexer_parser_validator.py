"""Umfassende Tests für Lexer, Parser und Validator von Qodely-Cheap (Python-Modus).

Prüft N"..."-Regeln, Zahlen, Literale, Kommentare, Semikolons, sämtliche
Diagnosecodes (LEX001–LEX010, PAR001–PAR010, VAL001–VAL008) inkl. Zeilen- und
Spaltenangaben, Block-Ketten, Scope-Regeln, E6-Kwargs sowie Robustheit.
"""

from __future__ import annotations

import ast
import pytest

from qodely_cheap.modes.python.lexer import tokenize
from qodely_cheap.modes.python.parser import parse
from qodely_cheap.modes.python.pipeline import transpile_python, validate_python
from qodely_cheap.modes.python.tokens import TokenType
from qodely_cheap.modes.python.validator import validate


# =============================================================================
# 1. N"..."-Regeln, Zahlen, Literale, Kommentare & Semikolons
# =============================================================================


class TestNLiteralsAndBasicTokens:
    def test_n_literal_escapes_and_utf8(self) -> None:
        src = 'B1(N"msg", N"Zeile 1\\n\\t\\"Zitat\\" \\\\ \\rÄÖÜß 🚀")\nF1(msg)'
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        assert res.ast_valid is True
        ast.parse(res.python_code)
        compile(res.python_code, "<test>", "exec")
        assert 'msg = "Zeile 1\\n\\t\\"Zitat\\" \\\\ \\rÄÖÜß 🚀"' in res.python_code

    def test_n_literal_as_identifier_vs_text(self) -> None:
        src = 'B1(N"begruessung", N"Hallo Welt")\nF1(begruessung)'
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code == 'begruessung = "Hallo Welt"\nprint(begruessung)\n'

    @pytest.mark.parametrize(
        "bad_src",
        [
            'F1("Hallo")',
            "F1('Hallo')",
            'B1("x", 1)',
        ],
    )
    def test_reject_raw_strings_without_n(self, bad_src: str) -> None:
        res = validate_python(bad_src)
        assert res.ok is False
        assert any(d.code == "LEX001" for d in res.diagnostics)

    @pytest.mark.parametrize("bad_src", ["F1(N(10))", "N1(10)", "F1(N1)", "F1(N)"])
    def test_reject_invalid_n_forms(self, bad_src: str) -> None:
        res = validate_python(bad_src)
        assert res.ok is False
        assert any(d.code == "LEX002" for d in res.diagnostics)

    @pytest.mark.parametrize(
        "bad_src",
        [
            'B1(N"x", K2(N"10", 2))',
            'A1(N"1.5")',
            'B1(N"r", D3(N"5"))',
            'B5(N"x", N"2")',
            'F1(K11(N"9"))',
        ],
    )
    def test_reject_n_literal_as_number(self, bad_src: str) -> None:
        res = validate_python(bad_src)
        assert res.ok is False
        assert any(d.code == "VAL004" for d in res.diagnostics)

    def test_valid_numbers_int_float_negative(self) -> None:
        src = (
            'B1(N"a", 0)\n'
            'B1(N"b", 42)\n'
            'B1(N"c", -17)\n'
            'B1(N"d", 3.14159)\n'
            'B1(N"e", -0.25)\n'
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)
        compile(res.python_code, "<test>", "exec")
        assert "a = 0" in res.python_code
        assert "b = 42" in res.python_code
        assert "c = -17" in res.python_code
        assert "d = 3.14159" in res.python_code
        assert "e = -0.25" in res.python_code

    @pytest.mark.parametrize(
        "bad_num_src",
        [
            'B1(N"x", 3.)',
            'B1(N"x", 1.2.3)',
            'B1(N"x", 12abc)',
            'B1(N"x", 42_0)',
        ],
    )
    def test_reject_invalid_numbers(self, bad_num_src: str) -> None:
        res = validate_python(bad_num_src)
        assert res.ok is False
        assert any(d.code == "LEX008" for d in res.diagnostics)

    def test_bool_and_none_literals(self) -> None:
        src = 'B1(N"t", True)\nB1(N"f", False)\nB1(N"n", None)'
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code == "t = True\nf = False\nn = None\n"
        ast.parse(res.python_code)

    def test_comments_preserved_in_output(self) -> None:
        src = (
            "# Kopfkommentar\n"
            'B1(N"x", 1)\n'
            "C1(L3(x, 0)) {\n"
            "    # Kommentar im Block\n"
            "    F1(x)\n"
            "}\n"
            "# Kommentar vor leerem Block\n"
            "C1(False) {\n"
            "    # Nur ein Kommentar\n"
            "}\n"
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)
        compile(res.python_code, "<test>", "exec")
        assert "# Kopfkommentar" in res.python_code
        assert "    # Kommentar im Block" in res.python_code
        assert "    # Nur ein Kommentar\n    pass" in res.python_code

    def test_semicolon_separation(self) -> None:
        src = 'B1(N"a", 1); B1(N"b", 2);; F1(K1(a, b));'
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code == "a = 1\nb = 2\nprint(a + b)\n"
        ast.parse(res.python_code)

    def test_empty_source_and_whitespace_only(self) -> None:
        for src in ("", "   \n\t\r\n  "):
            res = transpile_python(src)
            assert res.ok is True
            assert res.python_code == ""
            assert res.ast_valid is True


# =============================================================================
# 2. Alle Lexer-Diagnosecodes LEX001–LEX010 inkl. Zeile & Spalte
# =============================================================================


class TestAllLexerDiagnostics:
    @pytest.mark.parametrize(
        ("src", "expected_code", "expected_line", "expected_col"),
        [
            ('B1(N"a", 1)\nF1("raw")', "LEX001", 2, 4),
            ('B1(N"a", 1)\n  F1(N(10))', "LEX002", 2, 6),
            ('B1(N"a", 1)\nN1(5)', "LEX002", 2, 1),
            ('B1(N"a", 1)\nF1(N"unclosed)', "LEX003", 2, 4),
            ('B1(N"a", 1)\nF1(N"bad\\q")', "LEX004", 2, 9),
            ("  Z1(1)", "LEX005", 1, 3),
            ("\nA0()", "LEX006", 2, 1),
            ("B01(N\"x\", 1)", "LEX006", 1, 1),
            ("  X", "LEX007", 1, 3),
            ("B1(N\"x\", 3.)", "LEX008", 1, 10),
            ('F1(N"abc\\', "LEX009", 1, 9),
            ('B1(N"x", 1)\n@', "LEX010", 2, 1),
        ],
    )
    def test_lexer_diagnostic_codes_and_positions(
        self,
        src: str,
        expected_code: str,
        expected_line: int,
        expected_col: int,
    ) -> None:
        _tokens, diags = tokenize(src)
        matching = [d for d in diags if d.code == expected_code]
        assert matching, f"Erwartete {expected_code}, erhalten: {[d.code for d in diags]}"
        diag = matching[0]
        assert diag.severity == "error"
        assert diag.line == expected_line
        assert diag.column == expected_col
        assert f"Zeile {expected_line}, Spalte {expected_col}" in diag.format_human()

        # Über die gesamte Pipeline ebenfalls abgewiesen
        res = transpile_python(src)
        assert res.ok is False
        assert res.python_code is None
        assert any(d.code == expected_code for d in res.diagnostics)


# =============================================================================
# 3. Alle Parser-Diagnosecodes PAR001–PAR010 inkl. Zeile & Spalte
# =============================================================================


class TestAllParserDiagnostics:
    @pytest.mark.parametrize(
        ("src", "expected_code", "expected_line", "expected_col"),
        [
            ("\n  42", "PAR001", 2, 3),
            ("C1(True) {\n  123\n}", "PAR001", 2, 3),
            ("F1(1, 2", "PAR002", 1, 3),
            ("C1(True { A2 }", "PAR002", 1, 3),
            ("C1(True) {\n  A2", "PAR003", 1, 10),
            ("F1(, 1)", "PAR004", 1, 4),
            ("F1(1,)", "PAR004", 1, 5),
            ("F1(1 2)", "PAR005", 1, 6),
            ("F1(})", "PAR006", 1, 4),
            ("F1(K1(1, 2){ A2 })", "PAR007", 1, 12),
            ("\n}", "PAR008", 2, 1),
            ("\n  (1)", "PAR009", 2, 3),
            ("C1(True) { (1) }", "PAR009", 1, 12),
            ("C1(True) { A2 } C3", "PAR010", 1, 17),
        ],
    )
    def test_parser_diagnostic_codes_and_positions(
        self,
        src: str,
        expected_code: str,
        expected_line: int,
        expected_col: int,
    ) -> None:
        tokens, lex_diags = tokenize(src)
        assert not lex_diags, f"Unerwartete Lexerfehler: {lex_diags}"
        _prog, parse_diags = parse(tokens)
        matching = [d for d in parse_diags if d.code == expected_code]
        assert matching, f"Erwartete {expected_code}, erhalten: {[d.code for d in parse_diags]}"
        diag = matching[0]
        assert diag.severity == "error"
        assert diag.line == expected_line
        assert diag.column == expected_col

        res = transpile_python(src)
        assert res.ok is False
        assert any(d.code == expected_code for d in res.diagnostics)


# =============================================================================
# 4. Alle Validator-Diagnosecodes VAL001–VAL008 inkl. Zeile & Spalte
# =============================================================================


class TestAllValidatorDiagnostics:
    @pytest.mark.parametrize(
        ("src", "expected_code", "expected_line", "expected_col"),
        [
            # VAL001: Unbekannter Befehl
            ("\n  A99()", "VAL001", 2, 3),
            ("M42()", "VAL001", 1, 1),
            # VAL002: Falscher Kontext (Expression als Statement / Statement als Expression)
            ("K1(1, 2)", "VAL002", 1, 1),
            ('F1(B1(N"x", 1))', "VAL002", 1, 4),
            # VAL003: Falsche Parameteranzahl & ungerade Anzahl bei even_args
            ('B1(N"x")', "VAL003", 1, 1),
            ("A2(1)", "VAL003", 1, 1),
            ('B1(N"d", G2(N"a"))', "VAL003", 1, 10),
            # VAL004: Falscher Parametertyp / Keyword / ungültiger Bezeichner / doppelter Parameter
            ("B1(123, 1)", "VAL004", 1, 4),
            ('B1(N"123bad", 1)', "VAL004", 1, 4),
            ('B1(N"class", 1)', "VAL004", 1, 4),
            ("F1(for)", "VAL004", 1, 4),
            ('J1(N"math..bad")', "VAL004", 1, 4),
            ('B1(N"x", K2(N"10", 2))', "VAL004", 1, 13),
            ('B1(N"s", G13(xs, 1))', "VAL004", 1, 18),
            ('E1(N"f", N"a", N"a"){ A2 }', "VAL004", 1, 16),
            # VAL005: Block-Pflicht / Block-Verbot
            ("C1(True)", "VAL005", 1, 1),
            ("F1(1) { A2 }", "VAL005", 1, 1),
            # VAL006: Kettenregeln
            ("C2(True) { A2 }", "VAL006", 1, 1),
            ("C3 { A2 }", "VAL006", 1, 1),
            ("I1 { A2 }", "VAL006", 1, 1),
            ("I2 { A2 }", "VAL006", 1, 1),
            ("I3 { A2 }", "VAL006", 1, 1),
            ("I4 { A2 }", "VAL006", 1, 1),
            ("C1(True) { A2 } C3 { A2 } C2(False) { A2 }", "VAL006", 1, 27),
            ("I1 { A2 } I4 { A2 }", "VAL006", 1, 11),
            ('I1 { A2 } I2 { A2 } I2(N"ValueError") { A2 }', "VAL006", 1, 21),
            # VAL007: Scope-Regeln (break/continue/return/yield)
            ("D4", "VAL007", 1, 1),
            ("D5", "VAL007", 1, 1),
            ("E2(1)", "VAL007", 1, 1),
            ("E4(1)", "VAL007", 1, 1),
            # VAL008: E6 Keyword-Argument-Regeln
            ('B1(N"x", E6(N"a", 1))', "VAL008", 1, 10),
            ('F1(E6(N"sep", N"-"), 1)', "VAL008", 1, 22),
            ('F1(E6(N"sep", N"-"), E6(N"sep", N","))', "VAL008", 1, 22),
        ],
    )
    def test_validator_diagnostic_codes_and_positions(
        self,
        src: str,
        expected_code: str,
        expected_line: int,
        expected_col: int,
    ) -> None:
        tokens, lex_diags = tokenize(src)
        assert not lex_diags
        program, parse_diags = parse(tokens)
        assert not parse_diags
        val_diags = validate(program)
        matching = [d for d in val_diags if d.code == expected_code]
        assert matching, f"Erwartete {expected_code}, erhalten: {[d.code for d in val_diags]}"
        diag = matching[0]
        assert diag.severity == "error"
        assert diag.line == expected_line
        assert diag.column == expected_col

        res = transpile_python(src)
        assert res.ok is False
        assert any(d.code == expected_code for d in res.diagnostics)


# =============================================================================
# 5. Block-Ketten, Scope-Regeln und E6 in allen zulässigen Aufrufen
# =============================================================================


class TestChainsScopesAndKwargs:
    def test_valid_c1_c2_c3_chain_with_comments(self) -> None:
        src = (
            'B1(N"x", 2)\n'
            "C1(L1(x, 1)) {\n"
            '    F1(N"eins")\n'
            "}\n"
            "# Zwischenkommentar\n"
            "C2(L1(x, 2)) {\n"
            '    F1(N"zwei")\n'
            "} C3 {\n"
            '    F1(N"sonst")\n'
            "}\n"
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)
        assert "# Zwischenkommentar\nelif x == 2:" in res.python_code

    def test_valid_i1_i2_i4_i3_chain(self) -> None:
        src = (
            "I1 {\n"
            '    B1(N"r", K4(10, 2))\n'
            '} I2(N"ZeroDivisionError", N"e") {\n'
            "    F1(e)\n"
            '} I2(N"ValueError") {\n'
            "    A2\n"
            "} I2 {\n"
            "    A2\n"
            "} I4 {\n"
            "    F1(r)\n"
            "} I3 {\n"
            '    F1(N"done")\n'
            "}\n"
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)
        compile(res.python_code, "<test>", "exec")

    def test_scope_reset_def_inside_loop_blocks_break_continue(self) -> None:
        src_break = 'D1(N"i", D3(3)) { E1(N"inner") { D4 } }'
        src_cont = 'D2(True) { E1(N"inner") { D5 } }'
        for src in (src_break, src_cont):
            res = validate_python(src)
            assert res.ok is False
            assert any(d.code == "VAL007" for d in res.diagnostics)

    def test_scope_reset_class_inside_func_blocks_return_yield(self) -> None:
        src_ret = 'E1(N"outer") { M1(N"Inner") { E2(1) } }'
        src_yld = 'E1(N"outer") { M1(N"Inner") { E4(1) } }'
        for src in (src_ret, src_yld):
            res = validate_python(src)
            assert res.ok is False
            assert any(d.code == "VAL007" for d in res.diagnostics)

    def test_break_and_continue_inside_nested_if_in_loop_allowed(self) -> None:
        src = (
            'D1(N"i", D3(10)) {\n'
            "    C1(L1(i, 2)) { D5 }\n"
            "    C1(L1(i, 5)) { D4 }\n"
            "}\n"
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)

    def test_e6_allowed_in_all_supported_call_commands(self) -> None:
        src = (
            'F1(N"a", N"b", E6(N"sep", N"-"), E6(N"end", N"!\\n"))\n'
            'B1(N"s", F3(N"{x}", E6(N"x", 42)))\n'
            'E1(N"fn", N"a", N"b") { E2(K1(a, b)) }\n'
            'B1(N"r", E3(N"fn", 1, E6(N"b", 2)))\n'
            'J1(N"json")\n'
            'B1(N"j", J5(N"json", N"dumps", G2(N"k", 1), E6(N"sort_keys", True)))\n'
            'M1(N"Base") {\n'
            '    E1(N"__init__", N"self", N"v") { M4(self, N"v", v) }\n'
            '    E1(N"show", N"self", N"prefix") { E2(K1(prefix, B8(M3(self, N"v")))) }\n'
            "}\n"
            'M1(N"Sub", N"Base") {\n'
            '    E1(N"__init__", N"self", N"v") { M6(N"__init__", E6(N"v", v)) }\n'
            "}\n"
            'B1(N"o", M2(N"Sub", E6(N"v", 7)))\n'
            'F1(M5(o, N"show", E6(N"prefix", N"V=")))\n'
        )
        res = transpile_python(src)
        assert res.ok is True
        assert res.python_code is not None
        ast.parse(res.python_code)
        compile(res.python_code, "<test>", "exec")


# =============================================================================
# 6. Robustheit gegen fehlerhafte / bösartige Eingaben
# =============================================================================


class TestParserValidatorRobustness:
    @pytest.mark.parametrize(
        "malicious_input",
        [
            "\x00",
            "(((({{{{))))}}}}",
            "F1(" * 50 + "1" + ")" * 50,
            "C1(True){" * 40 + "A2" + "}" * 40,
            'F1(N"' + "a" * 5000 + '")',
            "F1(,,,,)))){{{{;;;;",
            'N"unclosed\nN"also_unclosed\n"raw"\n\'raw\'',
            "def evil(): import os; os.system('id')",
            "A1 A2 A3 B1 C1 C2 C3 I1 I2 I3 I4 ;;; }}} (((",
            "😀🔥💀 §$%&/=?`´^*~",
        ],
    )
    def test_no_unhandled_crash_on_malformed_inputs(self, malicious_input: str) -> None:
        res = transpile_python(malicious_input)
        assert isinstance(res.ok, bool)
        assert isinstance(res.diagnostics, list)
        if res.ok:
            assert res.python_code is not None
            ast.parse(res.python_code)
        else:
            assert len(res.diagnostics) >= 1

    def test_non_string_input_handled_gracefully(self) -> None:
        res = transpile_python(None)  # type: ignore[arg-type]
        assert res.ok is False
        assert any(d.code == "LEX010" for d in res.diagnostics)

    def test_token_stream_always_ends_with_eof(self) -> None:
        tokens, _diags = tokenize('B1(N"x", 1) @@@ "bad"')
        assert tokens[-1].type == TokenType.EOF


# =============================================================================
# 7. Groß-/Kleinschreibung bei Befehls-Kürzeln (B3 == b3) & N"..." / n"..."
# =============================================================================


class TestCaseInsensitiveCommands:
    def test_python_lowercase_and_mixed_produce_identical_code(self) -> None:
        upper_src = (
            'B1(x, 10)\n'
            'B3(x, 3)\n'
            'C1(x > 5) {\n'
            '    F1(N"OK: {K1(x, 1)}")\n'
            '} C2(x == 5) {\n'
            '    A2\n'
            '} C3 {\n'
            '    F1(N"Klein")\n'
            '}\n'
            'D1(i, D3(3)) {\n'
            '    C1(i == 2) { D4 }\n'
            '    F1(i)\n'
            '}\n'
            'E1(addiere, a, b) {\n'
            '    E2(K1(a, b))\n'
            '}\n'
            'F1(addiere(x, 4))\n'
        )
        lower_src = (
            'b1(x, 10)\n'
            'b3(x, 3)\n'
            'c1(x > 5) {\n'
            '    f1(n"OK: {k1(x, 1)}")\n'
            '} c2(x == 5) {\n'
            '    a2\n'
            '} c3 {\n'
            '    f1(n"Klein")\n'
            '}\n'
            'd1(i, d3(3)) {\n'
            '    c1(i == 2) { d4 }\n'
            '    f1(i)\n'
            '}\n'
            'e1(addiere, a, b) {\n'
            '    e2(k1(a, b))\n'
            '}\n'
            'f1(addiere(x, 4))\n'
        )
        mixed_src = (
            'b1(x, 10)\n'
            'B3(x, 3)\n'
            'c1(x > 5) {\n'
            '    F1(n"OK: {k1(x, 1)}")\n'
            '} C2(x == 5) {\n'
            '    a2\n'
            '} c3 {\n'
            '    f1(N"Klein")\n'
            '}\n'
            'D1(i, d3(3)) {\n'
            '    c1(i == 2) { D4 }\n'
            '    f1(i)\n'
            '}\n'
            'e1(addiere, a, b) {\n'
            '    E2(k1(a, b))\n'
            '}\n'
            'F1(addiere(x, 4))\n'
        )
        res_upper = transpile_python(upper_src)
        res_lower = transpile_python(lower_src)
        res_mixed = transpile_python(mixed_src)
        assert res_upper.ok is True and res_upper.python_code is not None
        assert res_lower.ok is True and res_lower.python_code == res_upper.python_code
        assert res_mixed.ok is True and res_mixed.python_code == res_upper.python_code

        from qodely_cheap.security.sandbox import run_python_sandboxed

        run = run_python_sandboxed(res_lower.python_code)
        assert run.ok is True
        assert run.stdout.strip().splitlines() == ["OK: 8", "0", "1", "11"]

    def test_javascript_and_java_modes_identical_for_lowercase_commands(self) -> None:
        from qodely_cheap.modes.java.pipeline import transpile_java
        from qodely_cheap.modes.javascript.pipeline import transpile_javascript

        js_upper = 'B1(total, 20)\nB3(total, 5)\nC1(total > 10){ F1(N"JS: {total}") }\n'
        js_lower = 'b1(total, 20)\nb3(total, 5)\nc1(total > 10){ f1(n"JS: {total}") }\n'
        r_js_u = transpile_javascript(js_upper)
        r_js_l = transpile_javascript(js_lower)
        assert r_js_u.ok is True and r_js_l.ok is True
        assert r_js_l.output_code == r_js_u.output_code

        java_upper = (
            'M1(Konto, stand){\n'
            '    E1(abheben, betrag){ B3(self.stand, betrag); E2(self.stand) }\n'
            '}\n'
            'B1(k, M2(Konto, 100))\n'
            'F1(N"Rest: {k.abheben(35)}")\n'
        )
        java_lower = (
            'm1(Konto, stand){\n'
            '    e1(abheben, betrag){ b3(self.stand, betrag); e2(self.stand) }\n'
            '}\n'
            'b1(k, m2(Konto, 100))\n'
            'f1(n"Rest: {k.abheben(35)}")\n'
        )
        r_java_u = transpile_java(java_upper)
        r_java_l = transpile_java(java_lower)
        assert r_java_u.ok is True and r_java_l.ok is True
        assert r_java_l.output_code == r_java_u.output_code

    def test_variable_n_non_command_idents_and_dot_attr_preserved(self) -> None:
        src = (
            "b1(n, 10)\n"
            "b3(n, 4)\n"
            "b1(x1, n)\n"
            "b1(y2, x1 + 1)\n"
            "b1(n1, y2)\n"
            "b1(a0, 5)\n"
            'm1(Box, N"b3"){\n'
            "    e1(get_b3){ e2(self.b3) }\n"
            "}\n"
            "b1(box, Box(n1 + a0))\n"
            "f1(box.b3)\n"
        )
        res = transpile_python(src)
        assert res.ok is True and res.python_code is not None
        assert "self.b3" in res.python_code
        assert "box.b3" in res.python_code
        assert "n -= 4" in res.python_code

        from qodely_cheap.security.sandbox import run_python_sandboxed

        run = run_python_sandboxed(res.python_code)
        assert run.ok is True
        assert run.stdout.strip() == "12"

    def test_lowercase_unknown_command_and_n_number_still_rejected(self) -> None:
        r_unknown = validate_python("a99(1)")
        assert r_unknown.ok is False
        assert any(d.code == "VAL001" for d in r_unknown.diagnostics)

        r_num = validate_python('a1(n"1.5")')
        assert r_num.ok is False
        assert any(d.code == "VAL004" for d in r_num.diagnostics)

    def test_lowercase_security_and_registry_and_ai_extraction(self) -> None:
        from qodely_cheap.ai_mode.context_builder import extract_qodely_code
        from qodely_cheap.modes import get_mode
        from qodely_cheap.security.policy import audit_python_code, validate_safe_ai_output

        # Security policy MUST still block lowercase dangerous imports (j1(os))
        r_os = transpile_python("j1(os)\n")
        assert r_os.ok is True and r_os.python_code is not None
        audit_bad = audit_python_code(r_os.python_code)
        assert not audit_bad.safe

        # Lowercase n"import os" string must NOT falsely trigger AI raw bypass
        ai_ok, ai_err = validate_safe_ai_output('f1(n"import os")\n')
        assert ai_ok is True and ai_err is None

        # All 3 registries support case-insensitive lookups
        for mode_id in ("python", "javascript", "java"):
            reg = get_mode(mode_id).registry
            assert "b3" in reg
            assert reg.get("b3") == reg.get("B3")

        # AI Mode extracts lowercase Qodely-Cheap code cleanly
        extracted = extract_qodely_code('Hier ist dein Code:\nb1(x, 10)\nb3(x, 3)\nf1(n"Wert: {x}")')
        assert extracted is not None
        assert "b3(x, 3)" in extracted

