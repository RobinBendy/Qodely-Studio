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
