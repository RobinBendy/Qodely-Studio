"""Umfassende Tests für den eigenständigen Java-Modus von Qodely-Cheap (v0.1.1-java).

Verifiziert Determinismus, Befehlsregister (JSON/Markdown), Validator-Diagnosen,
echte `javac`-Kompilierung aller Registry-Beispiele, echte `java`-Ausführung
(OOP, Vererbung, try/catch/finally, Streams, Math, Switch) sowie `.java`-Export.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest

from qodely_cheap.common.exporter import export_java_file
from qodely_cheap.modes import get_mode
from qodely_cheap.modes.java import (
    DEFAULT_JAVA_REGISTRY,
    JavaMode,
    transpile_java,
    validate_java,
)

HAS_JAVAC = shutil.which("javac") is not None
HAS_JAVA = shutil.which("java") is not None


def _compile_and_run_java(java_code: str, tmp_dir: Path) -> subprocess.CompletedProcess[str]:
    src = tmp_dir / "Main.java"
    src.write_text(java_code, encoding="utf-8")
    comp = subprocess.run(
        ["javac", str(src)],
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    assert comp.returncode == 0, f"javac fehlgeschlagen:\n{comp.stderr}\n--- JAVA ---\n{java_code}"
    run = subprocess.run(
        ["java", "-cp", str(tmp_dir), "Main"],
        capture_output=True,
        text=True,
        timeout=10.0,
        check=False,
    )
    assert run.returncode == 0, f"java fehlgeschlagen:\n{run.stderr}\n--- JAVA ---\n{java_code}"
    return run


def test_get_mode_java_and_registry_exports() -> None:
    mode = get_mode("java")
    assert isinstance(mode, JavaMode)
    assert mode.info.id == "java"
    assert mode.info.file_extension == ".java"
    assert mode.info.implemented is True

    reg_json = mode.export_registry_json()
    assert reg_json["mode"] == "java"
    assert reg_json["total_commands"] >= 65
    assert reg_json["command_count"] == reg_json["total_commands"]
    assert len(reg_json["commands"]) == reg_json["total_commands"]
    assert all("command_class" in c and "id" in c for c in reg_json["commands"])

    reg_md = mode.export_registry_markdown()
    assert "Java" in reg_md
    assert "F1" in reg_md
    assert "M1" in reg_md


def test_java_transpiler_is_strictly_deterministic() -> None:
    source = (
        "M1(Account, owner, balance){\n"
        "  E1(deposit, amount){ B4(self.balance, amount) }\n"
        '  E1(summary){ E2(N"{self.owner}: {self.balance}") }\n'
        "}\n"
        'B1(acc, M2(Account, N"Ada", 100))\n'
        "acc.deposit(50)\n"
        "F1(acc.summary())\n"
    )
    r1 = transpile_java(source)
    r2 = transpile_java(source)
    assert r1.ok and r2.ok
    assert r1.java_code is not None
    assert r1.java_code == r2.java_code
    assert r1.output_code == r1.java_code
    assert r1.python_code is None
    assert r1.js_code is None


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_oop_and_try_catch_finally_compiles_and_executes(tmp_path: Path) -> None:
    source = (
        "M1(Account, owner, balance){\n"
        "  E1(deposit, amount){\n"
        "    B4(self.balance, amount)\n"
        "  }\n"
        "  E1(summary){\n"
        '    E2(N"{self.owner}: {self.balance}")\n'
        "  }\n"
        "}\n"
        'B1(acc, M2(Account, N"Ada", 100))\n'
        "acc.deposit(50)\n"
        "F1(acc.summary())\n"
        "I1{\n"
        '  I4(N"boom")\n'
        "} I2(err){\n"
        '  F1(N"caught: {err.getMessage()}")\n'
        "} I3{\n"
        '  F1(N"done")\n'
        "}\n"
    )
    res = transpile_java(source)
    assert res.ok and res.java_code is not None, res.diagnostics
    run = _compile_and_run_java(res.java_code, tmp_path)
    lines = [line.strip() for line in run.stdout.strip().splitlines()]
    assert lines == ["Ada: 150", "caught: boom", "done"]


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_functions_lists_streams_and_math_execute(tmp_path: Path) -> None:
    source = (
        "E1(square, n){ E2(n * n) }\n"
        "B1(nums, G1(1, 2, 3, 4, 5))\n"
        "B1(evens, G12(nums, E4(x, x % 2 == 0)))\n"
        "B1(doubled, G11(evens, E4(x, x * 2)))\n"
        'F1(N"sq={square(7)} doubled={doubled} root={K5(25)}")\n'
    )
    res = transpile_java(source)
    assert res.ok and res.java_code is not None, res.diagnostics
    run = _compile_and_run_java(res.java_code, tmp_path)
    assert "sq=49 doubled=[4, 8] root=5.0" in run.stdout


@pytest.mark.skipif(not HAS_JAVAC, reason="javac nicht installiert")
def test_all_java_registry_examples_transpile_and_compile(tmp_path: Path) -> None:
    batched_files: list[str] = []
    standalone_jobs: list[tuple[str, int, str]] = []
    checked = 0

    for cmd in DEFAULT_JAVA_REGISTRY.list_all():
        for idx, example in enumerate(cmd.examples):
            res = transpile_java(example)
            assert res.ok and res.java_code is not None, (
                f"Registry-Beispiel {cmd.id}[{idx}] fehlgeschlagen: {res.diagnostics}"
            )
            checked += 1
            if "package " in res.java_code:
                standalone_jobs.append((cmd.id, idx, res.java_code))
                continue
            cls_name = f"Main_{cmd.id}_{idx}"
            renamed = res.java_code.replace("public class Main", f"public class {cls_name}", 1)
            src = tmp_path / f"{cls_name}.java"
            src.write_text(renamed, encoding="utf-8")
            batched_files.append(str(src))

    if batched_files:
        comp = subprocess.run(
            ["javac", "-d", str(tmp_path / "out"), *batched_files],
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        assert comp.returncode == 0, f"javac Batch-Kompilierung fehlgeschlagen:\n{comp.stderr}"

    for cmd_id, idx, java_code in standalone_jobs:
        sub_dir = tmp_path / f"pkg_{cmd_id}_{idx}"
        sub_dir.mkdir(parents=True, exist_ok=True)
        src = sub_dir / "Main.java"
        src.write_text(java_code, encoding="utf-8")
        comp = subprocess.run(
            ["javac", str(src)],
            capture_output=True,
            text=True,
            timeout=20.0,
            check=False,
        )
        assert comp.returncode == 0, (
            f"javac fehlgeschlagen für {cmd_id}[{idx}]:\n{comp.stderr}\nCODE:\n{java_code}"
        )

    assert checked >= 65


def test_java_validation_rejects_invalid_commands_and_n_numbers() -> None:
    # Unbekannter Befehl im gültigen Befehlsformat [A-M][1-9][0-9]*
    r_unk = validate_java("M99(1)")
    assert not r_unk.ok
    assert any(d.code == "VAL001" for d in r_unk.diagnostics)

    # Rohstring ohne N"..."
    r_raw = validate_java('F1("Hallo")')
    assert not r_raw.ok
    assert any(d.code == "LEX001" for d in r_raw.diagnostics)

    # N"10" als Zahl in numerischem Parameter (z. B. K1 abs / D1 range)
    r_num = validate_java('F1(K1(N"10"))')
    assert not r_num.ok
    assert any(d.code == "VAL004" for d in r_num.diagnostics)


def test_export_java_file_utf8_overwrite_and_traversal(tmp_path: Path) -> None:
    java_code = 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hallo ÄÖÜ");\n    }\n}\n'
    exp1 = export_java_file(java_code, "Main", overwrite=False, base_dir=tmp_path)
    assert exp1.ok is True
    assert exp1.path is not None and exp1.path.suffix == ".java"
    assert exp1.path.read_text(encoding="utf-8") == java_code

    # Überschreibschutz
    exp2 = export_java_file(java_code, "Main.java", overwrite=False, base_dir=tmp_path)
    assert exp2.ok is False

    # Explizites Überschreiben
    exp3 = export_java_file(java_code, "Main.java", overwrite=True, base_dir=tmp_path)
    assert exp3.ok is True

    # Path Traversal blockiert
    exp_bad = export_java_file(java_code, "../evil.java", overwrite=True, base_dir=tmp_path)
    assert exp_bad.ok is False


def test_java_rejects_reserved_class_names_and_duplicates() -> None:
    """Regressionstest: M1(Main)/M1(String)/M1(System) sowie doppelte Klassen/Methoden werden abgewiesen."""
    for reserved in ("Main", "String", "System", "List"):
        r = validate_java(f'M1({reserved}) {{\n    E1(hi) {{\n        F1(N"hi")\n    }}\n}}')
        assert not r.ok, f"Reservierten Klassennamen '{reserved}' hätte abgelehnt werden müssen"
        assert any(d.code == "VAL004" for d in r.diagnostics)

    r_dup_cls = validate_java("M1(Konto) {\n}\nM1(Konto) {\n}\n")
    assert not r_dup_cls.ok
    assert any(d.code == "VAL007" for d in r_dup_cls.diagnostics)

    r_dup_fn = validate_java("E1(f) {\n    F1(1)\n}\nE1(f) {\n    F1(2)\n}\n")
    assert not r_dup_fn.ok
    assert any(d.code == "VAL007" for d in r_dup_fn.diagnostics)


def test_java_void_function_used_as_value_compiles(tmp_path: Path) -> None:
    """Regressionstest: Funktion ohne E2-Wert, die in Ausdrucksposition genutzt wird, erzeugt compilierbares Object + return null."""
    import subprocess

    src = "E1(logVal, a) {\n    F1(a)\n}\nF1(E3(logVal, 42))\n"
    res = transpile_java(src)
    assert res.ok and res.java_code is not None
    assert "static Object logVal(" in res.java_code
    assert "return null;" in res.java_code

    java_file = tmp_path / "Main.java"
    java_file.write_text(res.java_code, encoding="utf-8")
    proc = subprocess.run(["javac", "-d", str(tmp_path), str(java_file)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_cli_docs_default_paths_are_mode_specific(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Regressionstest: `qodely-cheap docs --mode java|javascript` überschreibt nicht die Python-Doku."""
    from qodely_cheap.cli import main as cli_main

    monkeypatch.chdir(tmp_path)
    assert cli_main(["docs", "--mode", "java"]) == 0
    assert (tmp_path / "docs" / "commands_java.json").is_file()
    assert (tmp_path / "docs" / "COMMAND_REFERENCE_JAVA.md").is_file()
    assert not (tmp_path / "docs" / "commands_python.json").exists()

    assert cli_main(["docs", "--mode", "javascript"]) == 0
    assert (tmp_path / "docs" / "commands_javascript.json").is_file()
    assert (tmp_path / "docs" / "COMMAND_REFERENCE_JS.md").is_file()


