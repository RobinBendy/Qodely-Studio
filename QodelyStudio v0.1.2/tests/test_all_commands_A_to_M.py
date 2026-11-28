"""Vollständige Testabdeckung ALLER 131 Qodely-Cheap-Befehle (Klassen A–M + N).

- Parametrisierter Positiv- & Negativtest über ausnahmslos alle 131 Befehle aus
  `DEFAULT_REGISTRY` inkl. `ast.parse`, `compile()` und Determinismus-Prüfung.
- Tiefgehende Sandbox-Ausführungstests für jede Befehlsklasse A–M.
"""

from __future__ import annotations

import ast
import pytest

from qodely_cheap.modes.python.pipeline import transpile_python
from qodely_cheap.modes.python.registry import DEFAULT_REGISTRY
from qodely_cheap.security.policy import audit_python_code
from qodely_cheap.security.sandbox import run_python_sandboxed


# =============================================================================
# Vollständige Positiv-/Negativ-Matrix für ALLE 131 Befehle (A1–M10)
# Format: command_id -> (positive_qc, expected_py_fragment, negative_qc, expected_err_code)
# =============================================================================

COMMAND_TEST_CASES: dict[str, tuple[str, str, str, str]] = {
    # --- Klasse A (10) ---
    "A1": ("A1(0.01)", "time.sleep(0.01)", 'A1(N"1")', "VAL004"),
    "A2": ("A2", "pass", "A2(1)", "VAL003"),
    "A3": ("A3(0)", "sys.exit(0)", "A3(0, 1)", "VAL003"),
    "A4": ('A4(L3(1, 0), N"ok")', 'assert 1 > 0, "ok"', "A4()", "VAL003"),
    "A5": ('B1(N"t", 1)\nA5(N"t")', "del t", "A5(123)", "VAL004"),
    "A6": ('E1(N"f"){ A6(N"g") }', "global g", "A6(123)", "VAL004"),
    "A7": ('E1(N"f"){ B1(N"x", 1)\n E1(N"g"){ A7(N"x") } }', "nonlocal x", "A7(123)", "VAL004"),
    "A8": ('A8(E3(N"ctx"), N"c"){ A2 }', "with ctx() as c:", 'A8(E3(N"ctx"))', "VAL005"),
    "A9": ("F1(A9(42))", "type(42)", "F1(A9())", "VAL003"),
    "A10": ("F1(A10(42))", "id(42)", "F1(A10(1, 2))", "VAL003"),
    # --- Klasse B (18) ---
    "B1": ('B1(N"x", 10)', "x = 10", 'B1(N"x")', "VAL003"),
    "B2": ('B2(N"x", 5)', "x += 5", "B2(1, 5)", "VAL004"),
    "B3": ('B3(N"x", 2)', "x -= 2", "B3(1, 2)", "VAL004"),
    "B4": ('B4(N"x", 3)', "x *= 3", "B4(1, 3)", "VAL004"),
    "B5": ('B5(N"x", 2)', "x /= 2", 'B5(N"x", N"2")', "VAL004"),
    "B6": ('F1(B6(N"42"))', 'int("42")', "F1(B6())", "VAL003"),
    "B7": ('F1(B7(N"3.5"))', 'float("3.5")', "F1(B7())", "VAL003"),
    "B8": ("F1(B8(123))", "str(123)", "F1(B8(1, 2))", "VAL003"),
    "B9": ("F1(B9(1))", "bool(1)", "F1(B9())", "VAL003"),
    "B10": ('F1(B10(N"abc"))', '"abc".upper()', "F1(B10())", "VAL003"),
    "B11": ('F1(B11(N"ABC"))', '"ABC".lower()', "F1(B11())", "VAL003"),
    "B12": ('F1(B12(N"  hi  "))', '"  hi  ".strip()', "F1(B12(N\"a\", N\"b\", N\"c\"))", "VAL003"),
    "B13": ('F1(B13(N"a,b", N","))', '"a,b".split(",")', "F1(B13())", "VAL003"),
    "B14": ('F1(B14(N"-", G1(N"a", N"b")))', '"-".join(["a", "b"])', 'F1(B14(N"-"))', "VAL003"),
    "B15": ('F1(B15(N"abc", N"b", N"X"))', '"abc".replace("b", "X")', 'F1(B15(N"abc", N"b"))', "VAL003"),
    "B16": ('F1(B16(N"qodely", N"qo"))', '"qodely".startswith("qo")', 'F1(B16(N"a"))', "VAL003"),
    "B17": ('F1(B17(N"app.py", N".py"))', '"app.py".endswith(".py")', 'F1(B17(N"a"))', "VAL003"),
    "B18": ('F1(B18(N"qodely", N"del"))', '"qodely".find("del")', 'F1(B18(N"a"))', "VAL003"),
    # --- Klasse C (4) ---
    "C1": ("C1(True){ A2 }", "if True:", "C1(True)", "VAL005"),
    "C2": ("C1(False){ A2 } C2(True){ A2 }", "elif True:", "C2(True){ A2 }", "VAL006"),
    "C3": ("C1(False){ A2 } C3{ A2 }", "else:", "C3{ A2 }", "VAL006"),
    "C4": ('F1(C4(True, N"ja", N"nein"))', '"ja" if True else "nein"', "F1(C4(True, 1))", "VAL003"),
    # --- Klasse D (8) ---
    "D1": ('D1(N"i", D3(3)){ F1(i) }', "for i in range(3):", "D1(1, D3(3)){ A2 }", "VAL004"),
    "D2": ("D2(False){ A2 }", "while False:", "D2(False)", "VAL005"),
    "D3": ('D1(N"i", D3(1, 5, 2)){ A2 }', "range(1, 5, 2)", 'F1(D3(N"5"))', "VAL004"),
    "D4": ('D1(N"i", D3(3)){ D4 }', "break", "D4", "VAL007"),
    "D5": ('D1(N"i", D3(3)){ D5 }', "continue", "D5", "VAL007"),
    "D6": ("F1(D6(G1(1, 2), 1))", "enumerate([1, 2], 1)", 'F1(D6(G1(1), N"1"))', "VAL004"),
    "D7": ("F1(D7(G1(1), G1(2)))", "zip([1], [2])", "F1(D7(G1(1)))", "VAL003"),
    "D8": ("F1(D8(G1(1, 2)))", "reversed([1, 2])", "F1(D8())", "VAL003"),
    # --- Klasse E (8) ---
    "E1": ('E1(N"f", N"x"){ E2(x) }', "def f(x):", "E1(123){ A2 }", "VAL004"),
    "E2": ('E1(N"f"){ E2(1) }', "return 1", "E2(1)", "VAL007"),
    "E3": ('E3(N"foo", 1, 2)', "foo(1, 2)", "E3(123)", "VAL004"),
    "E4": ('E1(N"gen"){ E4(1) }', "yield 1", "E4(1)", "VAL007"),
    "E5": ('B1(N"fn", E5(N"x", K1(x, 1)))', "lambda x: x + 1", "B1(N\"fn\", E5(1, 2))", "VAL004"),
    "E6": ('F1(N"a", N"b", E6(N"sep", N"-"))', 'sep="-"', 'B1(N"x", E6(N"sep", N"-"))', "VAL008"),
    "E7": ('F1(E7(E5(N"x", K3(x, 2)), G1(1, 2)))', "list(map(", "F1(E7(G1(1)))", "VAL003"),
    "E8": ('F1(E8(E5(N"x", L3(x, 0)), G1(-1, 2)))', "list(filter(", "F1(E8(G1(1)))", "VAL003"),
    # --- Klasse F (6) ---
    "F1": ('F1(N"Hallo", 1)', 'print("Hallo", 1)', "F1(1){ A2 }", "VAL005"),
    "F2": ('B1(N"s", F2(N"Eingabe: "))', 'input("Eingabe: ")', "F1(F2(1, 2))", "VAL003"),
    "F3": ('F1(F3(N"Wert: {}", 7))', '"Wert: {}".format(7)', "F1(F3())", "VAL003"),
    "F4": ('F1(F4(N"hi"))', 'repr("hi")', "F1(F4())", "VAL003"),
    "F5": ('F1(F5(3.14159, N".2f"))', 'format(3.14159, ".2f")', "F1(F5(3.14))", "VAL003"),
    "F6": ('F6(N"Fehler")', 'sys.stderr.write(str("Fehler") + "\\n")', "F6()", "VAL003"),
    # --- Klasse G (18) ---
    "G1": ("F1(G1(1, 2, 3))", "[1, 2, 3]", "G1(1, 2)", "VAL002"),
    "G2": ('F1(G2(N"a", 1, N"b", 2))', '{"a": 1, "b": 2}', 'F1(G2(N"a"))', "VAL003"),
    "G3": ("F1(G3(1, 2))", "{1, 2}", "G3(1, 2)", "VAL002"),
    "G4": ("F1(G4(1, 2))", "(1, 2)", "G4(1, 2)", "VAL002"),
    "G5": ("F1(G5(xs, 0))", "xs[0]", "F1(G5(xs))", "VAL003"),
    "G6": ("G6(xs, 0, 99)", "xs[0] = 99", "G6(xs, 0)", "VAL003"),
    "G7": ("F1(G7(xs, 1, None, 2))", "xs[1::2]", "F1(G7(xs, 1))", "VAL003"),
    "G8": ("F1(G8(xs))", "len(xs)", "F1(G8())", "VAL003"),
    "G9": ("G9(xs, 4)", "xs.append(4)", "G9(xs)", "VAL003"),
    "G10": ("G10(xs, G1(4, 5))", "xs.extend([4, 5])", "G10(xs)", "VAL003"),
    "G11": ("G11(xs, 0)", "xs.pop(0)", "G11()", "VAL003"),
    "G12": ("G12(xs, 2)", "xs.remove(2)", "G12(xs)", "VAL003"),
    "G13": ("F1(G13(xs, True))", "sorted(xs, reverse=True)", "F1(G13(xs, 1))", "VAL004"),
    "G14": ('F1(G14(d, N"k", 0))', 'd.get("k", 0)', "F1(G14(d))", "VAL003"),
    "G15": ("F1(G15(d))", "list(d.keys())", "F1(G15())", "VAL003"),
    "G16": ("F1(G16(d))", "list(d.values())", "F1(G16())", "VAL003"),
    "G17": ("F1(G17(d))", "list(d.items())", "F1(G17())", "VAL003"),
    "G18": ('F1(G18(N"x", D3(4), K3(x, x), L3(x, 1)))', "[x * x for x in range(4) if x > 1]", "F1(G18(1, D3(4), 1))", "VAL004"),
    # --- Klasse H (7) ---
    "H1": ('F1(H1(N"a.txt"))', 'Path("a.txt").read_text(encoding="utf-8")', "F1(H1())", "VAL003"),
    "H2": ('H2(N"a.txt", N"hi")', 'Path("a.txt").write_text(str("hi"), encoding="utf-8")', 'H2(N"a.txt")', "VAL003"),
    "H3": ('H3(N"a.txt", N"hi")', 'with open("a.txt", "a", encoding="utf-8") as _qc_file:', 'H3(N"a.txt")', "VAL003"),
    "H4": ('F1(H4(N"a.txt"))', 'Path("a.txt").read_text(encoding="utf-8").splitlines()', "F1(H4())", "VAL003"),
    "H5": ('F1(H5(N"a.txt"))', 'Path("a.txt").exists()', "F1(H5())", "VAL003"),
    "H6": ('H6(N"sub")', 'Path("sub").mkdir(parents=True, exist_ok=True)', "H6()", "VAL003"),
    "H7": ('F1(H7(N"."))', '[str(p) for p in Path(".").iterdir()]', "F1(H7())", "VAL003"),
    # --- Klasse I (5) ---
    "I1": ('I1{ A2 } I2(N"Exception", N"e"){ F1(e) }', "try:", "I1{ A2 }", "VAL006"),
    "I2": ('I1{ A2 } I2(N"ValueError", N"e"){ F1(e) }', "except ValueError as e:", 'I2(N"ValueError"){ A2 }', "VAL006"),
    "I3": ("I1{ A2 } I3{ A2 }", "finally:", "I3{ A2 }", "VAL006"),
    "I4": ('I1{ A2 } I2(N"Exception"){ A2 } I4{ A2 }', "else:", "I4{ A2 }", "VAL006"),
    "I5": ('I5(N"ValueError", N"kaputt")', 'raise ValueError("kaputt")', "I5(123)", "VAL004"),
    # --- Klasse J (6) ---
    "J1": ('J1(N"json")', "import json", 'J1(N"bad..mod")', "VAL004"),
    "J2": ('J2(N"math", N"m")', "import math as m", 'J2(N"math", 1)', "VAL004"),
    "J3": ('J3(N"math", N"pi")', "from math import pi", 'J3(N"math")', "VAL003"),
    "J4": ('J4(N"math", N"sqrt", N"sq")', "from math import sqrt as sq", 'J4(N"math", N"sqrt")', "VAL003"),
    "J5": ('J5(N"json", N"dumps", G1(1, 2))', "json.dumps([1, 2])", "J5(1, 2)", "VAL004"),
    "J6": ('F1(J6(N"math", N"pi"))', "math.pi", "F1(J6(1, 2))", "VAL004"),
    # --- Klasse K (16) ---
    "K1": ("F1(K1(1, 2, 3))", "1 + 2 + 3", "F1(K1(1))", "VAL003"),
    "K2": ("F1(K2(10, 4))", "10 - 4", 'F1(K2(N"10", 4))', "VAL004"),
    "K3": ("F1(K3(2, 3, 4))", "2 * 3 * 4", "F1(K3(2))", "VAL003"),
    "K4": ("F1(K4(7, 2))", "7 / 2", 'F1(K4(7, N"2"))', "VAL004"),
    "K5": ("F1(K5(7, 2))", "7 // 2", 'F1(K5(7, N"2"))', "VAL004"),
    "K6": ("F1(K6(7, 2))", "7 % 2", 'F1(K6(7, N"2"))', "VAL004"),
    "K7": ("F1(K7(2, 8))", "2 ** 8", 'F1(K7(2, N"8"))', "VAL004"),
    "K8": ("F1(K8(5))", "-5", 'F1(K8(N"5"))', "VAL004"),
    "K9": ("F1(K9(-7))", "abs(-7)", 'F1(K9(N"-7"))', "VAL004"),
    "K10": ("F1(K10(3.14159, 2))", "round(3.14159, 2)", 'F1(K10(N"3.14"))', "VAL004"),
    "K11": ("F1(K11(9))", "math.sqrt(9)", 'F1(K11(N"9"))', "VAL004"),
    "K12": ("F1(K12(3.7))", "math.floor(3.7)", 'F1(K12(N"3.7"))', "VAL004"),
    "K13": ("F1(K13(3.2))", "math.ceil(3.2)", 'F1(K13(N"3.2"))', "VAL004"),
    "K14": ("F1(K14(3, 1, 2))", "min(3, 1, 2)", "F1(K14())", "VAL003"),
    "K15": ("F1(K15(3, 1, 2))", "max(3, 1, 2)", "F1(K15())", "VAL003"),
    "K16": ("F1(K16(G1(1, 2, 3)))", "sum([1, 2, 3])", "F1(K16())", "VAL003"),
    # --- Klasse L (15) ---
    "L1": ("F1(L1(1, 1))", "1 == 1", "F1(L1(1))", "VAL003"),
    "L2": ("F1(L2(1, 2))", "1 != 2", "F1(L2(1))", "VAL003"),
    "L3": ("F1(L3(2, 1))", "2 > 1", "F1(L3(2))", "VAL003"),
    "L4": ("F1(L4(2, 2))", "2 >= 2", "F1(L4(2))", "VAL003"),
    "L5": ("F1(L5(1, 2))", "1 < 2", "F1(L5(1))", "VAL003"),
    "L6": ("F1(L6(1, 1))", "1 <= 1", "F1(L6(1))", "VAL003"),
    "L7": ("F1(L7(True, False, True))", "True and False and True", "F1(L7(True))", "VAL003"),
    "L8": ("F1(L8(False, True, False))", "False or True or False", "F1(L8(False))", "VAL003"),
    "L9": ("F1(L9(False))", "not False", "F1(L9())", "VAL003"),
    "L10": ("F1(L10(1, G1(1, 2)))", "1 in [1, 2]", "F1(L10(1))", "VAL003"),
    "L11": ("F1(L11(3, G1(1, 2)))", "3 not in [1, 2]", "F1(L11(3))", "VAL003"),
    "L12": ("F1(L12(None, None))", "None is None", "F1(L12(None))", "VAL003"),
    "L13": ('B1(N"x", 1)\nF1(L13(x, None))', "x is not None", "F1(L13(1))", "VAL003"),
    "L14": ("F1(L14(G1(True, True)))", "all([True, True])", "F1(L14())", "VAL003"),
    "L15": ("F1(L15(G1(False, True)))", "any([False, True])", "F1(L15())", "VAL003"),
    # --- Klasse M (10) ---
    "M1": ('M1(N"Box"){ A2 }', "class Box:", 'M1(N"Box")', "VAL005"),
    "M2": ('B1(N"b", M2(N"Box", 1))', "b = Box(1)", "B1(N\"b\", M2(123))", "VAL004"),
    "M3": ('F1(M3(b, N"x"))', "b.x", "F1(M3(b, 1))", "VAL004"),
    "M4": ('M4(b, N"x", 10)', "b.x = 10", "M4(b, 1, 10)", "VAL004"),
    "M5": ('M5(b, N"run", 1)', "b.run(1)", "M5(b, 1)", "VAL004"),
    "M6": ('M6(N"__init__", 1)', "super().__init__(1)", "M6(123)", "VAL004"),
    "M7": ('F1(M7(b, N"Box"))', "isinstance(b, Box)", "F1(M7(b, 1))", "VAL004"),
    "M8": ('F1(M8(b, N"x"))', 'hasattr(b, "x")', "F1(M8(b))", "VAL003"),
    "M9": ('F1(M9(b, N"x", 0))', 'getattr(b, "x", 0)', "F1(M9(b))", "VAL003"),
    "M10": ('M10(b, N"x", 2)', 'setattr(b, "x", 2)', 'M10(b, N"x")', "VAL003"),
}


