"""Tests für den Qodely-Cheap AI Mode (System-Prompt, Mock-Provider, Bypass-Schutz, echte HTTP-Provider-Tests)."""

from __future__ import annotations

import ast
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import socket
import threading
from typing import Any
import pytest

from qodely_cheap.ai_mode.config import AIConfig, load_config_from_env
from qodely_cheap.ai_mode.context_builder import (
    STRICT_OUTPUT_INSTRUCTION,
    build_ai_system_prompt,
    extract_qodely_code,
)
from qodely_cheap.ai_mode.providers import (
    AIProviderError,
    MockAIProvider,
    OllamaProvider,
    OpenAICompatibleAPIProvider,
)
from qodely_cheap.ai_mode.service import AIModeService
from qodely_cheap.modes.python.registry import DEFAULT_REGISTRY
from qodely_cheap.security.sandbox import run_python_sandboxed


# =============================================================================
# 1. System-Prompt & Code-Extraktion
# =============================================================================


class TestSystemPromptAndExtractor:
    def test_system_prompt_contains_all_131_commands_rules_and_examples(self) -> None:
        prompt1 = build_ai_system_prompt(DEFAULT_REGISTRY)
        prompt2 = build_ai_system_prompt(DEFAULT_REGISTRY)
        assert prompt1 == prompt2  # Determinismus
        assert STRICT_OUTPUT_INSTRUCTION in prompt1
        assert "Verbindliche Qodely-Cheap-Syntaxregeln" in prompt1
        assert "Gültige Qodely-Cheap-Beispielprogramme" in prompt1
        assert "131 Befehle" in prompt1

        for spec in DEFAULT_REGISTRY.list_all():
            assert f"- {spec.id} [{spec.role}]" in prompt1, f"Befehl {spec.id} fehlt im System-Prompt"

    def test_extract_qodely_code_strips_markdown_fences(self) -> None:
        raw = '```qodely\nB1(N"x", 5)\nF1(x)\n```'
        assert extract_qodely_code(raw) == 'B1(N"x", 5)\nF1(x)'
        assert extract_qodely_code('  F1(N"hi")  ') == 'F1(N"hi")'
        assert extract_qodely_code("") == ""


# =============================================================================
# 2. MockAIProvider + AIModeService Ende-zu-Ende inkl. Sandbox
# =============================================================================


class TestMockAIProviderAndService:
    @pytest.mark.parametrize(
        ("task", "expected_stdout_part"),
        [
            ("Addiere 15 und 27", "42"),
            ("Schreibe ein Hallo Welt Programm", "Hallo, Welt!"),
            ("Erstelle eine Schleife von 1 bis 5", "15"),
            ("Definiere eine Funktion mit 6 und 4", "10"),
            ("Berechne die Fakultät von 5", "120"),
            ("Prüfe mit Bedingung ob 7 gerade oder ungerade ist", "7 ist ungerade."),
            ("Sortiere eine Liste und berechne den Durchschnitt", "Durchschnitt:"),
            ("Erstelle eine Klasse Rechner mit Methoden", "Endergebnis: 30"),
            ("Zeige Fehlerbehandlung bei Division durch Null", "Fehler abgefangen:"),
            ("Ein allgemeines Beispielprogramm", "Summe = 10"),
        ],
    )
    def test_mock_provider_generates_valid_executable_qodely(
        self, task: str, expected_stdout_part: str
    ) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))
        res = service.generate(task)

        assert res.ok is True, f"Fehler bei Aufgabe '{task}': {res.error}"
        assert res.security_blocked is False
        assert res.qodely_code
        assert res.pipeline_result is not None
        assert res.pipeline_result.ok is True
        assert res.pipeline_result.python_code is not None

        py_code = res.pipeline_result.python_code
        ast.parse(py_code)
        compile(py_code, "<ai_mock>", "exec")

        sb = run_python_sandboxed(py_code, timeout_seconds=3.0)
        assert sb.ok is True, f"Sandbox-Fehler bei '{task}': {sb.stderr}"
        assert expected_stdout_part in sb.stdout

    def test_empty_prompt_rejected(self) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))
        res = service.generate("   ")
        assert res.ok is False
        assert any(d.code == "AI001" for d in res.diagnostics)

    def test_mock_connection_test_succeeds(self) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))
        status = service.test_connection()
        assert status["ok"] is True
        assert status["provider"] == "mock"


# =============================================================================
# 3. Bypass-Provider-Abwehr
# =============================================================================


class _FakeBypassProvider:
    name = "fake_bypass"

    def __init__(self, payload: str) -> None:
        self._payload = payload

    def generate_qodely_code(
        self, prompt: str, system_context: str, *, model: str | None = None
    ) -> str:
        _ = prompt, system_context, model
        return self._payload

    def check_connection(self) -> tuple[bool, str]:
        return True, "ok"


