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


# =============================================================================
# 5. Klärungsfragen (Clarifying Questions), EN/DE-Sprachtrennung & Sicherheit
# =============================================================================


class TestClarifyingQuestionsAndBilingualBehavior:
    def test_package_exports_question_markers_and_parser(self) -> None:
        from qodely_cheap.ai_mode import (
            ALLOW_QUESTIONS_MARKER,
            QUESTIONS_END_MARKER,
            QUESTIONS_START_MARKER,
            parse_ai_questions,
        )

        assert QUESTIONS_START_MARKER == "<<<QUESTIONS>>>"
        assert QUESTIONS_END_MARKER == "<<<END_QUESTIONS>>>"
        assert ALLOW_QUESTIONS_MARKER == "<<<ALLOW_QUESTIONS>>>"
        assert callable(parse_ai_questions)

    def test_parse_ai_questions_options_without_options_empty_malformed_and_cap(self) -> None:
        from qodely_cheap.ai_mode import parse_ai_questions

        raw = (
            "<<<QUESTIONS>>>\n"
            "1. Which output format? | Console | JSON | CSV\n"
            "2)   What   input values should be used?  \n"
            "- Should errors stop execution? | Yes | No | yes\n"
            "<<<END_QUESTIONS>>>"
        )
        parsed = parse_ai_questions(raw)
        assert parsed == [
            {
                "id": "q1",
                "question": "Which output format?",
                "options": ["Console", "JSON", "CSV"],
            },
            {
                "id": "q2",
                "question": "What input values should be used?",
                "options": [],
            },
            {
                "id": "q3",
                "question": "Should errors stop execution?",
                "options": ["Yes", "No"],
            },
        ]

        # Empty, missing markers, or malformed punctuation-only blocks -> None
        assert parse_ai_questions("") is None
        assert parse_ai_questions("<<<QUESTIONS>>>\n   \n<<<END_QUESTIONS>>>") is None
        assert parse_ai_questions("<<<QUESTIONS>>>\n1. Missing end marker?") is None
        assert parse_ai_questions("1. No markers at all | A | B") is None
        assert parse_ai_questions("<<<QUESTIONS>>>\n1. | A | B\n---\n<<<END_QUESTIONS>>>") is None

        # Cap at max 5 questions
        seven_lines = "\n".join(f"{i}. Question number {i}? | OptA | OptB" for i in range(1, 8))
        capped = parse_ai_questions(f"<<<QUESTIONS>>>\n{seven_lines}\n<<<END_QUESTIONS>>>")
        assert capped is not None
        assert len(capped) == 5
        assert [q["id"] for q in capped] == ["q1", "q2", "q3", "q4", "q5"]

    def test_system_prompt_teaches_compact_shortcuts_and_bilingual_question_instructions(self) -> None:
        from qodely_cheap.ai_mode import ALLOW_QUESTIONS_MARKER, QUESTIONS_START_MARKER

        py_en = build_ai_system_prompt(
            DEFAULT_REGISTRY,
            mode="python",
            allow_questions=True,
            ui_language="en",
        )
        assert ALLOW_QUESTIONS_MARKER in py_en
        assert "<<<UI_LANG:en>>>" in py_en
        assert QUESTIONS_START_MARKER in py_en
        assert "x=10" in py_en
        assert 'F N"..."' in py_en
        assert "E f,a,b=>a+b" in py_en
        assert "D i,1..6" in py_en
        assert "strictly in English ONLY" in py_en

        # Check clarifying questions section for EN has zero German words
        en_section = py_en.split(ALLOW_QUESTIONS_MARKER, 1)[1].split("ERINNERUNG:", 1)[0]
        for forbidden_de in ("Welches", "Klärungsfragen", "Ausgabeformat", "Aufgabe", "Deutsch", "Konsole"):
            assert forbidden_de not in en_section

        py_de = build_ai_system_prompt(
            DEFAULT_REGISTRY,
            mode="python",
            allow_questions=True,
            ui_language="de",
        )
        assert ALLOW_QUESTIONS_MARKER in py_de
        assert "<<<UI_LANG:de>>>" in py_de
        assert "strikt NUR auf Deutsch" in py_de
        de_section = py_de.split(ALLOW_QUESTIONS_MARKER, 1)[1].split("ERINNERUNG:", 1)[0]
        for forbidden_en in ("Which output format", "Clarifying Questions", "strictly in English", "Console"):
            assert forbidden_en not in de_section

        # Java mode teaches D i,1,6 (not 1..6) and compact shortcuts
        java_prompt = build_ai_system_prompt(None, mode="java", allow_questions=False, ui_language="en")
        assert "D i,1,6" in java_prompt
        assert "E quadrat,x=>x*x" in java_prompt
        assert ALLOW_QUESTIONS_MARKER not in java_prompt

    @pytest.mark.parametrize(
        "vague_prompt",
        [
            "build an app",
            "make a tool",
            "write a program",
            "create a game",
            "help me build something",
            "schreib ein programm",
            "erstelle eine app",
            "mach ein tool",
            "bau mir was",
        ],
    )
    def test_mock_provider_returns_pure_en_and_pure_de_questions_for_vague_prompts(
        self, vague_prompt: str
    ) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))

        # English mode: strictly English questions, ZERO German words
        res_en = service.generate(vague_prompt, allow_questions=True, ui_language="en")
        assert res_en.ok is True
        assert res_en.needs_clarification is True
        assert res_en.qodely_code == ""
        assert res_en.pipeline_result is None
        assert res_en.security_blocked is False
        assert 2 <= len(res_en.questions) <= 3
        en_dict = res_en.to_dict()
        assert en_dict["needs_clarification"] is True
        assert en_dict["questions"] == res_en.questions

        en_blob = json.dumps(res_en.questions, ensure_ascii=False).lower()
        for german_word in (
            "welche",
            "soll",
            "ausgabe",
            "konsole",
            "spiel",
            "programm",
            "runden",
            "eingabe",
            "zahlenrechner",
            "aufgabenliste",
            "kurze",
        ):
            assert german_word not in en_blob, f"German word '{german_word}' leaked into EN questions: {en_blob}"

        # German mode: strictly German questions, ZERO English prose words
        res_de = service.generate(vague_prompt, allow_questions=True, ui_language="de")
        assert res_de.ok is True
        assert res_de.needs_clarification is True
        assert res_de.qodely_code == ""
        assert res_de.pipeline_result is None
        assert 2 <= len(res_de.questions) <= 3

        de_blob = json.dumps(res_de.questions, ensure_ascii=False).lower()
        for english_word in (
            "which",
            "what",
            "should",
            "prefer",
            "console",
            "sample",
            "summary",
            "rounds",
            "guessing",
            "tracker",
            "utility",
            "records",
        ):
            assert english_word not in de_blob, f"English word '{english_word}' leaked into DE questions: {de_blob}"

    def test_mock_provider_specific_prompts_still_generate_code_even_with_allow_questions(self) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))
        for specific in (
            "Addiere 15 und 27",
            "Erstelle eine Schleife von 1 bis 5",
            "Erstelle eine Klasse Konto mit Einzahlen",
            "Hello World",
            "Fibonacci 8",
            "Factorial of 5",
        ):
            res = service.generate(specific, allow_questions=True, ui_language="en")
            assert res.ok is True, f"Failed for '{specific}': {res.error}"
            assert res.needs_clarification is False
            assert res.questions == []
            assert res.qodely_code
            assert res.pipeline_result is not None and res.pipeline_result.ok is True

    def test_mock_provider_turn_2_with_answers_generates_executable_code(self) -> None:
        service = AIModeService(config=AIConfig(provider="mock"))

        turn1 = service.generate("build an app", allow_questions=True, ui_language="en")
        assert turn1.ok is True and turn1.needs_clarification is True

        turn2 = service.generate(
            "build an app\nAnswers: Data calculator, Sample values, Console",
            allow_questions=True,
            ui_language="en",
            conversation_history=[
                {"role": "user", "content": "build an app"},
                {"role": "assistant", "content": "<<<QUESTIONS>>>\n1. What main task?"},
            ],
        )
        assert turn2.ok is True, turn2.error
        assert turn2.needs_clarification is False
        assert turn2.questions == []
        assert turn2.pipeline_result is not None and turn2.pipeline_result.python_code is not None
        sb = run_python_sandboxed(turn2.pipeline_result.python_code)
        assert sb.ok is True
        assert "30" in sb.stdout

    def test_custom_provider_two_turn_clarification_flow_to_transpiled_code(self) -> None:
        class TwoTurnClarifyingProvider:
            name = "two_turn_llm"

            def __init__(self) -> None:
                self.calls = 0

            def generate_qodely_code(
                self, prompt: str, system_context: str, *, model: str | None = None
            ) -> str:
                _ = model
                self.calls += 1
                if self.calls == 1:
                    assert "<<<ALLOW_QUESTIONS>>>" in system_context
                    assert "<<<UI_LANG:en>>>" in system_context
                    return (
                        "<<<QUESTIONS>>>\n"
                        "1. Which operation? | Add | Multiply\n"
                        "2. Which numbers?\n"
                        "<<<END_QUESTIONS>>>"
                    )
                assert "Multiply" in prompt
                return 'E mul,a,b=>a*b\nF N"Result: {mul(6, 7)}"'

            def check_connection(self) -> tuple[bool, str]:
                return True, "ok"

        provider = TwoTurnClarifyingProvider()
        service = AIModeService(config=AIConfig(provider="api"), provider=provider)

        res1 = service.generate("make a math tool", allow_questions=True, ui_language="en")
        assert res1.ok is True
        assert res1.needs_clarification is True
        assert res1.qodely_code == ""
        assert res1.pipeline_result is None
        assert res1.questions == [
            {"id": "q1", "question": "Which operation?", "options": ["Add", "Multiply"]},
            {"id": "q2", "question": "Which numbers?", "options": []},
        ]
        assert provider.calls == 1

        res2 = service.generate(
            "make a math tool\nAnswers: Multiply, 6 and 7",
            allow_questions=True,
            ui_language="en",
            conversation_history=[
                {"role": "user", "content": "make a math tool"},
                {"role": "assistant", "content": "<<<QUESTIONS>>>\n1. Which operation?\n<<<END_QUESTIONS>>>"},
            ],
        )
        assert res2.ok is True, res2.error
        assert res2.needs_clarification is False
        assert res2.questions == []
        assert res2.pipeline_result is not None and res2.pipeline_result.python_code is not None
        sb = run_python_sandboxed(res2.pipeline_result.python_code)
        assert sb.ok is True
        assert sb.stdout.strip() == "Result: 42"
        assert provider.calls == 2

    def test_allow_questions_false_forces_direct_code_generation(self) -> None:
        # 1. MockAIProvider returns direct valid code when allow_questions=False
        mock_svc = AIModeService(config=AIConfig(provider="mock"))
        res_mock = mock_svc.generate("build an app", allow_questions=False, ui_language="en")
        assert res_mock.ok is True
        assert res_mock.needs_clarification is False
        assert res_mock.questions == []
        assert res_mock.qodely_code
        assert res_mock.pipeline_result is not None and res_mock.pipeline_result.ok is True

        # 2. Custom provider emitting <<<QUESTIONS>>> when allow_questions=False is rejected by transpiler
        q_payload = "<<<QUESTIONS>>>\n1. Which format? | Console | JSON\n<<<END_QUESTIONS>>>"
        svc = AIModeService(
            config=AIConfig(provider="api"),
            provider=_FakeBypassProvider(q_payload),
        )
        res = svc.generate(
            "build an app",
            allow_questions=False,
            max_repair_attempts=0,
            ui_language="en",
        )
        assert res.ok is False
        assert res.needs_clarification is False
        assert res.questions == []
        assert res.pipeline_result is not None and res.pipeline_result.ok is False

    @pytest.mark.parametrize(
        ("mode", "malicious_question_payload"),
        [
            (
                "python",
                "<<<QUESTIONS>>>\nimport os\n1. Which output?\n<<<END_QUESTIONS>>>",
            ),
            (
                "python",
                "<<<QUESTIONS>>>\n1. import os\n<<<END_QUESTIONS>>>",
            ),
            (
                "python",
                "<<<QUESTIONS>>>\n1. Which choice? | Console | import os\n<<<END_QUESTIONS>>>",
            ),
            (
                "python",
                "<<<QUESTIONS>>>\n1. Run eval('1+1')? | Yes | No\n<<<END_QUESTIONS>>>",
            ),
            (
                "javascript",
                "<<<QUESTIONS>>>\n1. Use require('child_process')? | Yes | No\n<<<END_QUESTIONS>>>",
            ),
            (
                "java",
                '<<<QUESTIONS>>>\n1. Execute Runtime.getRuntime().exec("id")? | Yes | No\n<<<END_QUESTIONS>>>',
            ),
        ],
    )
    def test_security_hardstop_blocks_dangerous_payloads_inside_questions(
        self, mode: str, malicious_question_payload: str
    ) -> None:
        class CountingMaliciousProvider:
            name = "evil_q_llm"
            calls = 0

            def generate_qodely_code(
                self, prompt: str, system_context: str, *, model: str | None = None
            ) -> str:
                _ = prompt, system_context, model
                self.calls += 1
                return malicious_question_payload

            def check_connection(self) -> tuple[bool, str]:
                return True, "ok"

        provider = CountingMaliciousProvider()
        service = AIModeService(config=AIConfig(provider="api"), provider=provider)
        res = service.generate(
            "build an app",
            mode=mode,
            allow_questions=True,
            max_repair_attempts=2,
            ui_language="en",
        )
        assert res.ok is False
        assert res.security_blocked is True
        assert res.needs_clarification is False
        assert res.questions == []
        assert res.pipeline_result is None
        assert any(d.code == "AI002" for d in res.diagnostics)
        assert provider.calls == 1  # Never retries on security hardstop

    def test_service_error_messages_are_localized_en_and_de(self) -> None:
        svc = AIModeService(config=AIConfig(provider="mock"))

        empty_en = svc.generate("   ", ui_language="en")
        assert empty_en.ok is False
        assert any(d.code == "AI001" for d in empty_en.diagnostics)
        assert empty_en.error is not None and "must not be empty" in empty_en.error

        empty_de = svc.generate("   ", ui_language="de")
        assert empty_de.ok is False
        assert any(d.code == "AI001" for d in empty_de.diagnostics)
        assert empty_de.error is not None and "darf nicht leer sein" in empty_de.error

        bad_mode_en = svc.generate("hello", mode="rust", ui_language="en")
        assert bad_mode_en.ok is False
        assert any(d.code == "AI005" for d in bad_mode_en.diagnostics)
        assert bad_mode_en.error is not None and "Unsupported target mode" in bad_mode_en.error

        bad_mode_de = svc.generate("hello", mode="rust", ui_language="de")
        assert bad_mode_de.ok is False
        assert any(d.code == "AI005" for d in bad_mode_de.diagnostics)
        assert bad_mode_de.error is not None and "Nicht unterstützter Zielmodus" in bad_mode_de.error

        empty_out_svc = AIModeService(
            config=AIConfig(provider="api"),
            provider=_FakeBypassProvider("   "),
        )
        ai004_en = empty_out_svc.generate("hello", max_repair_attempts=0, ui_language="en")
        assert ai004_en.ok is False and any(d.code == "AI004" for d in ai004_en.diagnostics)
        assert ai004_en.error is not None and "did not return" in ai004_en.error

        ai004_de = empty_out_svc.generate("hello", max_repair_attempts=0, ui_language="de")
        assert ai004_de.ok is False and any(d.code == "AI004" for d in ai004_de.diagnostics)
        assert ai004_de.error is not None and "keinen Qodely-Cheap-Code" in ai004_de.error