def test_registry_has_exact_131_commands_and_complete_test_coverage() -> None:
    all_specs = DEFAULT_REGISTRY.list_all()
    assert len(all_specs) == 131
    assert DEFAULT_REGISTRY.count_by_class() == {
        "A": 10,
        "B": 18,
        "C": 4,
        "D": 8,
        "E": 8,
        "F": 6,
        "G": 18,
        "H": 7,
        "I": 5,
        "J": 6,
        "K": 16,
        "L": 15,
        "M": 10,
    }
    registry_ids = {spec.id for spec in all_specs}
    assert set(COMMAND_TEST_CASES.keys()) == registry_ids


@pytest.mark.parametrize("command_id", [spec.id for spec in DEFAULT_REGISTRY.list_all()])
def test_every_command_positive_ast_compile_determinism(command_id: str) -> None:
    pos_src, expected_fragment, _neg_src, _neg_code = COMMAND_TEST_CASES[command_id]
    res1 = transpile_python(pos_src)
    res2 = transpile_python(pos_src)

    assert res1.ok is True, f"{command_id} fehlgeschlagen: {res1.diagnostics}"
    assert res1.ast_valid is True
    assert res1.python_code is not None
    assert expected_fragment in res1.python_code

    # Determinismus: zwei Durchläufe erzeugen byte-identischen Output
    assert res1.python_code == res2.python_code

    # ast.parse + compile()
    tree = ast.parse(res1.python_code)
    assert tree is not None
    compile(res1.python_code, f"<qc_{command_id}>", "exec")