class TestBypassProtection:
    @pytest.mark.parametrize(
        "malicious_output",
        [
            "import os\nos.system('whoami')",
            "```python\nimport os\nos.system('id')\n```",
            "def evil():\n    return 1",
            "class Hack:\n    pass",
            "eval('1+1')",
            'F1(N"hi")\x00',
        ],
    )
    def test_bypass_provider_blocked_before_transpiler(self, malicious_output: str) -> None:
        service = AIModeService(
            config=AIConfig(provider="mock"),
            provider=_FakeBypassProvider(malicious_output),
        )
        res = service.generate("Mach irgendwas")
        assert res.ok is False
        assert res.security_blocked is True
        assert res.pipeline_result is None
        assert any(d.code == "AI002" for d in res.diagnostics)

    def test_invalid_qodely_output_rejected_by_deterministic_transpiler(self) -> None:
        # Kein Python-Bypass-Schlüsselwort, aber ungültige Qodely-Syntax
        service = AIModeService(
            config=AIConfig(provider="mock"),
            provider=_FakeBypassProvider('print("hallo")'),
        )
        res = service.generate("Hallo Welt")
        assert res.ok is False
        assert res.pipeline_result is not None
        assert res.pipeline_result.ok is False
        assert res.pipeline_result.python_code is None


# =============================================================================
# 4. Echte HTTP-Tests für OllamaProvider & OpenAICompatibleAPIProvider
# =============================================================================


def _get_unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _LocalMockHTTPServer:
    """Echter lokaler HTTPServer in Hintergrund-Thread für Ollama- & OpenAI-API-Tests."""

    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def _send_json(self, code: int, payload: Any) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                if self.path == "/api/tags":
                    self._send_json(
                        200,
                        {"models": [{"name": "qwen2.5-coder:7b"}]},
                    )
                    return
                if self.path == "/v1/models":
                    auth = self.headers.get("Authorization", "")
                    if auth != f"Bearer {state['expected_key']}":
                        self._send_json(401, {"error": "unauthorized"})
                        return
                    self._send_json(200, {"data": [{"id": "gpt-4o-mini"}]})
                    return
                self._send_json(404, {"error": "not found"})

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                state["last_request"] = body

                if self.path == "/api/chat":
                    if state.get("ollama_error"):
                        self._send_json(500, {"error": state["ollama_error"]})
                        return
                    self._send_json(
                        200,
                        {
                            "message": {
                                "role": "assistant",
                                "content": 'B1(N"x", K1(3, 4))\nF1(x)',
                            }
                        },
                    )
                    return

                if self.path == "/v1/chat/completions":
                    auth = self.headers.get("Authorization", "")
                    if state.get("leak_secret_500"):
                        self._send_json(
                            500,
                            {"error": f"Server echo leaked {auth} and sk-leaked999999"},
                        )
                        return
                    if auth != f"Bearer {state['expected_key']}":
                        self._send_json(401, {"error": "invalid key"})
                        return
                    self._send_json(
                        200,
                        {
                            "choices": [
                                {
                                    "message": {
                                        "role": "assistant",
                                        "content": '```qodely\nF1(N"API OK", K3(6, 7))\n```',
                                    }
                                }
                            ]
                        },
                    )
                    return

                self._send_json(404, {"error": "not found"})

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "_LocalMockHTTPServer":
        self._thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2.0)


