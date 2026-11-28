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


def test_sandbox_utf8_and_crlf_normalization() -> None:
    """Stellt sicher, dass Windows-CRLF und UTF-8-Umlaute in der Sandbox konsistent bleiben."""
    from pathlib import Path

    from qodely_cheap.security.sandbox import _build_sandbox_command, _truncate_and_decode

    assert _truncate_and_decode("Zeile 1\r\nEndstand für Ada\r\n".encode("utf-8"), 1024) == (
        "Zeile 1\nEndstand für Ada\n"
    )
    cmd = _build_sandbox_command(
        runner_path=Path("r.py"),
        code_path=Path("c.py"),
        work_dir=Path("."),
        allow_file_ops=False,
    )
    assert "-X" in cmd and "utf8" in cmd
    sb = run_python_sandboxed('print("Endstand für Ada: 65 EUR")\n')
    assert sb.ok is True
    assert sb.stdout == "Endstand für Ada: 65 EUR\n"


class TestJavaScriptAndJavaSandboxes:
    """Tests für isolierte JavaScript- (Node.js) und Java- (JDK) Sandboxen & Audits."""

    def test_js_sandbox_executes_safe_code_with_utf8_and_top_level_await(self) -> None:
        from qodely_cheap.security import run_javascript_sandboxed

        code = (
            'const msg = "Grüße an Ada";\n'
            "await new Promise(r => setTimeout(r, 10));\n"
            "console.log(msg, 6 * 7);\n"
        )
        sb = run_javascript_sandboxed(code)
        assert sb.ok is True, sb.stderr
        assert sb.blocked is False
        assert sb.timed_out is False
        assert sb.stdout == "Grüße an Ada 42\n"
        assert sb.stderr == ""

    def test_js_audit_and_sandbox_block_dangerous_vectors_without_string_false_positives(self) -> None:
        from qodely_cheap.security import audit_javascript_code, run_javascript_sandboxed

        # String-Literale mit Schlüsselwörtern dürfen NICHT false-positive blockiert werden
        safe_audit = audit_javascript_code('console.log("require process eval fs fetch");\n')
        assert safe_audit.safe is True

        dangerous_samples = [
            'const fs = require("fs");',
            'import fs from "node:fs";',
            'console.log(process.env.SECRET);',
            'console.log(`${process.env.API_KEY}`);',
            'eval("1 + 1");',
            'new Function("return 1")();',
            'fetch("https://example.com");',
            '({}).constructor.constructor("return 1")();',
            '({})["constructor"];',
        ]
        for sample in dangerous_samples:
            sb = run_javascript_sandboxed(sample)
            assert sb.ok is False, f"Hätte blockiert werden müssen: {sample}"
            assert sb.blocked is True, f"Hätte statisch blockiert werden müssen: {sample}"
            assert len(sb.findings) >= 1

    def test_js_sandbox_enforces_timeout_and_redacts_secrets(self) -> None:
        from qodely_cheap.security import run_javascript_sandboxed

        sb_timeout = run_javascript_sandboxed("while (true) {}", timeout_seconds=0.35)
        assert sb_timeout.ok is False
        assert sb_timeout.timed_out is True

        sb_secret = run_javascript_sandboxed('console.log("token=sk-live1234567890abcdef");')
        assert sb_secret.ok is True
        assert "sk-live1234567890abcdef" not in sb_secret.stdout
        assert "[REDACTED_API_KEY]" in sb_secret.stdout

    def test_java_sandbox_executes_safe_code_with_stdin_and_utf8(self) -> None:
        from qodely_cheap.security import run_java_sandboxed

        java_code = (
            "import java.util.Scanner;\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Scanner sc = new Scanner(System.in);\n"
            "        String name = sc.nextLine();\n"
            '        System.out.println("Hallo für " + name + ": " + (15 + 27));\n'
            "    }\n"
            "}\n"
        )
        sb = run_java_sandboxed(java_code, stdin_data="Ada\n")
        assert sb.ok is True, sb.stderr
        assert sb.blocked is False
        assert sb.timed_out is False
        assert sb.stdout == "Hallo für Ada: 42\n"

    def test_java_audit_and_sandbox_block_dangerous_vectors_and_path_traversal(self) -> None:
        from qodely_cheap.security import audit_java_code, run_java_sandboxed

        # String-Literale dürfen keinen Fehlalarm auslösen
        assert audit_java_code(
            'public class Main { public static void main(String[] a) { System.out.println("Runtime ProcessBuilder"); } }'
        ).safe is True

        dangerous_samples = [
            'public class Main { public static void main(String[] a) throws Exception { Runtime.getRuntime().exec("id"); } }',
            'public class Main { public static void main(String[] a) { new ProcessBuilder("id"); } }',
            'public class Main { public static void main(String[] a) throws Exception { Class.forName("java.lang.Runtime"); } }',
            'public class Main { public static void main(String[] a) { System.out.println(System.getenv("PATH")); } }',
            'import java.net.Socket; public class Main { public static void main(String[] a) {} }',
            'public class Main { public static void main(String[] a) { new Thread(() -> {}).start(); } }',
            'import java.nio.file.Files; import java.nio.file.Path; public class Main { public static void main(String[] a) throws Exception { Files.readString(Path.of("a.txt")); } }',
            'public class Main { public static void main(String[] a) { \\u0052untime.getRuntime(); } }',
        ]
        for sample in dangerous_samples:
            sb = run_java_sandboxed(sample, allow_file_ops=False)
            assert sb.ok is False, f"Hätte blockiert werden müssen: {sample}"
            assert sb.blocked is True, f"Hätte statisch blockiert werden müssen: {sample}"
            assert len(sb.findings) >= 1

        # Bei allow_file_ops=True: Traversal bleibt blockiert, relativer Temp-Pfad funktioniert!
        traversal = (
            "import java.nio.file.Files;\nimport java.nio.file.Path;\n"
            "public class Main { public static void main(String[] a) throws Exception {\n"
            '    System.out.println(Files.readString(Path.of("../secret.txt")));\n'
            "} }\n"
        )
        sb_trav = run_java_sandboxed(traversal, allow_file_ops=True)
        assert sb_trav.blocked is True

        safe_file = (
            "import java.nio.file.Files;\nimport java.nio.file.Path;\n"
            "public class Main { public static void main(String[] a) throws Exception {\n"
            '    Files.writeString(Path.of("note.txt"), "Qodely OK");\n'
            '    System.out.println(Files.readString(Path.of("note.txt")));\n'
            "} }\n"
        )
        sb_file = run_java_sandboxed(safe_file, allow_file_ops=True)
        assert sb_file.ok is True, sb_file.stderr
        assert sb_file.stdout == "Qodely OK\n"

    def test_java_sandbox_enforces_timeout(self) -> None:
        from qodely_cheap.security import run_java_sandboxed

        java_loop = (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        while (true) {}\n"
            "    }\n"
            "}\n"
        )
        sb = run_java_sandboxed(java_loop, timeout_seconds=0.8)
        assert sb.ok is False
        assert sb.timed_out is True

    def test_ai_bypass_validator_blocks_raw_js_and_java_code(self) -> None:
        for raw in (
            "console.log('hi');",
            "function evil(x) { return x; }",
            "const fs = require('fs');",
            "public class Main { public static void main(String[] a) {} }",
            "System.out.println(42);",
            "Runtime.getRuntime().exec('id');",
        ):
            ok, reason = validate_safe_ai_output(raw)
            assert ok is False, f"Hätte als Bypass erkannt werden müssen: {raw}"
            assert reason is not None

        ok_safe, _ = validate_safe_ai_output('F1(N"console.log(1) public class Main")')
        assert ok_safe is True


