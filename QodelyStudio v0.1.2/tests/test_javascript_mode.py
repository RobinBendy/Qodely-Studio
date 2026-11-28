"""Automatisierte Tests für den eigenständigen JavaScript-Modus (v0.1.1-js MVP)."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

from qodely_cheap.common.exporter import export_js_file
from qodely_cheap.modes import get_mode
from qodely_cheap.modes.javascript import (
    DEFAULT_JS_REGISTRY,
    JavaScriptMode,
    transpile_javascript,
    validate_javascript,
)

HAS_NODE = shutil.which("node") is not None


def test_get_mode_returns_javascript_mode_and_exports_json_md() -> None:
    mode = get_mode("javascript")
    assert isinstance(mode, JavaScriptMode)
    assert mode.info.id == "javascript"
    assert mode.info.implemented is True
    assert mode.info.file_extension == ".js"

    reg_json = mode.export_registry_json()
    assert reg_json["mode"] == "javascript"
    assert reg_json["total_commands"] == len(DEFAULT_JS_REGISTRY.list_all())
    assert reg_json["total_commands"] >= 55

    md = DEFAULT_JS_REGISTRY.to_markdown()
    assert "JavaScript" in md
    assert "`F1`" in md
    assert "`M1`" in md


def test_js_all_registry_examples_transpile_deterministically_and_pass_node_check(
    tmp_path: Path,
) -> None:
    """Prüft alle 87 JS-Befehlsbeispiele auf Determinismus und echte Node.js-Syntaxgültigkeit."""
    for spec in DEFAULT_JS_REGISTRY.list_all():
        assert spec.examples, f"Kein Beispiel für JS-Befehl {spec.id}"
        src = spec.examples[0]["qodely"]
        res1 = transpile_javascript(src)
        res2 = transpile_javascript(src)
        assert res1.ok is True, f"{spec.id} fehlgeschlagen: {res1.diagnostics}"
        assert res1.js_code is not None
        assert res1.output_code == res1.js_code
        assert res1.js_code == res2.js_code  # Strikt deterministisch

        if HAS_NODE:
            js_file = tmp_path / f"{spec.id}.mjs"
            js_file.write_text(res1.js_code, encoding="utf-8")
            proc = subprocess.run(
                ["node", "--check", str(js_file)],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )
            assert proc.returncode == 0, f"node --check fehlgeschlagen für {spec.id}: {proc.stderr}\n{res1.js_code}"


def test_js_compact_konto_executes_in_node_and_is_shorter_than_js() -> None:
    src = (
        "M1(Konto, inhaber, stand){\n"
        "  E1(abheben, betrag){\n"
        '    C1(betrag > this.stand){ I4(N"Zu wenig") }\n'
        "    B4(this.stand, betrag); E2(this.stand)\n"
        "  }\n"
        "}\n"
        'B2(k, M2(Konto, N"Ada", 100))\n'
        'F1(N"Stand: {k.abheben(35)} EUR")\n'
        'I1{ k.abheben(200) } I2(err){ F1(N"Abgefangen:", err.message) }\n'
    )
    res = transpile_javascript(src)
    assert res.ok is True, res.diagnostics
    assert res.js_code is not None
    assert "class Konto {" in res.js_code
    assert "constructor(inhaber, stand)" in res.js_code
    assert "const k = new Konto" in res.js_code
    assert len(src) < len(res.js_code)

    if HAS_NODE:
        proc = subprocess.run(
            ["node", "-e", res.js_code],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout == "Stand: 65 EUR\nAbgefangen: Zu wenig\n"


def test_js_rejects_n_literal_for_numbers_and_unknown_commands() -> None:
    res_num = validate_javascript('A1(N"100")')
    assert res_num.ok is False
    assert any(d.code == "VAL004" for d in res_num.diagnostics)

    res_unknown = validate_javascript("A99()")
    assert res_unknown.ok is False
    assert any(d.code == "VAL001" for d in res_unknown.diagnostics)


def test_export_js_file_utf8_overwrite_and_traversal_protection(tmp_path: Path) -> None:
    first = export_js_file('console.log("Hallo Ümläut");', "app.js", base_dir=tmp_path)
    assert first.ok is True
    assert first.path == tmp_path / "app.js"
    assert (tmp_path / "app.js").read_text(encoding="utf-8") == 'console.log("Hallo Ümläut");\n'

    blocked_overwrite = export_js_file("console.log(2);", "app.js", base_dir=tmp_path, overwrite=False)
    assert blocked_overwrite.ok is False

    traversal = export_js_file("console.log(1);", "../evil.js", base_dir=tmp_path)
    assert traversal.ok is False


def test_js_rejects_duplicate_declarations_and_protected_globals() -> None:
    """Regressionstest: Doppelte Klassen/Funktionen und Überschattung geschützter Globals (console/Math) werden abgewiesen."""
    r_dup_cls = validate_javascript("M1(Konto) {\n}\nM1(Konto) {\n}\n")
    assert r_dup_cls.ok is False
    assert any(d.code == "VAL007" for d in r_dup_cls.diagnostics)

    r_dup_fn = validate_javascript("E1(f) {\n    F1(1)\n}\nE1(f) {\n    F1(2)\n}\n")
    assert r_dup_fn.ok is False
    assert any(d.code == "VAL007" for d in r_dup_fn.diagnostics)

    for g in ("console", "Math", "JSON"):
        r_shadow = validate_javascript(f"B1({g}, 1)\nF1({g})\n")
        assert r_shadow.ok is False, f"Überschattung von '{g}' hätte abgelehnt werden müssen"
        assert any(d.code == "VAL004" for d in r_shadow.diagnostics)


def test_js_slicing_arrays_and_strings_runs_in_sandbox() -> None:
    """Bug #1: Slicing xs[a:b], xs[:b], xs[a:], xs[:], negative Indizes & Step (::2, ::-1) in JS."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "xs = [10, 20, 30, 40, 50]\n"
        's = N"abcdef"\n'
        "F A4(xs[1:4])\n"
        "F A4(xs[:3])\n"
        "F A4(xs[2:])\n"
        "F A4(xs[:])\n"
        "F A4(xs[-2:])\n"
        "F A4(xs[::2])\n"
        "F A4(xs[::-1])\n"
        "F A4(xs[1:5:2])\n"
        'F N"{s[1:4]}|{s[:3]}|{s[2:]}|{s[::2]}|{s[::-1]}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics
    assert ".slice(1, 4)" in res.js_code
    assert ".slice(0, 3)" in res.js_code
    assert ".slice(2)" in res.js_code
    assert ".slice()" in res.js_code

    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == (
            "[20,30,40]\n"
            "[10,20,30]\n"
            "[30,40,50]\n"
            "[10,20,30,40,50]\n"
            "[40,50]\n"
            "[10,30,50]\n"
            "[50,40,30,20,10]\n"
            "[20,40]\n"
            "bcd|abc|cdef|ace|fedcba\n"
        )

    bad_step = validate_javascript("xs = [1, 2, 3]\nF xs[::0]\n")
    assert bad_step.ok is False
    assert any(d.code == "VAL007" for d in bad_step.diagnostics)