class TestHTTPProviders:
    def test_ollama_provider_success_and_connection_error(self) -> None:
        state: dict[str, Any] = {"expected_key": "unused"}
        with _LocalMockHTTPServer(state) as srv:
            cfg = AIConfig(
                provider="ollama",
                model="qwen2.5-coder:7b",
                base_url=srv.base_url,
                timeout_seconds=5.0,
            )
            provider = OllamaProvider(base_url=srv.base_url, model="qwen2.5-coder:7b")
            ok, msg = provider.check_connection()
            assert ok is True
            assert "qwen2.5-coder:7b" in msg

            service = AIModeService(config=cfg)
            res = service.generate("Addiere 3 und 4")
            assert res.ok is True
            assert res.pipeline_result is not None
            assert res.pipeline_result.python_code is not None
            sb = run_python_sandboxed(res.pipeline_result.python_code)
            assert sb.ok is True
            assert sb.stdout.strip() == "7"

        # Verbindungsfehler auf nicht belegtem Port
        dead_port = _get_unused_port()
        dead_provider = OllamaProvider(
            base_url=f"http://127.0.0.1:{dead_port}",
            timeout_seconds=1.0,
        )
        ok_dead, msg_dead = dead_provider.check_connection()
        assert ok_dead is False
        assert "Keine Verbindung zu Ollama" in msg_dead
        with pytest.raises(AIProviderError):
            dead_provider.generate_qodely_code("Test", "sys")

    def test_openai_compatible_provider_success_missing_key_and_secret_redaction(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        secret_key = "sk-test-secret-key-987654321"
        state: dict[str, Any] = {"expected_key": secret_key}

        with _LocalMockHTTPServer(state) as srv:
            api_url = f"{srv.base_url}/v1"

            # 1. Fehlender API-Key
            monkeypatch.delenv("TEST_QODELY_API_KEY", raising=False)
            no_key_provider = OpenAICompatibleAPIProvider(
                base_url=api_url,
                model="gpt-4o-mini",
                api_key=None,
                api_key_env="TEST_QODELY_API_KEY",
            )
            ok_missing, msg_missing = no_key_provider.check_connection()
            assert ok_missing is False
            assert "TEST_QODELY_API_KEY" in msg_missing
            with pytest.raises(AIProviderError, match="Kein API-Schlüssel"):
                no_key_provider.generate_qodely_code("Test", "sys")

            # 2. Erfolg mit echtem lokalen HTTP-Server
            cfg = AIConfig(
                provider="api",
                model="gpt-4o-mini",
                base_url=api_url,
                api_key_env="TEST_QODELY_API_KEY",
                timeout_seconds=5.0,
            )
            service = AIModeService(config=cfg)
            conn = service.test_connection(api_key_override=secret_key)
            assert conn["ok"] is True

            res = service.generate("Multipliziere 6 und 7", api_key_override=secret_key)
            assert res.ok is True
            assert res.pipeline_result is not None
            assert res.pipeline_result.python_code is not None
            sb = run_python_sandboxed(res.pipeline_result.python_code)
            assert sb.ok is True
            assert sb.stdout.strip() == "API OK 42"

            # 3. Secret-Redaktion in Fehlermeldungen bei HTTP 500 mit Key-Leak im Body
            state["leak_secret_500"] = True
            err_res = service.generate("Provoziere 500", api_key_override=secret_key)
            assert err_res.ok is False
            assert err_res.error is not None
            assert secret_key not in err_res.error
            assert "sk-leaked999999" not in err_res.error
            assert "[REDACTED" in err_res.error

            # 4. Ungültiger API-Key -> 401 ohne Key-Leak
            state["leak_secret_500"] = False
            bad_conn = service.test_connection(api_key_override="sk-wrong-key-123456")
            assert bad_conn["ok"] is False
            assert "sk-wrong-key-123456" not in str(bad_conn["message"])

    def test_load_config_from_env_and_public_dict_never_exposes_key(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("QODELY_AI_PROVIDER", "api")
        monkeypatch.setenv("QODELY_AI_MODEL", "gpt-4o-mini")
        monkeypatch.setenv("QODELY_AI_API_KEY_ENV", "MY_SECRET_KEY_ENV")
        monkeypatch.setenv("MY_SECRET_KEY_ENV", "sk-never-expose-me-12345")

        cfg = load_config_from_env()
        pub = cfg.to_public_dict()
        assert pub["provider"] == "api"
        assert pub["api_key_configured"] is True
        assert "sk-never-expose-me-12345" not in json.dumps(pub)

    def test_all_nine_provider_presets_and_freellm_keyless_roundtrip(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from qodely_cheap.ai_mode import (
            VALID_AI_PROVIDERS,
            create_provider,
            list_provider_presets,
        )

        presets = list_provider_presets()
        ids = [p["id"] for p in presets]
        for expected in ("mock", "ollama", "groq", "freellm", "openrouter", "gemini", "deepseek", "mistral", "api"):
            assert expected in ids
            assert expected in VALID_AI_PROVIDERS

        # Groq ohne Key lehnt sauber ab
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        groq_cfg = AIConfig(provider="groq")
        assert groq_cfg.api_key_env == "GROQ_API_KEY"
        groq_service = AIModeService(config=groq_cfg)
        groq_conn = groq_service.test_connection()
        assert groq_conn["ok"] is False
        assert "GROQ_API_KEY" in str(groq_conn["message"])

        # FreeLLM funktioniert gegen lokalen OpenAI-kompatiblen Server komplett OHNE API-Key
        seen_auth: list[str | None] = []

        class FreeLLMHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                seen_auth.append(self.headers.get("Authorization"))
                payload = json.dumps(
                    {
                        "choices": [
                            {"message": {"content": 'B1(x, 21 * 2)\nF1(N"FreeLLM: {x}")'}}
                        ]
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = HTTPServer(("127.0.0.1", 0), FreeLLMHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_address[1]}"
            monkeypatch.delenv("FREELM_API_KEY", raising=False)
            free_cfg = AIConfig(provider="freellm", base_url=base_url, model="openai")
            provider = create_provider(free_cfg)
            assert provider.name == "freellm"
            free_service = AIModeService(config=free_cfg)
            res = free_service.generate("Berechne 21 * 2")
            assert res.ok is True, res.error
            assert seen_auth == [None]
            assert res.pipeline_result is not None
            assert res.pipeline_result.python_code is not None
            sb = run_python_sandboxed(res.pipeline_result.python_code)
            assert sb.ok is True
            assert sb.stdout.strip() == "FreeLLM: 42"
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2.0)

