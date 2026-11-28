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


def test_ultra_compact_all_five_studio_examples_are_shorter_than_python_and_run() -> None:
    """Garantiert empirisch, dass ALLE 5 Studio-Python-Beispiele spürbar kürzer als Python sind und laufen."""
    from qodely_cheap.studio.server import STUDIO_EXAMPLES

    for ex in STUDIO_EXAMPLES:
        qc = ex["source"].strip()
        res = transpile_python(qc)
        assert res.ok and res.python_code is not None, (ex["id"], res.diagnostics)
        py = res.python_code.strip()
        assert len(qc) < len(py), (
            f"Beispiel '{ex['id']}' muss kürzer als Python sein: QC={len(qc)} vs PY={len(py)}"
        )
        sb = run_python_sandboxed(py)
        assert sb.ok is True, (ex["id"], sb.stderr)


def test_ultra_compact_single_letter_aliases_assignments_ranges_arrows_and_literals() -> None:
    """Prüft alle 8 Ultra-Kompakt-Hebel (DEC-017) inkl. Sandbox-Ausführung und Längenvergleich."""
    qc = (
        "E add,a,b=>a+b\n"
        "xs=[1,2,3,4]\n"
        "xs[0]=10\n"
        "d={N\"k\":xs[:3]}\n"
        "s=0\n"
        "D i,1..5{s+=i}\n"
        "w=0;W w<2{w+=1}\n"
        "tag=s>5?N\"ok\":N\"no\"\n"
        "C w==2{P N\"{add(s,w)}|{d[N\\\"k\\\"]}|{tag}\"}Q w==1{F N\"one\"}O{F N\"zero\"}\n"
    )
    res = transpile_python(qc)
    assert res.ok and res.python_code is not None, res.diagnostics
    py = res.python_code.strip()
    assert len(qc.strip()) < len(py)
    sb = run_python_sandboxed(py)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "12|[10, 2, 3]|ok\n"


def test_ultra_compact_works_in_javascript_and_java_modes_too() -> None:
    """Prüft Ultra-Kompakt-Syntax (=>, =, +=, [], xs[i], C/O, F) auch im JavaScript- & Java-Modus."""
    from qodely_cheap.modes.java import transpile_java
    from qodely_cheap.modes.javascript import transpile_javascript
    from qodely_cheap.security import run_code_sandboxed

    js_qc = 'E add,a,b=>a+b\nxs=[1,2,3]\nx=10;x+=5\nF N"JS={add(x,xs[2])}"\n'
    tr_js = transpile_javascript(js_qc)
    assert tr_js.ok and tr_js.js_code is not None, tr_js.diagnostics
    assert len(js_qc.strip()) < len(tr_js.js_code.strip())
    sb_js = run_code_sandboxed("javascript", tr_js.js_code)
    assert sb_js.ok and sb_js.stdout == "JS=18\n"

    java_qc = 'E add,a,b=>a+b\nx=10;x+=5\nC x>10{F N"Java={add(x,7)}"}O{F N"no"}\n'
    tr_java = transpile_java(java_qc)
    assert tr_java.ok and tr_java.java_code is not None, tr_java.diagnostics
    assert len(java_qc.strip()) < len(tr_java.java_code.strip())
    sb_java = run_code_sandboxed("java", tr_java.java_code)
    assert sb_java.ok and sb_java.stdout == "Java=22\n"


def test_paren_free_block_header_with_inner_expression_command_before_lbrace() -> None:
    """Regressionstest: D i,0..G8(xs){...} lässt '{' sauber beim äußeren Block-Befehl."""
    qc = 'xs=[10,20,30]\ns=0\nD i,0..G8(xs){s+=xs[i]}\nF s\n'
    res = transpile_python(qc)
    assert res.ok and res.python_code is not None, res.diagnostics
    sb = run_python_sandboxed(res.python_code)
    assert sb.ok and sb.stdout == "60\n"