@pytest.mark.parametrize("command_id", [spec.id for spec in DEFAULT_REGISTRY.list_all()])
def test_every_command_negative_rejected_with_diagnostic(command_id: str) -> None:
    _pos_src, _expected_fragment, neg_src, expected_code = COMMAND_TEST_CASES[command_id]
    res = transpile_python(neg_src)
    assert res.ok is False, f"{command_id} hätte fehlschlagen müssen: {neg_src}"
    assert res.python_code is None
    assert len(res.errors) >= 1
    assert any(d.code == expected_code for d in res.errors), (
        f"{command_id}: erwartete {expected_code}, erhalten {[d.code for d in res.errors]}"
    )


# =============================================================================
# Tiefgehende Sandbox-Ausführungstests für jede Befehlsklasse (A–M)
# =============================================================================


def _transpile_and_run(
    qc_source: str,
    *,
    stdin_data: str = "",
    allow_file_ops: bool = False,
) -> tuple[str, str]:
    res = transpile_python(qc_source)
    assert res.ok is True, f"Transpile-Fehler: {res.diagnostics}"
    assert res.python_code is not None
    ast.parse(res.python_code)
    compile(res.python_code, "<sandbox_test>", "exec")
    sb = run_python_sandboxed(
        res.python_code,
        stdin_data=stdin_data,
        allow_file_ops=allow_file_ops,
        timeout_seconds=3.0,
    )
    assert sb.ok is True, f"Sandbox-Fehler (blocked={sb.blocked}, stderr={sb.stderr})"
    return res.python_code, sb.stdout