def test_java_none_literal_printing_and_to_string_sandbox() -> None:
    """Regressionstest: None in F1, F2, Multi-Arg F1 und L6 kompiliert und läuft ohne NPE."""
    from qodely_cheap.security import run_java_sandboxed

    src = 'F1(None)\nF2(None)\nF1(N"a", 1, True, None)\nF1(L6(None))\n'
    res = transpile_java(src)
    assert res.ok and res.java_code is not None
    assert "(Object) null" in res.java_code

    sb = run_java_sandboxed(res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "null\nnulla 1 true null\nnull\n"


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_slicing_lists_and_strings_runs_in_sandbox() -> None:
    """Bug #1: Slicing xs[a:b], xs[:b], xs[a:], xs[:], negative Indizes & Step (::2, ::-1) in Java."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "xs = [10, 20, 30, 40, 50]\n"
        's = N"abcdef"\n'
        "a = 1; b = 4\n"
        "F xs[1:4]\n"
        "F xs[:3]\n"
        "F xs[2:]\n"
        "F xs[:]\n"
        "F xs[-2:]\n"
        "F xs[::2]\n"
        "F xs[::-1]\n"
        "F xs[a:b]\n"
        'F N"{s[1:4]}|{s[:3]}|{s[2:]}|{s[-2:]}|{s[::2]}|{s[::-1]}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert "new ArrayList<>(xs.subList(1, 4))" in res.java_code
    assert "s.substring(1, 4)" in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == (
        "[20, 30, 40]\n"
        "[10, 20, 30]\n"
        "[30, 40, 50]\n"
        "[10, 20, 30, 40, 50]\n"
        "[40, 50]\n"
        "[10, 30, 50]\n"
        "[50, 40, 30, 20, 10]\n"
        "[20, 30, 40]\n"
        "bcd|abc|cdef|ef|ace|fedcba\n"
    )

    bad_step = validate_java("xs = [1, 2, 3]\nF xs[::0]\n")
    assert bad_step.ok is False
    assert any(d.code == "VAL007" for d in bad_step.diagnostics)

    bad_bound = validate_java('xs = [1, 2, 3]\nF xs[N"1":2]\n')
    assert bad_bound.ok is False
    assert any(d.code == "VAL004" for d in bad_bound.diagnostics)


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_range_loops_and_standalone_ranges_run_in_sandbox() -> None:
    """Bug #2: D i, 1..6 entpackt zu for(int i=1; i<6; i++) und standalone 1..6 nutzt IntStream.range."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "s1 = 0\n"
        "D i, 1..6 { s1 += i }\n"
        "s2 = 0\n"
        "D j, 1..10..2 { s2 += j }\n"
        "s3 = 0\n"
        "D k, 5..0..-1 { s3 += k }\n"
        "r = 1..6\n"
        "r2 = 1..10..2\n"
        "r3 = 5..0..-1\n"
        'F N"{s1}|{s2}|{s3}|{r}|{r2}|{r3}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert "for (int i = 1; i < 6; i++)" in res.java_code
    assert "for (int j = 1; j < 10; j += 2)" in res.java_code
    assert "import java.util.stream.IntStream;" in res.java_code
    assert "IntStream.range(1, 6)" in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "15|25|15|[1, 2, 3, 4, 5]|[1, 3, 5, 7, 9]|[5, 4, 3, 2, 1]\n"

    bad_step = validate_java("r = 1..6..0\n")
    assert bad_step.ok is False
    assert any(d.code == "VAL007" for d in bad_step.diagnostics)


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_d1_foreach_on_collections_maps_sets_strings_and_counting_int() -> None:
    """Bug #3: D x, xs { ... } erkennt Collections/Set/Map/String als for-each und Zahlen als Zählschleife."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "xs = [10, 20, 30]\n"
        "sum_list = 0\n"
        "D x, xs { sum_list += x }\n"
        "sum_inline = 0\n"
        "D v, [1, 2, 3] { sum_inline += v }\n"
        "st = G3(4, 5)\n"
        "sum_set = 0\n"
        "D u, st { sum_set += u }\n"
        'm = {N"a": 1, N"b": 2}\n'
        'keys = N""\n'
        "D k, m { keys += k }\n"
        'word = N"hi"\n'
        "chars = 0\n"
        "D c, word { chars += 1 }\n"
        "lit_chars = 0\n"
        'D ch, N"abc" { lit_chars += 1 }\n'
        "cnt = 0\n"
        "n = 4\n"
        "D i, n { cnt += i }\n"
        'F N"{sum_list}|{sum_inline}|{sum_set}|{keys}|{chars}|{lit_chars}|{cnt}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert "for (var x : xs)" in res.java_code
    assert "for (var k : m.keySet())" in res.java_code
    assert "for (var c : word.toCharArray())" in res.java_code
    assert "for (int i = 0; i < n; i++)" in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    parts = sb.stdout.strip().split("|")
    assert parts[:3] == ["60", "6", "9"]
    assert sorted(parts[3]) == ["a", "b"]
    assert parts[4:] == ["2", "3", "6"]


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_paren_free_i4_f3_f4_and_compound_index_assign() -> None:
    """Bug #4 & #5: Klammerloses I4/F3/F4 sowie Verbund-Indexzuweisungen (+=, -=, *=, /=) in Java."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "xs = [10, 20, 30, 40]\n"
        "xs[0] += 5\n"
        "xs[1] -= 3\n"
        "xs[2] *= 2\n"
        "xs[3] /= 4\n"
        'm = {N"k": 10}\n'
        'm[N"k"] += 7\n'
        'I1 { I4 N"fail" } I2(e) { F e.getMessage() }\n'
        'F3 N"%s=%d\\n", N"ok", 7\n'
        'F4 N"err_msg"\n'
        'F N"{xs}|{m[N\\"k\\"]}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert 'throw new RuntimeException("fail");' in res.java_code
    assert 'System.out.printf("%s=%d\\n", "ok", 7);' in res.java_code
    assert 'System.err.println("err_msg");' in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "fail\nok=7\n[15, 17, 60, 10]|17\n"
    assert "err_msg" in sb.stderr


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_variable_type_widening_across_methods_and_child_blocks() -> None:
    """Bugs #11 & #12: Typverbreiterung (int->double, int+String->Object) in main, Methoden und Kindblöcken."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "E calc, n {\n"
        "  r = 1\n"
        "  C n > 0 { r = 2.5 }\n"
        "  E2 r\n"
        "}\n"
        "E flex, flag {\n"
        "  v = 1\n"
        '  C flag { v = N"txt" }\n'
        "  E2 v\n"
        "}\n"
        "a = 1\n"
        "C True { a = 2.5 }\n"
        "b = 1\n"
        'C b == 1 { b = N"ok" }\n'
        "c = 10\n"
        "c /= 4.0\n"
        'F N"{a}|{b}|{c}|{calc(1)}|{flex(True)}|{flex(False)}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert "double a = 1;" in res.java_code
    assert "Object b = 1;" in res.java_code
    assert "double r = 1;" in res.java_code
    assert "Object v = 1;" in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "2.5|ok|2.5|2.5|txt|1\n"


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_d1_loop_var_reuse_and_outer_shadowing() -> None:
    """Bug #13: D1 nutzt vorhandene int-Variable wieder ('for (i = ...)') und kollidiert nicht mit javac."""
    from qodely_cheap.security import run_code_sandboxed

    src = (
        "i = 0\n"
        "s = 0\n"
        "D i, 1..5 { s += i }\n"
        'x = N"outer"\n'
        "acc = 0\n"
        "D x, [10, 20] { acc += x }\n"
        'F N"{s}|{i}|{acc}|{x}"\n'
    )
    res = transpile_java(src)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert "for (i = 1; i < 5; i++)" in res.java_code

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "10|5|30|outer\n"

    nested_same = validate_java("D i, 3 { D i, 2 { F i } }\n")
    assert nested_same.ok is False
    assert any(d.code == "VAL007" for d in nested_same.diagnostics)


@pytest.mark.parametrize(
    "bad_src",
    [
        "B2(x, 10)\nB1(x, 20)\n",
        "B2(x, 10)\nB3(x, 20)\n",
        "B2(x, 10)\nx = 20\n",
        "B2(x, 10)\nx += 5\n",
        "B2(x, 10)\nx -= 1\n",
        "B2(x, 10)\nx *= 2\n",
        "B2(x, 10)\nx /= 2\n",
        "B2(x, 10)\nB8(x, 3)\n",
        "B2(x, 10)\nC True { x = 30 }\n",
        "B2(x, 10)\nD x, 1..4 { F x }\n",
        "B2(x, 10)\nB2(x, 20)\n",
    ],
)
def test_java_final_b2_reassignment_rejected_with_val007(bad_src: str) -> None:
    """Bug #14: Neuzuweisung oder Neudeklaration von B2 (final) wird mit VAL007 abgelehnt."""
    res = validate_java(bad_src)
    assert res.ok is False, f"Hätte VAL007 auslösen müssen: {bad_src}"
    assert any(d.code == "VAL007" for d in res.diagnostics)


@pytest.mark.skipif(not (HAS_JAVAC and HAS_JAVA), reason="JDK (javac/java) nicht installiert")
def test_java_ultra_compact_program_is_shorter_than_java_and_runs() -> None:
    """End-to-End Kompakt-Check für Java: deutlich kürzer als erzeugtes Java und lauffähig in JVM."""
    from qodely_cheap.security import run_code_sandboxed

    qc = (
        "E sq,n=>n*n\n"
        "xs=[2,4,6,8]\n"
        "xs[0]+=3\n"
        "s=0\n"
        "D i,1..5{s+=sq(i)}\n"
        "D x,xs[1:3]{s+=x}\n"
        "C True{B2(tag,N\"ok\");F N\"{tag}:{s}|{xs[0]}\"}O{B2(tag,N\"no\");F tag}\n"
    )
    res = transpile_java(qc)
    assert res.ok and res.java_code is not None, res.diagnostics
    assert len(qc.strip()) < len(res.java_code.strip())

    sb = run_code_sandboxed("java", res.java_code)
    assert sb.ok is True, sb.stderr
    assert sb.stdout == "ok:40|5\n"