def test_js_clean_for_range_loops_and_no_idx_shadowing() -> None:
    """Bug #2 & #7: D i, 1..6 erzeugt sauberes for(let i=...), und standalone Range nutzt _idx statt i."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "s1 = 0\n"
        "D i, 1..6 { s1 += i }\n"
        "s2 = 0\n"
        "D k, 1..10..2 { s2 += k }\n"
        "down = []\n"
        "D d, 5..0..-1 { G7(down, d) }\n"
        "i = 10\n"
        "r = i..15\n"
        "sum_j = 0\n"
        "D j, i..15 { sum_j += j }\n"
        'F N"{s1}|{s2}|{A4(down)}|{A4(r)}|{sum_j}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics
    assert "for (let i = 1; i < 6; i++)" in res.js_code
    assert "for (let k = 1; k < 10; k += 2)" in res.js_code
    assert "for (let d = 5; d > 0; d += -1)" in res.js_code
    assert "(_, _idx) =>" in res.js_code
    assert "(_, i) =>" not in res.js_code

    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "15|25|[5,4,3,2,1]|[10,11,12,13,14]|60\n"


def test_js_paren_free_i4_and_f3_and_compound_index_assign() -> None:
    """Bug #4 & #5: Klammerloses I4/F3 sowie Verbund-Indexzuweisungen (+=, -=, *=, /=) in JS und Python."""
    from qodely_cheap.modes.python.pipeline import transpile_python
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "xs = [10, 20, 30, 40]\n"
        "xs[0] += 5\n"
        "xs[1] -= 3\n"
        "xs[2] *= 2\n"
        "xs[3] /= 4\n"
        'd = {N"k": 10}\n'
        'd[N"k"] += 7\n'
        'I1 { I4 N"boom" } I2(e) { F e.message }\n'
        'F3 N"warn_ok"\n'
        'F N"{A4(xs)}|{d[N\\"k\\"]}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics
    assert 'throw new Error("boom");' in res.js_code
    assert 'console.warn("warn_ok");' in res.js_code

    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "boom\n[15,17,60,10]|17\n"
        assert "warn_ok" in sb.stderr

    # Bug #5 auch im Python-Modus prüfen
    py_src = (
        "xs = [10, 20, 30, 40]\n"
        "xs[0] += 5; xs[1] -= 3; xs[2] *= 2; xs[3] /= 4\n"
        'd = {N"k": 10}; d[N"k"] += 7\n'
        'F N"{xs}|{d[N\\"k\\"]}"\n'
    )
    py_res = transpile_python(py_src)
    assert py_res.ok and py_res.python_code is not None, py_res.diagnostics
    sb_py = run_code_sandboxed("python", py_res.python_code)
    assert sb_py.ok is True, sb_py.stderr
    assert sb_py.stdout == "[15, 17, 60, 10.0]|17\n"