class TestSandboxExecutionAllClasses:
    def test_class_a_runtime_and_control(self) -> None:
        qc = (
            "A1(0.01)\n"
            "A2\n"
            'B1(N"g", 10)\n'
            'A4(L1(g, 10), N"muss 10 sein")\n'
            'B1(N"tmp", 99)\n'
            'A5(N"tmp")\n'
            'E1(N"inc_global"){\n'
            '    A6(N"g")\n'
            '    B2(N"g", 5)\n'
            "}\n"
            'E3(N"inc_global")\n'
            'E1(N"outer"){\n'
            '    B1(N"v", 1)\n'
            '    E1(N"inner"){\n'
            '        A7(N"v")\n'
            '        B2(N"v", 41)\n'
            "    }\n"
            '    E3(N"inner")\n'
            "    E2(v)\n"
            "}\n"
            'M1(N"CM"){\n'
            '    E1(N"__enter__", N"self"){ E2(N"entered") }\n'
            '    E1(N"__exit__", N"self", N"a", N"b", N"c"){ E2(False) }\n'
            "}\n"
            'A8(M2(N"CM"), N"val"){ F1(N"ctx:", val) }\n'
            'F1(N"g:", g, N"nonlocal:", E3(N"outer"), N"t:", A9(42), N"id_ok:", L3(A10(g), 0))\n'
        )
        py, out = _transpile_and_run(qc)
        assert "import time" in py
        assert "ctx: entered" in out
        assert "g: 15 nonlocal: 42 t: <class 'int'> id_ok: True" in out

        # A3 (sys.exit) erzeugt gültiges Python mit import sys (bei allow_sys=True zulässig)
        a3_res = transpile_python("A3(0)")
        assert a3_res.ok and a3_res.python_code is not None
        assert "import sys" in a3_res.python_code
        assert audit_python_code(a3_res.python_code, allow_sys=True).safe is True

    def test_class_b_variables_casts_and_strings(self) -> None:
        qc = (
            'B1(N"x", 10)\n'
            'B2(N"x", 5)\n'
            'B3(N"x", 3)\n'
            'B4(N"x", 2)\n'
            'B5(N"x", 4)\n'
            'F1(x, B6(N"7"), B7(N"2.5"), B8(99), B9(0))\n'
            'F1(B10(N"ab"), B11(N"CD"), B12(N"  hi  "), B12(N"__ok__", N"_"))\n'
            'B1(N"parts", B13(N"a,b,c", N","))\n'
            'F1(B14(N"-", parts), B15(N"foo bar", N"bar", N"baz"))\n'
            'F1(B16(N"qodely", N"qo"), B17(N"app.py", N".py"), B18(N"qodely", N"del"))\n'
        )
        _py, out = _transpile_and_run(qc)
        lines = out.strip().splitlines()
        assert lines[0] == "6.0 7 2.5 99 False"
        assert lines[1] == "AB cd hi ok"
        assert lines[2] == "a-b-c foo baz"
        assert lines[3] == "True True 2"

    def test_class_c_conditionals_and_ternary(self) -> None:
        qc = (
            'E1(N"classify", N"n"){\n'
            '    C1(L3(n, 0)){ E2(N"pos") }\n'
            '    C2(L1(n, 0)){ E2(N"zero") }\n'
            '    C3{ E2(N"neg") }\n'
            "}\n"
            'F1(E3(N"classify", 5), E3(N"classify", 0), E3(N"classify", -3))\n'
            'F1(C4(L3(5, 2), N"gross", N"klein"))\n'
        )
        _py, out = _transpile_and_run(qc)
        assert out.strip().splitlines() == ["pos zero neg", "gross"]

    def test_class_d_loops_and_iterators(self) -> None:
        qc = (
            'B1(N"collected", G1())\n'
            'D1(N"i", D3(0, 10, 2)){\n'
            "    C1(L1(i, 2)){ D5 }\n"
            "    C1(L1(i, 8)){ D4 }\n"
            "    G9(collected, i)\n"
            "}\n"
            'B1(N"w", 0)\n'
            "D2(L5(w, 3)){\n"
            '    B2(N"w", 1)\n'
            "}\n"
            'B1(N"enum_res", G18(N"p", D6(G1(N"a", N"b"), 1), p))\n'
            'B1(N"zip_res", G18(N"p", D7(G1(1, 2), G1(N"x", N"y")), p))\n'
            'B1(N"rev_res", G18(N"x", D8(G1(1, 2, 3)), x))\n'
            "F1(collected, w)\n"
            "F1(enum_res, zip_res, rev_res)\n"
        )
        _py, out = _transpile_and_run(qc)
        lines = out.strip().splitlines()
        assert lines[0] == "[0, 4, 6] 3"
        assert lines[1] == "[(1, 'a'), (2, 'b')] [(1, 'x'), (2, 'y')] [3, 2, 1]"

    def test_class_e_functions_lambda_yield_map_filter_kwargs(self) -> None:
        qc = (
            'E1(N"counter", N"n"){\n'
            '    D1(N"i", D3(n)){ E4(K1(i, 10)) }\n'
            "}\n"
            'E1(N"greet", N"name", N"prefix"){\n'
            '    E2(F3(N"{} {}", prefix, name))\n'
            "}\n"
            'B1(N"gen_vals", G18(N"v", E3(N"counter", 3), v))\n'
            'B1(N"doubled", E7(E5(N"x", K3(x, 2)), G1(1, 2, 3)))\n'
            'B1(N"positives", E8(E5(N"x", L3(x, 0)), G1(-2, 0, 3, 5)))\n'
            'F1(gen_vals, doubled, positives)\n'
            'F1(E3(N"greet", N"Ada", E6(N"prefix", N"Hi")))\n'
        )
        _py, out = _transpile_and_run(qc)
        lines = out.strip().splitlines()
        assert lines[0] == "[10, 11, 12] [2, 4, 6] [3, 5]"
        assert lines[1] == "Hi Ada"

    def test_class_f_io_and_formatting(self) -> None:
        qc = (
            'B1(N"user", F2())\n'
            'F1(N"A", N"B", E6(N"sep", N"|"))\n'
            'F1(F3(N"Hallo {u}!", E6(N"u", user)))\n'
            'F1(F4(N"hi"), F5(3.14159, N".2f"))\n'
        )
        _py, out = _transpile_and_run(qc, stdin_data="Qodely\n")
        assert out.strip().splitlines() == [
            "A|B",
            "Hallo Qodely!",
            "'hi' 3.14",
        ]

        # F6 (stderr_write) erzeugt sauberes Python inkl. import sys
        f6_res = transpile_python('F6(N"Warnung")')
        assert f6_res.ok and f6_res.python_code is not None
        assert "import sys" in f6_res.python_code
        assert audit_python_code(f6_res.python_code, allow_sys=True).safe is True

    def test_class_g_collections_slicing_comprehensions(self) -> None:
        qc = (
            'B1(N"xs", G1(3, 1, 2))\n'
            "G9(xs, 4)\n"
            "G10(xs, G1(5, 6))\n"
            "G6(xs, 0, 30)\n"
            'B1(N"popped", G11(xs))\n'
            "G12(xs, 1)\n"
            'B1(N"s_empty", G3())\n'
            'B1(N"s_vals", G3(1, 2, 2))\n'
            'B1(N"t0", G4())\n'
            'B1(N"t1", G4(7))\n'
            'B1(N"t2", G4(7, 8))\n'
            'B1(N"d", G2(N"a", 1, N"b", 2))\n'
            'B1(N"sl", G7(xs, 1, None, 2))\n'
            'B1(N"comp", G18(N"x", D3(6), K3(x, x), L1(K6(x, 2), 0)))\n'
            "F1(xs, popped, G5(xs, 0), G8(xs), G13(xs, True))\n"
            "F1(G8(s_empty), G13(s_vals), t0, t1, t2)\n"
            'F1(G14(d, N"a"), G14(d, N"missing", 99), G15(d), G16(d), G17(d))\n'
            "F1(sl, comp)\n"
        )
        _py, out = _transpile_and_run(qc)
        lines = out.strip().splitlines()
        assert lines[0] == "[30, 2, 4, 5] 6 30 4 [30, 5, 4, 2]"
        assert lines[1] == "0 [1, 2] () (7,) (7, 8)"
        assert lines[2] == "1 99 ['a', 'b'] [1, 2] [('a', 1), ('b', 2)]"
        assert lines[3] == "[2, 5] [0, 4, 16]"

    def test_class_h_file_and_dir_ops_in_sandbox(self) -> None:
        qc = (
            'H6(N"sub/dir")\n'
            'H2(N"sub/dir/daten.txt", N"Zeile 1\\n")\n'
            'H3(N"sub/dir/daten.txt", N"Zeile 2\\n")\n'
            'B1(N"exists", H5(N"sub/dir/daten.txt"))\n'
            'B1(N"inhalt", H1(N"sub/dir/daten.txt"))\n'
            'B1(N"zeilen", H4(N"sub/dir/daten.txt"))\n'
            'B1(N"eintraege", H7(N"sub/dir"))\n'
            "F1(exists, G8(zeilen), zeilen)\n"
            'F1(B17(G5(eintraege, 0), N"daten.txt"))\n'
            'F1(B12(inhalt))\n'
        )
        py, out = _transpile_and_run(qc, allow_file_ops=True)
        assert "from pathlib import Path" in py
        lines = out.strip().splitlines()
        assert lines[0] == "True 2 ['Zeile 1', 'Zeile 2']"
        assert lines[1] == "True"
        assert lines[2] == "Zeile 1"
        assert lines[3] == "Zeile 2"

    def test_class_i_exceptions_full_chain_and_raise(self) -> None:
        qc = (
            'E1(N"test_div", N"a", N"b"){\n'
            '    B1(N"log", G1())\n'
            "    I1{\n"
            '        C1(L5(a, 0)){ I5(N"ValueError", N"negativ") }\n'
            '        B1(N"q", K4(a, b))\n'
            '    } I2(N"ZeroDivisionError", N"e"){\n'
            '        G9(log, N"zero")\n'
            '    } I2(N"ValueError", N"e"){\n'
            '        G9(log, B8(e))\n'
            "    } I4{\n"
            "        G9(log, q)\n"
            "    } I3{\n"
            '        G9(log, N"fin")\n'
            "    }\n"
            "    E2(log)\n"
            "}\n"
            'F1(E3(N"test_div", 10, 2))\n'
            'F1(E3(N"test_div", 10, 0))\n'
            'F1(E3(N"test_div", -1, 2))\n'
        )
        _py, out = _transpile_and_run(qc)
        assert out.strip().splitlines() == [
            "[5.0, 'fin']",
            "['zero', 'fin']",
            "['negativ', 'fin']",
        ]

    def test_class_j_modules_and_imports(self) -> None:
        qc = (
            'J1(N"json")\n'
            'J2(N"math", N"m")\n'
            'J3(N"math", N"pi")\n'
            'J4(N"math", N"sqrt", N"wurzel")\n'
            'B1(N"encoded", J5(N"json", N"dumps", G2(N"ok", True)))\n'
            'F1(encoded, K10(pi, 2), K10(J6(N"m", N"e"), 2), E3(N"wurzel", 16))\n'
        )
        _py, out = _transpile_and_run(qc)
        assert out.strip() == '{"ok": true} 3.14 2.72 4.0'

    def test_class_k_math_and_auto_import(self) -> None:
        qc = (
            "F1(K1(1, 2, 3), K2(10, 4), K3(2, 3, 4), K4(7, 2), K5(7, 2), K6(7, 2))\n"
            "F1(K7(-2, 3), K8(-5), K9(-7), K10(3.14159, 2))\n"
            "F1(K11(25), K12(3.9), K13(3.1))\n"
            "F1(K14(3, 1, 2), K15(3, 1, 2), K16(G1(1, 2, 3, 4)))\n"
        )
        py, out = _transpile_and_run(qc)
        assert py.startswith("import math\n\n")
        assert out.strip().splitlines() == [
            "6 6 24 3.5 3 1",
            "-8 5 7 3.14",
            "5.0 3 4",
            "1 3 10",
        ]

    def test_class_l_comparisons_and_logic(self) -> None:
        qc = (
            'B1(N"v", 1)\n'
            "F1(L1(2, 2), L2(2, 3), L3(3, 2), L4(2, 2), L5(1, 2), L6(2, 2))\n"
            "F1(L7(True, True), L8(False, True), L9(False))\n"
            "F1(L10(2, G1(1, 2)), L11(9, G1(1, 2)), L12(None, None), L13(v, None))\n"
            "F1(L14(G1(True, 1)), L15(G1(False, 0, True)))\n"
        )
        _py, out = _transpile_and_run(qc)
        assert out.strip().splitlines() == [
            "True True True True True True",
            "True True True",
            "True True True True",
            "True True",
        ]

    def test_class_m_oop_inheritance_super_isinstance_hasattr(self) -> None:
        qc = (
            'M1(N"Tier"){\n'
            '    E1(N"__init__", N"self", N"name"){\n'
            '        M4(self, N"name", name)\n'
            "    }\n"
            '    E1(N"info", N"self"){\n'
            '        E2(M3(self, N"name"))\n'
            "    }\n"
            "}\n"
            'M1(N"Hund", N"Tier"){\n'
            '    E1(N"__init__", N"self", N"name", N"laut"){\n'
            '        M6(N"__init__", name)\n'
            '        M4(self, N"laut", laut)\n'
            "    }\n"
            '    E1(N"sprich", N"self"){\n'
            '        E2(F3(N"{}: {}", M6(N"info"), M3(self, N"laut")))\n'
            "    }\n"
            "}\n"
            'B1(N"h", M2(N"Hund", N"Bello", N"Wuff"))\n'
            'F1(M5(h, N"sprich"), M7(h, N"Tier"), M8(h, N"laut"), M8(h, N"fehlt"))\n'
        )
        _py, out = _transpile_and_run(qc)
        assert out.strip() == "Bello: Wuff True True False"

        # M9 (getattr) und M10 (setattr) transpilieren gültig, werden aber aus Sicherheit in der Sandbox blockiert
        m9_m10 = transpile_python('M1(N"X"){ A2 }\nB1(N"o", M2(N"X"))\nM10(o, N"a", 5)\nF1(M9(o, N"a", 0))')
        assert m9_m10.ok and m9_m10.python_code is not None
        ast.parse(m9_m10.python_code)
        compile(m9_m10.python_code, "<m9_m10>", "exec")
        sb = run_python_sandboxed(m9_m10.python_code)
        assert sb.blocked is True
        assert any(f.code == "SEC020" for f in sb.findings)
