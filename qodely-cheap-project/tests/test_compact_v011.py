"""Tests für das v0.1.1 Kompakt-Sprachupgrade (DEC-012): kürzer als Python & abwärtskompatibel."""

from __future__ import annotations

import ast

import pytest

from qodely_cheap.modes.python.pipeline import transpile_python, validate_python
from qodely_cheap.security.sandbox import run_python_sandboxed


def test_compact_konto_is_shorter_than_python_and_runs_identically() -> None:
    """Beweist: Kompaktes v0.1.1-Konto-Programm ist deutlich kürzer als Python und läuft exakt."""
    src = (
        "M1(Konto, inhaber, stand){\n"
        "  E1(abheben, betrag){\n"
        '    C1(betrag>self.stand){I5(ValueError,N"Guthaben reicht nicht aus")}\n'
        "    B3(self.stand, betrag); E2(self.stand)\n"
        "  }\n"
        "}\n"
        'B1(konto, Konto(N"Ada", 100))\n'
        'F1(N"Neuer Stand: {konto.abheben(35)} EUR")\n'
        'I1{konto.abheben(200)}I2(ValueError,err){F1(N"Abgefangen:",err)}'
        'I3{F1(N"Endstand für {konto.inhaber}: {konto.stand} EUR")}\n'
    )

    res = transpile_python(src)
    assert res.ok is True, res.diagnostics
    assert res.python_code is not None
    assert res.ast_valid is True
    ast.parse(res.python_code)
    compile(res.python_code, "<compact_konto>", "exec")

    # Determinismus
    res2 = transpile_python(src)
    assert res2.python_code == res.python_code

    # Zielprüfung: Qodely-Cheap v0.1.1 ist deutlich kürzer als der erzeugte Python-Code!
    assert len(src) < len(res.python_code), (
        f"Erwartete kürzeren Qodely-Code, aber {len(src)} >= {len(res.python_code)}"
    )

    # Isolierte Ausführung in der Sandbox
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == (
        "Neuer Stand: 65 EUR\n"
        "Abgefangen: Guthaben reicht nicht aus\n"
        "Endstand für Ada: 65 EUR\n"
    )


def test_infix_operators_precedence_and_grouping() -> None:
    src = (
        "B1(a, 2 + 3 * 4)\n"
        "B1(b, (2 + 3) * 4)\n"
        "B1(c, 10 - 3 - 2)\n"
        "B1(d, 2 ** 3 ** 2)\n"
        "B1(ok, a == 14 and b == 20 and not (c != 5) and 3 in G1(1, 2, 3))\n"
        'F1(N"{a},{b},{c},{d},{ok}")\n'
    )
    res = transpile_python(src)
    assert res.ok is True, res.diagnostics
    assert res.python_code is not None
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "14,20,5,512,True\n"


def test_direct_identifiers_dot_calls_and_module_imports() -> None:
    src = (
        "J1(math)\n"
        "E1(add, x, y){ E2(x + y) }\n"
        "B1(r, add(10, 5))\n"
        'F1(N"sum={r}, root={math.sqrt(16)}")\n'
    )
    res = transpile_python(src)
    assert res.ok is True, res.diagnostics
    assert res.python_code is not None
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "sum=15, root=4.0\n"


def test_m1_inheritance_combined_with_auto_constructor_and_auto_self() -> None:
    src = (
        "M1(Tier, name){\n"
        '  E1(laut){ E2(N"{self.name}: ...") }\n'
        "}\n"
        "M1(Hund, Tier, name){\n"
        '  E1(laut){ E2(N"{self.name}: Wuff") }\n'
        "}\n"
        'B1(h, Hund(N"Rex"))\n'
        "F1(h.laut(), M7(h, Tier))\n"
    )
    res = transpile_python(src)
    assert res.ok is True, res.diagnostics
    assert res.python_code is not None
    assert "class Hund(Tier):" in res.python_code
    assert "def laut(self):" in res.python_code
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "Rex: Wuff True\n"


def test_n_literal_interpolation_and_f3_backward_compatibility() -> None:
    src = (
        'B1(who, N"Welt")\n'
        'F1(N"Hallo {who} {{escaped}}")\n'
        'F1(F3(N"Alt: {}", who))\n'
    )
    res = transpile_python(src)
    assert res.ok is True, res.diagnostics
    assert res.python_code is not None
    assert 'f"Hallo {who} {{escaped}}"' in res.python_code
    assert '"Alt: {}".format(who)' in res.python_code
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "Hallo Welt {escaped}\nAlt: Welt\n"


@pytest.mark.parametrize(
    "bad_src",
    [
        'F1(N"Kaputt: {1 + }")',
        'F1(N"Ungültiger Befehl: {Z9(1)}")',
        'B1(123, 5)',
        'B1(for, 5)',
    ],
)
def test_compact_syntax_rejects_invalid_expressions_cleanly(bad_src: str) -> None:
    res = validate_python(bad_src)
    assert res.ok is False
    assert res.diagnostics