def test_js_in_and_not_in_work_for_arrays_strings_sets_and_objects() -> None:
    """Bug #8: 'in' und 'not in' funktionieren ohne TypeError auf Arrays, Strings, Sets und Objekten."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "arr = [1, 2, 3]\n"
        'txt = N"hello"\n'
        "st = G3(10, 20)\n"
        'obj = {N"a": 1, N"b": 2}\n'
        "r1 = 2 in arr and 9 not in arr\n"
        'r2 = N"ell" in txt and N"xyz" not in txt\n'
        "r3 = 20 in st and 30 not in st\n"
        'r4 = N"a" in obj and N"z" not in obj and N"toString" not in obj\n'
        'r5 = N"x" in {N"x": 9} and 5 in G3(5, 6) and 2 in [1, 2]\n'
        'F N"{r1}|{r2}|{r3}|{r4}|{r5}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics

    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "true|true|true|true|true\n"


@pytest.mark.parametrize(
    "bad_src",
    [
        "B2(x, 10)\nB1(x, 20)\n",
        "B2(x, 10)\nx = 20\n",
        "B2(x, 10)\nx += 5\n",
        "B2(x, 10)\nx -= 1\n",
        "B2(x, 10)\nx *= 2\n",
        "B2(x, 10)\nx /= 2\n",
        "B2(x, 10)\nC True { x = 30 }\n",
        "B2(x, 10)\nB2(x, 20)\n",
        "B2(x, 10)\nE f { x /= 2 }\n",
    ],
)
def test_js_const_b2_reassignment_rejected_with_val007(bad_src: str) -> None:
    """Bug #9: Neuzuweisung oder Doppeldeklaration von B2 (const) wird mit VAL007 abgelehnt."""
    res = validate_javascript(bad_src)
    assert res.ok is False, f"Hätte VAL007 auslösen müssen: {bad_src}"
    assert any(d.code == "VAL007" for d in res.diagnostics)


def test_js_const_valid_property_mutation_and_sibling_scopes_allowed() -> None:
    """Bug #9 Gegenprobe: Attributmutation auf const-Objekt, Geschwisterblöcke und Parameter-Shadowing bleiben erlaubt."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        'B2(obj, {N"a": 1})\n'
        "obj.a = 5\n"
        "B2(x, 10)\n"
        "E inc, x => x + 1\n"
        "C True { B2(y, 1); F y } O { B2(y, 2); F y }\n"
        'F N"{obj.a}|{inc(x)}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics
    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "1\n5|11\n"


def test_js_div_assign_avoids_tdz_and_executes_cleanly() -> None:
    """Bug #10: '/=' erzeugt sauberes 'x /= val;' ohne TDZ 'let x = x / val;'."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "x = 40\n"
        "x /= 2\n"
        "E half { x /= 4 }\n"
        "half()\n"
        "M1(Box, v) {\n"
        "  E1(shrink, k) { self.v /= k }\n"
        "}\n"
        "b = Box(18)\n"
        "b.shrink(3)\n"
        'F N"{x}|{b.v}"\n'
    )
    res = transpile_javascript(src)
    assert res.ok and res.js_code is not None, res.diagnostics
    assert "let x = x /" not in res.js_code
    assert "x /= 2;" in res.js_code
    assert "x /= 4;" in res.js_code
    assert "this.v /= k;" in res.js_code

    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "5|6\n"


def test_js_ultra_compact_program_is_shorter_than_js_and_runs() -> None:
    """End-to-End Kompakt-Check für JS: kürzer als erzeugtes JavaScript und lauffähig in Node."""
    from qodely_cheap.security import run_code_sandboxed

    qc = (
        "E sq,n=>n*n\n"
        "xs=[2,4,6,8]\n"
        "xs[0]+=3\n"
        "s=0\n"
        "D i,1..5{s+=sq(i)}\n"
        "s/=2\n"
        'm={N"ok":xs[1:3]}\n'
        'C N"ok" in m{F N"{s}|{A4(m[N\\"ok\\"])}|{xs[0]}"}\n'
    )
    res = transpile_javascript(qc)
    assert res.ok and res.js_code is not None, res.diagnostics
    assert len(qc.strip()) < len(res.js_code.strip())
    if HAS_NODE:
        sb = run_code_sandboxed("javascript", res.js_code)
        assert sb.ok is True, sb.stderr
        assert sb.stdout == "15|[4,6]|5\n"

