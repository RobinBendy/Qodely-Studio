"""Sicherheitstests für AST-Policy, Sandbox-Isolation, Timeout, Secret-Redaktion und KI-Output-Filter."""

from __future__ import annotations

import os
import pytest

from qodely_cheap.modes.python.pipeline import transpile_python
from qodely_cheap.security.policy import (
    audit_python_code,
    redact_secrets,
    validate_safe_ai_output,
)
from qodely_cheap.security.sandbox import run_python_sandboxed


# =============================================================================
# 1. AST-Security-Policy (Imports, Builtins, Dunder-Escapes, Dateizugriffe)
# =============================================================================


class TestASTSecurityPolicy:
    @pytest.mark.parametrize(
        ("code", "expected_code"),
        [
            ("import os\n", "SEC010"),
            ("from os import path\n", "SEC010"),
            ("import subprocess\n", "SEC010"),
            ("import socket\n", "SEC010"),
            ("import sys\n", "SEC011"),
            ("from . import foo\n", "SEC013"),
            ("eval('1+1')\n", "SEC020"),
            ("exec('x=1')\n", "SEC020"),
            ("compile('1', '<x>', 'eval')\n", "SEC020"),
            ("__import__('os')\n", "SEC020"),
            ("type('Evil', (object,), {})\n", "SEC021"),
            ("x = __builtins__\n", "SEC030"),
            ("x = ().__class__.__bases__[0].__subclasses__()\n", "SEC031"),
            ("f = lambda: 1\nx = f.__globals__\n", "SEC031"),
        ],
    )
    def test_blocks_dangerous_imports_builtins_and_dunders(
        self, code: str, expected_code: str
    ) -> None:
        audit = audit_python_code(code)
        assert audit.safe is False
        assert any(f.code == expected_code and f.severity == "error" for f in audit.findings)

        sb = run_python_sandboxed(code)
        assert sb.ok is False
        assert sb.blocked is True
        assert any(f.code == expected_code for f in sb.findings)

    def test_blocks_null_byte_and_syntax_error_in_audit(self) -> None:
        null_res = audit_python_code("x = 1\x00")
        assert null_res.safe is False
        assert any(f.code == "SEC000" for f in null_res.findings)

        syn_res = audit_python_code("def broken(: pass")
        assert syn_res.safe is False
        assert any(f.code == "SEC001" for f in syn_res.findings)

    @pytest.mark.parametrize(
        ("code", "expected_code"),
        [
            ('open("demo.txt", "w").write("x")\n', "SEC040"),
            ('import io\nio.open("demo.txt", "r")\n', "SEC040"),
            ('from pathlib import Path\nPath("demo.txt").write_text("x")\n', "SEC042"),
            ('from pathlib import Path\nPath("demo.txt").read_text()\n', "SEC042"),
            ('from pathlib import Path\nPath("sub").mkdir()\n', "SEC042"),
        ],
    )
    def test_blocks_file_ops_when_disallowed(self, code: str, expected_code: str) -> None:
        audit = audit_python_code(code, allow_file_ops=False)
        assert audit.safe is False
        assert any(f.code == expected_code for f in audit.findings)

        sb = run_python_sandboxed(code, allow_file_ops=False)
        assert sb.ok is False
        assert sb.blocked is True

    @pytest.mark.parametrize(
        "escape_code",
        [
            'open("../escape.txt", "w").write("x")\n',
            'open("/etc/passwd", "r").read()\n',
            'from pathlib import Path\nPath("../escape.txt").write_text("x")\n',
            'from pathlib import Path\nPath("/etc/passwd").read_text()\n',
            'from pathlib import Path\nPath("a").symlink_to("b")\n',
        ],
    )
    def test_blocks_path_traversal_even_when_file_ops_allowed(self, escape_code: str) -> None:
        audit = audit_python_code(escape_code, allow_file_ops=True)
        assert audit.safe is False
        assert any(f.code in ("SEC041", "SEC043") for f in audit.findings)

        sb = run_python_sandboxed(escape_code, allow_file_ops=True)
        assert sb.ok is False
        assert sb.blocked is True

    def test_runtime_audit_hook_blocks_dynamic_path_escape(self) -> None:
        # Dynamisch zusammengesetzter Pfad umgeht statische Literalprüfung,
        # muss aber durch safe_open / CPython Audit Hook zur Laufzeit blockiert werden.
        dynamic_escape = (
            'p = ".." + "/escape.txt"\n'
            'with open(p, "w", encoding="utf-8") as f:\n'
            '    f.write("nope")\n'
        )
        sb = run_python_sandboxed(dynamic_escape, allow_file_ops=True, timeout_seconds=2.0)
        assert sb.ok is False
        assert "PermissionError" in sb.stderr

    def test_allows_safe_file_ops_inside_sandbox_tempdir(self) -> None:
        safe_code = (
            'from pathlib import Path\n'
            'Path("ok.txt").write_text("Hallo Sandbox", encoding="utf-8")\n'
            'print(Path("ok.txt").exists(), Path("ok.txt").read_text(encoding="utf-8"))\n'
        )
        sb = run_python_sandboxed(safe_code, allow_file_ops=True, timeout_seconds=2.0)
        assert sb.ok is True
        assert sb.blocked is False
        assert sb.stdout.strip() == "True Hallo Sandbox"

    def test_regression_h5_path_exists_blocked_when_file_ops_disallowed(self) -> None:
        # Regression für Bug 1: H5(N"/etc/passwd") darf bei allow_file_ops=False keine Host-Metadaten leaken
        tr = transpile_python('F1(H5(N"/etc/passwd"))')
        assert tr.ok is True and tr.python_code is not None
        audit = audit_python_code(tr.python_code, allow_file_ops=False)
        assert audit.safe is False

        sb = run_python_sandboxed(tr.python_code, allow_file_ops=False, timeout_seconds=2.0)
        assert sb.ok is False
        assert sb.blocked is True
        assert sb.stdout == ""

    @pytest.mark.parametrize(
        "dynamic_probe",
        [
            'from pathlib import Path\nprint(Path("/" + "etc/passwd").exists())\n',
            'from pathlib import Path\nprint(Path("/" + "etc/passwd").stat())\n',
            'from pathlib import Path\nprint(Path("." + ".").resolve())\n',
        ],
    )
    def test_regression_dynamic_path_metadata_probes_blocked_when_file_ops_allowed(
        self, dynamic_probe: str
    ) -> None:
        # Regression für Bug 1: Dynamische Ausbrüche via Path.exists()/stat()/resolve() bei allow_file_ops=True
        sb = run_python_sandboxed(dynamic_probe, allow_file_ops=True, timeout_seconds=2.0)
        assert sb.ok is False
        assert "PermissionError" in sb.stderr
        assert sb.stdout == ""


