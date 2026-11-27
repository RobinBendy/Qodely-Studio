"""Tests für den Python-Exporter, die CLI, alle Beispielprogramme und die Doku-Synchronität."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import pytest

from qodely_cheap.cli import main as cli_main
from qodely_cheap.common.exporter import export_python_file
from qodely_cheap.modes.python.pipeline import transpile_python
from qodely_cheap.modes.python.registry import DEFAULT_REGISTRY
from qodely_cheap.security.sandbox import run_python_sandboxed

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = REPO_ROOT / "examples"
DOCS_DIR = REPO_ROOT / "docs"


# =============================================================================
# 1. export_python_file Tests
# =============================================================================


class TestExporter:
    def test_export_utf8_umlauts_and_emojis_and_auto_py_extension(self, tmp_path: Path) -> None:
        code = 'print("Grüße aus Qodely-Cheap: ÄÖÜäöüß 🚀")\n'
        res = export_python_file(code, "mein_skript", base_dir=tmp_path)
        assert res.ok is True
        assert res.path is not None
        assert res.path.name == "mein_skript.py"
        assert res.path.parent == tmp_path.resolve()
        assert res.bytes_written == len(code.encode("utf-8"))
        written = res.path.read_text(encoding="utf-8")
        assert written == code
        ast.parse(written)
        compile(written, str(res.path), "exec")

    def test_export_auto_py_extension_without_base_dir(self, tmp_path: Path) -> None:
        target = tmp_path / "ohne_endung"
        res = export_python_file("x = 42\n", target)
        assert res.ok is True
        assert res.path == (tmp_path / "ohne_endung.py").resolve()
        assert res.path.read_text(encoding="utf-8") == "x = 42\n"

    def test_export_overwrite_protection_and_explicit_overwrite(self, tmp_path: Path) -> None:
        first = export_python_file("x = 1\n", "app.py", base_dir=tmp_path)
        assert first.ok is True

        blocked = export_python_file("x = 2\n", "app.py", base_dir=tmp_path, overwrite=False)
        assert blocked.ok is False
        assert blocked.error is not None
        assert "existiert bereits" in blocked.error
        assert (tmp_path / "app.py").read_text(encoding="utf-8") == "x = 1\n"

        updated = export_python_file("x = 2\n", "app.py", base_dir=tmp_path, overwrite=True)
        assert updated.ok is True
        assert (tmp_path / "app.py").read_text(encoding="utf-8") == "x = 2\n"

    @pytest.mark.parametrize(
        "evil_target",
        [
            "../evil.py",
            "../../etc/evil.py",
            "sub/../../evil.py",
            "/tmp/evil_outside.py",
            "..",
            "   ",
        ],
    )
    def test_export_blocks_path_traversal(self, tmp_path: Path, evil_target: str) -> None:
        res = export_python_file("x = 1\n", evil_target, base_dir=tmp_path)
        assert res.ok is False
        assert res.error is not None
        assert not (tmp_path.parent / "evil.py").exists()

    def test_export_aborts_on_python_syntax_error(self, tmp_path: Path) -> None:
        res = export_python_file("def broken(:\n    pass\n", "kaputt.py", base_dir=tmp_path)
        assert res.ok is False
        assert res.error is not None
        assert "Syntaxfehler" in res.error
        assert not (tmp_path / "kaputt.py").exists()


# =============================================================================
# 2. CLI Tests (qodely_cheap.cli.main)
# =============================================================================


class TestCLI:
    def test_cli_validate_valid_and_invalid(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        valid_qc = tmp_path / "valid.qc"
        valid_qc.write_text('B1(N"x", 10)\nF1(x)\n', encoding="utf-8")
        assert cli_main(["validate", str(valid_qc)]) == 0
        out, err = capsys.readouterr()
        assert "OK:" in out
        assert err == ""

        invalid_qc = tmp_path / "invalid.qc"
        invalid_qc.write_text('F1("rohstring")\n', encoding="utf-8")
        assert cli_main(["validate", str(invalid_qc)]) == 1
        _out, err = capsys.readouterr()
        assert "LEX001" in err

    def test_cli_transpile_stdout_and_output_file(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        src = tmp_path / "prog.qc"
        src.write_text('B1(N"a", K1(2, 3))\nF1(a)\n', encoding="utf-8")

        assert cli_main(["transpile", str(src)]) == 0
        out, _err = capsys.readouterr()
        assert "a = 2 + 3" in out
        assert "print(a)" in out

        out_py = tmp_path / "out.py"
        assert cli_main(["transpile", str(src), "-o", str(out_py)]) == 0
        assert out_py.is_file()
        ast.parse(out_py.read_text(encoding="utf-8"))

    def test_cli_export_and_overwrite_flag(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        src = tmp_path / "prog.qc"
        src.write_text('F1(N"Hallo CLI")\n', encoding="utf-8")
        out_py = tmp_path / "exported.py"

        assert cli_main(["export", str(src), "-o", str(out_py)]) == 0
        out, _err = capsys.readouterr()
        assert "Erfolgreich exportiert" in out

        # Zweiter Export ohne --overwrite scheitert
        assert cli_main(["export", str(src), "-o", str(out_py)]) == 1
        _out, err = capsys.readouterr()
        assert "EXPORT-FEHLER" in err

        # Mit --overwrite erfolgreich
        assert cli_main(["export", str(src), "-o", str(out_py), "--overwrite"]) == 0

    def test_cli_run_safe_and_blocked(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        safe_qc = tmp_path / "safe.qc"
        safe_qc.write_text('F1(N"Ergebnis:", K3(6, 7))\n', encoding="utf-8")
        assert cli_main(["run", str(safe_qc)]) == 0
        out, _err = capsys.readouterr()
        assert "Ergebnis: 42" in out

        evil_qc = tmp_path / "evil.qc"
        evil_qc.write_text('J1(N"os")\n', encoding="utf-8")
        assert cli_main(["run", str(evil_qc)]) == 2
        _out, err = capsys.readouterr()
        assert "SICHERHEITSBLOCKADE" in err

    def test_cli_modes(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli_main(["modes"]) == 0
        out, _err = capsys.readouterr()
        assert "Python" in out and "AKTIV" in out
        assert "C#" in out and "GEPLANT" in out
        assert "C++" in out
        assert "JavaScript" in out

    def test_cli_docs(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        json_out = tmp_path / "commands_python.json"
        md_out = tmp_path / "COMMAND_REFERENCE.md"
        assert cli_main(["docs", "--json-out", str(json_out), "--md-out", str(md_out)]) == 0
        out, _err = capsys.readouterr()
        assert "131 Befehle" in out
        assert json.loads(json_out.read_text(encoding="utf-8")) == DEFAULT_REGISTRY.to_json_dict()
        assert md_out.read_text(encoding="utf-8") == DEFAULT_REGISTRY.to_markdown()

    def test_cli_ai_mock_provider(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        out_py = tmp_path / "ai_out.py"
        rc = cli_main(["ai", "Addiere 12 und 8", "--provider", "mock", "-o", str(out_py)])
        assert rc == 0
        out, _err = capsys.readouterr()
        assert "Generierter Qodely-Cheap-Code" in out
        assert "Deterministisch übersetzter Python-Code" in out
        assert out_py.is_file()
        py_code = out_py.read_text(encoding="utf-8")
        ast.parse(py_code)
        compile(py_code, str(out_py), "exec")
        sb = run_python_sandboxed(py_code)
        assert sb.ok is True
        assert "20" in sb.stdout

    def test_cli_missing_file_returns_1(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cli_main(["validate", "/nonexistent/does_not_exist.qc"]) == 1
        _out, err = capsys.readouterr()
        assert "FEHLER" in err


# =============================================================================
# 3. Alle 4 Beispielprogramme unter /home/antigravity/examples/*.qc
# =============================================================================


EXPECTED_EXAMPLE_OUTPUTS: dict[str, list[str]] = {
    "01_hallo_welt.qc": [
        "Hallo Welt aus Qodely-Cheap (Version 0.1.0)!",
        "Grossgeschrieben: QODELY-CHEAP",
    ],
    "02_rechner_bedingungen.qc": [
        "15 + 4 = 19",
        "15 - 4 = 11",
        "15 * 4 = 60",
        "15 / 4 = 3.75",
        "Hypotenuse (3, 4) = 5.0",
        "Bewertung: Summe liegt im Zielbereich (16..24).",
        "Die Zahl 15 ist ungerade.",
    ],
    "03_listen_schleifen_funktionen.qc": [
        "Messwerte: [2, 4, 6, 8, 10, 12, 14, 16]",
        "Quadrate (x >= 8): [64, 100, 144, 196, 256]",
        "Werte > 10 (absteigend): [16, 14, 12]",
        "Anzahl: 8, Summe: 72, Durchschnitt: 9.0",
        "Countdown: 3",
        "Countdown: 2",
        "Countdown: 1",
        "Fertig!",
    ],
    "04_klassen_fehlerbehandlung.qc": [
        "Ist Konto-Instanz: True",
        "Einzahlung ok (Zwischenstand: 150, Zinsen: 7.5)",
        "Aktueller Kontostand von Ada: 157.5",
        "Transaktion 1 abgeschlossen.",
        "Abgefangener Fehler: Nicht genug Guthaben vorhanden",
        "Transaktion 2 abgeschlossen.",
    ],
}


def test_exactly_four_examples_present() -> None:
    qc_files = sorted(p.name for p in EXAMPLES_DIR.glob("*.qc"))
    assert qc_files == sorted(EXPECTED_EXAMPLE_OUTPUTS.keys())


@pytest.mark.parametrize("filename", sorted(EXPECTED_EXAMPLE_OUTPUTS.keys()))
def test_example_program_transpile_ast_compile_and_sandbox_run(filename: str) -> None:
    qc_path = EXAMPLES_DIR / filename
    source = qc_path.read_text(encoding="utf-8")

    res = transpile_python(source)
    assert res.ok is True, f"{filename} fehlgeschlagen: {res.diagnostics}"
    assert res.python_code is not None
    assert res.ast_valid is True

    ast.parse(res.python_code)
    compile(res.python_code, filename, "exec")

    sb = run_python_sandboxed(res.python_code, timeout_seconds=3.0)
    assert sb.ok is True, f"Sandbox-Fehler bei {filename}: {sb.stderr}"
    assert sb.blocked is False
    assert sb.timed_out is False
    for expected_line in EXPECTED_EXAMPLE_OUTPUTS[filename]:
        assert expected_line in sb.stdout


# =============================================================================
# 4. Synchronitätsprüfung: docs/ vs. DEFAULT_REGISTRY (Single Source of Truth)
# =============================================================================


class TestDocsSynchronization:
    def test_commands_python_json_matches_default_registry_exactly(self) -> None:
        json_path = DOCS_DIR / "commands_python.json"
        assert json_path.is_file()
        file_text = json_path.read_text(encoding="utf-8")
        expected_text = json.dumps(DEFAULT_REGISTRY.to_json_dict(), indent=2, ensure_ascii=False) + "\n"
        assert json.loads(file_text) == DEFAULT_REGISTRY.to_json_dict()
        assert file_text == expected_text
        assert len(json.loads(file_text)["commands"]) == 131

    def test_command_reference_md_matches_default_registry(self) -> None:
        md_path = DOCS_DIR / "COMMAND_REFERENCE.md"
        assert md_path.is_file()
        file_text = md_path.read_text(encoding="utf-8")
        expected_md = DEFAULT_REGISTRY.to_markdown()
        assert file_text == expected_md
        for spec in DEFAULT_REGISTRY.list_all():
            assert f"### `{spec.id}` — `{spec.name}`" in file_text