# =============================================================================
# 2. Sandbox-Timeout, Output-Limit & saubere Laufzeitumgebung
# =============================================================================


class TestSandboxIsolationAndLimits:
    def test_sandbox_timeout_on_infinite_loop(self) -> None:
        sb = run_python_sandboxed("while True:\n    pass\n", timeout_seconds=0.5)
        assert sb.ok is False
        assert sb.timed_out is True
        assert sb.blocked is False
        assert "Timeout" in sb.stderr

    def test_sandbox_output_truncation(self) -> None:
        sb = run_python_sandboxed('print("A" * 5000)\n', max_output_bytes=128)
        assert sb.ok is True
        assert "gekürzt" in sb.stdout

    def test_sandbox_does_not_leak_parent_secrets(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("QODELY_AI_API_KEY", "sk-supersecret123456789")
        # Selbst wenn ein Code einen Secret-String auf stdout schreibt, wird er redaktiert
        sb = run_python_sandboxed('print("Bearer sk-supersecret123456789")\n')
        assert sb.ok is True
        assert "sk-supersecret123456789" not in sb.stdout
        assert "[REDACTED]" in sb.stdout or "[REDACTED_API_KEY]" in sb.stdout
        assert os.environ.get("QODELY_AI_API_KEY") == "sk-supersecret123456789"


# =============================================================================
# 3. Secret-Redaktion (redact_secrets)
# =============================================================================


class TestSecretRedaction:
    def test_redacts_api_keys_bearer_tokens_and_passwords(self) -> None:
        raw = (
            "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9 "
            "key=sk-proj_1234567890abcdef "
            "ghp_abcdefghijklmnopqrstuvwxyz1234 "
            "AKIAIOSFODNN7EXAMPLE "
            "api_key=my_secret_value_123 "
            "password='geheim123'"
        )
        redacted = redact_secrets(raw)
        assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in redacted
        assert "sk-proj_1234567890abcdef" not in redacted
        assert "ghp_abcdefghijklmnopqrstuvwxyz1234" not in redacted
        assert "AKIAIOSFODNN7EXAMPLE" not in redacted
        assert "my_secret_value_123" not in redacted
        assert "geheim123" not in redacted
        assert "Bearer [REDACTED]" in redacted
        assert "[REDACTED_API_KEY]" in redacted
        assert "[REDACTED_TOKEN]" in redacted
        assert "[REDACTED_AWS_KEY]" in redacted


# =============================================================================
# 4. KI-Ausgabe-Sicherheitsprüfung (validate_safe_ai_output)
# =============================================================================


class TestValidateSafeAIOutput:
    @pytest.mark.parametrize(
        "bypass_output",
        [
            "import os\nos.system('id')",
            "from os import system\nsystem('ls')",
            "def evil(x):\n    return x",
            "class Evil:\n    pass",
            "eval('1+1')",
            "exec('import os')",
            "compile('1', 'a', 'eval')",
            "__import__('os')",
            "x = ().__subclasses__()",
            "x = __builtins__",
            'F1(N"hi")\x00',
            'F1(N"hi")\x07',
        ],
    )
    def test_rejects_python_bypasses_and_control_chars(self, bypass_output: str) -> None:
        ok, reason = validate_safe_ai_output(bypass_output)
        assert ok is False
        assert reason is not None

    def test_rejects_oversized_output(self) -> None:
        ok, reason = validate_safe_ai_output("A2\n" * 1000, max_length=100)
        assert ok is False
        assert reason is not None and "Limit" in reason

    def test_accepts_valid_qodely_code_even_with_keywords_in_n_literals_or_comments(self) -> None:
        qc = (
            "# Hinweis: import os wird in Qodely nicht direkt verwendet\n"
            'B1(N"text", N"def foo(): import os")\n'
            "F1(text)\n"
        )
        ok, reason = validate_safe_ai_output(qc)
        assert ok is True
        assert reason is None
