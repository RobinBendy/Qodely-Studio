"""Echte Ende-zu-Ende-HTTP-Tests für die Qodely Studio FastAPI-API über lokalen uvicorn-Server.

Verwendet bewusst ausschließlich `uvicorn.Server` im Hintergrund-Thread und
`urllib.request` aus der Standardbibliothek (ohne `httpx`/`TestClient`).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
import socket
import threading
import time
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request
import pytest
import uvicorn

from qodely_cheap.studio.server import create_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_request(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, str, dict[str, str]]:
    url = f"{base_url}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "*/*"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib_request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib_request.urlopen(req, timeout=5.0) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, body, dict(resp.headers.items())
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, body, dict(exc.headers.items())


@pytest.fixture(scope="module")
def studio_server(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, Path]:
    export_dir = tmp_path_factory.mktemp("studio_exports")
    app = create_app(export_dir=export_dir)
    port = _find_free_port()
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="error",
        access_log=False,
    )
    server = uvicorn.Server(config)
    # Signal-Handler im Worker-Thread deaktivieren
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    ready = False
    while time.monotonic() < deadline:
        try:
            status, _body, _headers = _http_request(base_url, "GET", "/api/health")
            if status == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.05)

    assert ready, "Qodely Studio Server konnte nicht rechtzeitig gestartet werden."

    try:
        yield base_url, export_dir
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)


# =============================================================================
# 1. Statische Assets, Health, Modes, Docs & Examples
# =============================================================================


class TestStudioReadEndpoints:
    def test_frontend_and_static_assets(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server

        status_idx, body_idx, headers_idx = _http_request(base_url, "GET", "/")
        assert status_idx == 200
        assert "text/html" in headers_idx.get("content-type", "").lower()
        assert "Qodely" in body_idx

        status_css, body_css, _ = _http_request(base_url, "GET", "/static/styles.css")
        assert status_css == 200
        assert len(body_css) > 100

        status_js, body_js, _ = _http_request(base_url, "GET", "/static/app.js")
        assert status_js == 200
        assert len(body_js) > 100

        status_gsap, body_gsap, _ = _http_request(base_url, "GET", "/static/vendor/gsap.min.js")
        assert status_gsap == 200
        assert len(body_gsap) > 10000

    def test_health_and_modes(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server

        status, body, _ = _http_request(base_url, "GET", "/api/health")
        assert status == 200
        health = json.loads(body)
        assert health["status"] == "ok"
        assert health["active_mode"] == "python"

        status_m, body_m, _ = _http_request(base_url, "GET", "/api/modes")
        assert status_m == 200
        modes_data = json.loads(body_m)
        assert modes_data["active_mode"] == "python"
        by_id = {m["id"]: m for m in modes_data["modes"]}
        assert by_id["python"]["implemented"] is True
        assert by_id["csharp"]["implemented"] is False
        assert by_id["cpp"]["implemented"] is False
        assert by_id["javascript"]["implemented"] is True

    def test_docs_commands_and_filters(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server

        status, body, _ = _http_request(base_url, "GET", "/api/docs/commands")
        assert status == 200
        data = json.loads(body)
        assert data["total_commands"] == 131
        assert data["filtered_commands"] == 131

        status_k, body_k, _ = _http_request(base_url, "GET", "/api/docs/commands?command_class=K")
        assert status_k == 200
        data_k = json.loads(body_k)
        assert data_k["filtered_commands"] == 16
        assert all(c["command_class"] == "K" for c in data_k["commands"])

        status_q, body_q, _ = _http_request(base_url, "GET", "/api/docs/commands?q=sqrt")
        assert status_q == 200
        data_q = json.loads(body_q)
        assert any(c["id"] == "K11" for c in data_q["commands"])

        status_js_m, body_js_m, _ = _http_request(
            base_url, "GET", "/api/docs/commands?mode=javascript&command_class=M"
        )
        assert status_js_m == 200
        data_js_m = json.loads(body_js_m)
        assert data_js_m["mode"] == "javascript"
        assert data_js_m["filtered_commands"] == 6

    def test_examples_endpoint_all_valid(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server
        status, body, _ = _http_request(base_url, "GET", "/api/examples")
        assert status == 200
        data = json.loads(body)
        assert data["mode"] == "python"
        assert len(data["examples"]) >= 4

        for ex in data["examples"]:
            st, tr_body, _ = _http_request(
                base_url,
                "POST",
                "/api/transpile",
                {"source": ex["source"], "mode": "python"},
            )
            assert st == 200
            tr = json.loads(tr_body)
            assert tr["ok"] is True
            ast.parse(tr["python_code"])


# =============================================================================
# 2. Transpile, Validate, Run & Export Endpunkte
# =============================================================================


class TestStudioActionEndpoints:
    def test_transpile_and_validate_valid_invalid_and_unimplemented_mode(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, _ = studio_server

        # Gültig
        st, body, _ = _http_request(
            base_url,
            "POST",
            "/api/transpile",
            {"source": 'B1(N"a", K1(2, 3))\nF1(a)', "mode": "python"},
        )
        assert st == 200
        tr = json.loads(body)
        assert tr["ok"] is True
        assert tr["ast_valid"] is True
        assert "a = 2 + 3" in tr["python_code"]

        st_v, body_v, _ = _http_request(
            base_url,
            "POST",
            "/api/validate",
            {"source": 'B1(N"a", 10)', "mode": "python"},
        )
        assert st_v == 200
        assert json.loads(body_v)["ok"] is True

        # Ungültig
        st_bad, body_bad, _ = _http_request(
            base_url,
            "POST",
            "/api/validate",
            {"source": 'F1("raw_string")', "mode": "python"},
        )
        assert st_bad == 200
        bad = json.loads(body_bad)
        assert bad["ok"] is False
        assert any(d["code"] == "LEX001" for d in bad["diagnostics"])

        # JavaScript-Modus (MVP) -> HTTP 200
        st_js, body_js, _ = _http_request(
            base_url,
            "POST",
            "/api/transpile",
            {"source": 'B2(x, 42)\nF1(N"Wert: {x}")', "mode": "javascript"},
        )
        assert st_js == 200
        tr_js = json.loads(body_js)
        assert tr_js["ok"] is True
        assert "const x = 42;" in tr_js["js_code"]
        assert "console.log(`Wert: ${x}`);" in tr_js["js_code"]

        # Nicht implementierte Modi (C#, C++) -> HTTP 400
        for mode in ("csharp", "cpp"):
            st_mode, body_mode, _ = _http_request(
                base_url,
                "POST",
                "/api/transpile",
                {"source": "A2", "mode": mode},
            )
            assert st_mode == 400
            assert "nicht implementiert" in json.loads(body_mode)["detail"]

            st_vmode, _, _ = _http_request(
                base_url,
                "POST",
                "/api/validate",
                {"source": "A2", "mode": mode},
            )
            assert st_vmode == 400

    def test_run_safe_and_blocked_code(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server

        # Sicherer Code OK
        st, body, _ = _http_request(
            base_url,
            "POST",
            "/api/run",
            {"source": 'F1(N"Summe:", K1(20, 22))', "mode": "python"},
        )
        assert st == 200
        data = json.loads(body)
        assert data["ok"] is True
        assert data["sandbox"]["blocked"] is False
        assert "Summe: 42" in data["sandbox"]["stdout"]

        # Gefährlicher Code J1(N"os") blockiert
        st_blk, body_blk, _ = _http_request(
            base_url,
            "POST",
            "/api/run",
            {"source": 'J1(N"os")', "mode": "python"},
        )
        assert st_blk == 200
        blk = json.loads(body_blk)
        assert blk["ok"] is False
        assert blk["sandbox"]["blocked"] is True
        assert any(f["code"] == "SEC010" for f in blk["sandbox"]["findings"])

    def test_export_first_overwrite_protection_and_path_traversal(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, export_dir = studio_server

        # Erstexport
        st1, body1, _ = _http_request(
            base_url,
            "POST",
            "/api/export",
            {
                "source": 'F1(N"Hallo Export ÄÖÜ")',
                "filename": "studio_demo",
                "overwrite": False,
                "mode": "python",
            },
        )
        assert st1 == 200
        d1 = json.loads(body1)
        assert d1["ok"] is True
        exported_file = export_dir / "studio_demo.py"
        assert exported_file.is_file()
        assert 'print("Hallo Export ÄÖÜ")' in exported_file.read_text(encoding="utf-8")

        # Überschreibschutz (overwrite=False)
        st2, body2, _ = _http_request(
            base_url,
            "POST",
            "/api/export",
            {
                "source": 'F1(N"Neu")',
                "filename": "studio_demo.py",
                "overwrite": False,
                "mode": "python",
            },
        )
        assert st2 == 200
        d2 = json.loads(body2)
        assert d2["ok"] is False
        assert "existiert bereits" in d2["export"]["error"]

        # Explizites Überschreiben (overwrite=True)
        st3, body3, _ = _http_request(
            base_url,
            "POST",
            "/api/export",
            {
                "source": 'F1(N"Aktualisiert")',
                "filename": "studio_demo.py",
                "overwrite": True,
                "mode": "python",
            },
        )
        assert st3 == 200
        assert json.loads(body3)["ok"] is True
        assert 'print("Aktualisiert")' in exported_file.read_text(encoding="utf-8")

        # Path-Traversal-Abwehr
        st4, body4, _ = _http_request(
            base_url,
            "POST",
            "/api/export",
            {
                "source": 'F1(N"evil")',
                "filename": "../evil.py",
                "overwrite": True,
                "mode": "python",
            },
        )
        assert st4 == 200
        d4 = json.loads(body4)
        assert d4["ok"] is False
        assert not (export_dir.parent / "evil.py").exists()


# =============================================================================
# 3. AI-Mode API-Endpunkte (/api/ai/*)
# =============================================================================


class TestStudioAIEndpoints:
    def test_ai_config_test_and_generate(self, studio_server: tuple[str, Path]) -> None:
        base_url, _ = studio_server

        # GET /api/ai/config
        st_get, body_get, _ = _http_request(base_url, "GET", "/api/ai/config")
        assert st_get == 200
        cfg = json.loads(body_get)
        assert cfg["provider"] == "mock"

        # POST /api/ai/config (ungültiger Provider -> 400)
        st_bad, _, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/config",
            {"provider": "unknown_provider"},
        )
        assert st_bad == 400

        # POST /api/ai/config (gültiges Update zurück auf mock)
        st_upd, body_upd, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/config",
            {"provider": "mock", "temperature": 0.0, "timeout_seconds": 15.0},
        )
        assert st_upd == 200
        upd = json.loads(body_upd)
        assert upd["provider"] == "mock"
        assert upd["timeout_seconds"] == 15.0

        # POST /api/ai/test
        st_test, body_test, _ = _http_request(base_url, "POST", "/api/ai/test", {})
        assert st_test == 200
        test_res = json.loads(body_test)
        assert test_res["ok"] is True
        assert test_res["provider"] == "mock"

        # POST /api/ai/generate (gültig)
        st_gen, body_gen, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/generate",
            {"prompt": "Addiere 10 und 32"},
        )
        assert st_gen == 200
        gen = json.loads(body_gen)
        assert gen["ok"] is True
        assert gen["security_blocked"] is False
        assert gen["qodely_code"]
        assert gen["python_code"]
        ast.parse(gen["python_code"])

        # POST /api/ai/generate (leerer Whitespace-Prompt -> 400)
        st_empty, _, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/generate",
            {"prompt": "   "},
        )
        assert st_empty == 400

    def test_ai_providers_endpoint_and_ui_liquid_glass_aero_secret(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, _ = studio_server

        # Alle 9 Provider über /api/ai/providers abrufbar
        st_p, body_p, _ = _http_request(base_url, "GET", "/api/ai/providers")
        assert st_p == 200
        providers = json.loads(body_p)["providers"]
        provider_ids = {p["id"] for p in providers}
        assert {"mock", "ollama", "groq", "freellm", "openrouter", "gemini", "deepseek", "mistral", "api"} <= provider_ids

        # Wechsel auf groq übernimmt Standard-Presets automatisch
        st_groq, body_groq, _ = _http_request(
            base_url, "POST", "/api/ai/config", {"provider": "groq"}
        )
        assert st_groq == 200
        groq_cfg = json.loads(body_groq)
        assert groq_cfg["provider"] == "groq"
        assert groq_cfg["api_key_env"] == "GROQ_API_KEY"
        assert "groq.com" in groq_cfg["base_url"]

        # Zurück auf mock setzen
        _http_request(base_url, "POST", "/api/ai/config", {"provider": "mock"})

        # UI-Checks: keine sichtbare "GSAP Motion"-Erwähnung, Liquid Glass & Frutiger Aero Secret vorhanden
        st_html, html, _ = _http_request(base_url, "GET", "/")
        assert st_html == 200
        assert "GSAP Motion" not in html
        assert 'id="brand-logo"' in html
        assert 'value="groq"' in html
        assert 'value="freellm"' in html

        st_css, css, _ = _http_request(base_url, "GET", "/static/styles.css")
        assert st_css == 200
        assert "backdrop-filter" in css
        assert '[data-theme="aero-light"]' in css
        assert '[data-theme="aero-dark"]' in css

        # Persistent Memory Endpunkte (/api/memory/*)
        st_m1, body_m1, _ = _http_request(base_url, "GET", "/api/memory")
        assert st_m1 == 200
        mem = json.loads(body_m1)
        assert "preferences" in mem and "history" in mem and "ai_memory" in mem

        st_ms, body_ms, _ = _http_request(
            base_url,
            "POST",
            "/api/memory/state",
            {
                "preferences": {"theme": "aero-dark", "aero_unlocked": True},
                "workspace_draft": {"mode": "python", "source": 'F1(N"Persistiert")', "title": "Draft"},
            },
        )
        assert st_ms == 200
        assert json.loads(body_ms)["preferences"]["aero_unlocked"] is True

        st_mh, body_mh, _ = _http_request(
            base_url,
            "POST",
            "/api/memory/history",
            {"title": "Snapshot 1", "mode": "python", "source": 'F1(N"Snap")', "output_code": 'print("Snap")\n'},
        )
        assert st_mh == 200
        entry_id = json.loads(body_mh)["entry"]["id"]

        st_md, body_md, _ = _http_request(base_url, "DELETE", f"/api/memory/history/{entry_id}")
        assert st_md == 200
        assert json.loads(body_md)["removed"] is True

        st_ma, _, _ = _http_request(base_url, "DELETE", "/api/memory/ai")
        assert st_ma == 200

    def test_java_mode_endpoints_and_chat_sessions_lifecycle(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, _ = studio_server

        # 1. /api/modes meldet Java als implementiert (C# & C++ bleiben geplant)
        st_m, body_m, _ = _http_request(base_url, "GET", "/api/modes")
        assert st_m == 200
        by_id = {m["id"]: m for m in json.loads(body_m)["modes"]}
        assert by_id["java"]["implemented"] is True
        assert by_id["java"]["file_extension"] == ".java"
        assert by_id["csharp"]["implemented"] is False
        assert by_id["cpp"]["implemented"] is False

        # 2. /api/docs/commands?mode=java & /api/examples?mode=java
        st_docs, body_docs, _ = _http_request(base_url, "GET", "/api/docs/commands?mode=java&command_class=M")
        assert st_docs == 200
        docs_java = json.loads(body_docs)
        assert docs_java["mode"] == "java"
        assert docs_java["filtered_commands"] >= 4
        assert all(c["command_class"] == "M" for c in docs_java["commands"])

        st_ex, body_ex, _ = _http_request(base_url, "GET", "/api/examples?mode=java")
        assert st_ex == 200
        ex_data = json.loads(body_ex)
        assert ex_data["mode"] == "java"
        assert len(ex_data["examples"]) >= 3

        # 3. /api/transpile, /api/validate & /api/export im Java-Modus
        java_qc = 'B2(x, 42)\nF1(N"Wert: {x}")'
        st_tr, body_tr, _ = _http_request(
            base_url, "POST", "/api/transpile", {"source": java_qc, "mode": "java"}
        )
        assert st_tr == 200
        tr_java = json.loads(body_tr)
        assert tr_java["ok"] is True
        assert "public class Main" in tr_java["java_code"]
        assert "System.out.println" in tr_java["java_code"]
        assert tr_java["output_code"] == tr_java["java_code"]

        st_val, body_val, _ = _http_request(
            base_url, "POST", "/api/validate", {"source": java_qc, "mode": "java"}
        )
        assert st_val == 200
        assert json.loads(body_val)["ok"] is True

        st_exp, body_exp, _ = _http_request(
            base_url,
            "POST",
            "/api/export",
            {"source": java_qc, "filename": "Main.java", "overwrite": True, "mode": "java"},
        )
        assert st_exp == 200
        exp_data = json.loads(body_exp)
        assert exp_data["ok"] is True
        assert exp_data["export"]["path"].endswith(".java")

        # 4. Java- & JavaScript-Sandboxen laufen isoliert über /api/run; ungeplante Modi bleiben HTTP 400
        st_run, body_run, _ = _http_request(
            base_url, "POST", "/api/run", {"source": java_qc, "mode": "java"}
        )
        assert st_run == 200
        run_java = json.loads(body_run)
        assert run_java["ok"] is True
        assert run_java["mode"] == "java"
        assert "Wert: 42" in run_java["sandbox"]["stdout"]

        st_run_js, body_run_js, _ = _http_request(
            base_url, "POST", "/api/run", {"source": 'F1(N"Hallo JS")', "mode": "javascript"}
        )
        assert st_run_js == 200
        run_js = json.loads(body_run_js)
        assert run_js["ok"] is True
        assert run_js["mode"] == "javascript"
        assert "Hallo JS" in run_js["sandbox"]["stdout"]

        st_run_unimpl, _, _ = _http_request(
            base_url, "POST", "/api/run", {"source": 'F1(N"hi")', "mode": "csharp"}
        )
        assert st_run_unimpl == 400

        # 5. Chat-Session-Lebenszyklus (+ New, Auto-Save, AI-Turn im Chat, Select, Delete)
        st_c1, body_c1, _ = _http_request(
            base_url, "POST", "/api/memory/chats", {"title": "New Chat", "mode": "java"}
        )
        assert st_c1 == 200
        c1 = json.loads(body_c1)
        chat1_id = c1["chat"]["id"]
        assert c1["active_chat_id"] == chat1_id

        st_save, body_save, _ = _http_request(
            base_url,
            "PUT",
            f"/api/memory/chats/{chat1_id}",
            {"title": "Java Demo", "mode": "java", "source": java_qc, "output_code": tr_java["java_code"]},
        )
        assert st_save == 200
        assert json.loads(body_save)["chat"]["title"] == "Java Demo"

        # AI Mode generiert Java-Code und speichert Turn automatisch in chat1_id
        _http_request(base_url, "POST", "/api/ai/config", {"provider": "mock"})
        st_ai, body_ai, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/generate",
            {"prompt": "Addiere 15 und 27", "mode": "java", "chat_id": chat1_id},
        )
        assert st_ai == 200
        ai_res = json.loads(body_ai)
        assert ai_res["ok"] is True
        assert ai_res["mode"] == "java"
        assert ai_res["java_code"] and "public class Main" in ai_res["java_code"]
        assert len(ai_res["chat"]["messages"]) >= 1

        # Zweiten Chat erstellen, zurück wechseln und ersten löschen
        st_c2, body_c2, _ = _http_request(
            base_url, "POST", "/api/memory/chats", {"title": "Second Chat", "mode": "python"}
        )
        assert st_c2 == 200
        chat2_id = json.loads(body_c2)["chat"]["id"]

        st_sel, body_sel, _ = _http_request(base_url, "POST", f"/api/memory/chats/{chat1_id}/select")
        assert st_sel == 200
        assert json.loads(body_sel)["active_chat_id"] == chat1_id

        st_del, body_del, _ = _http_request(base_url, "DELETE", f"/api/memory/chats/{chat1_id}")
        assert st_del == 200
        del_res = json.loads(body_del)
        assert del_res["removed"] is True
        assert del_res["active_chat_id"] == chat2_id

        # Aufräumen
        _http_request(base_url, "DELETE", f"/api/memory/chats/{chat2_id}")

    def test_legal_documents_endpoint_and_licenses_button(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, _ = studio_server

        st, body, _ = _http_request(base_url, "GET", "/api/legal/documents")
        assert st == 200
        data = json.loads(body)
        assert "All Rights Reserved" in data["license_type"]
        by_id = {doc["id"]: doc for doc in data["documents"]}
        assert set(by_id) == {"license", "eula", "privacy", "ai_security", "nda", "third_party"}
        assert "All Rights Reserved" in by_id["license"]["content"]
        assert "§ 69e" in by_id["eula"]["content"]
        assert "GDPR" in by_id["privacy"]["content"]
        assert "NEVER a security guarantee" in by_id["ai_security"]["content"]
        assert "18 U.S.C. § 1833(b)" in by_id["nda"]["content"]
        assert "FastAPI" in by_id["third_party"]["content"]

        st_html, html, _ = _http_request(base_url, "GET", "/")
        assert st_html == 200
        assert 'id="btn-open-licenses"' in html
        assert 'id="licenses-modal"' in html




    def test_coding_assist_help_and_suggestions_ui_present(
        self, studio_server: tuple[str, Path]
    ) -> None:
        base_url, _ = studio_server

        st_html, html, _ = _http_request(base_url, "GET", "/")
        assert st_html == 200
        for expected_id in (
            'id="btn-toggle-coding-help"',
            'id="coding-assist-bar"',
            'id="coding-assist-content"',
            'id="coding-help-drawer"',
            'id="coding-help-search"',
            'id="coding-help-list"',
            'id="autocomplete-detail"',
            'id="btn-error-quickfix"',
        ):
            assert expected_id in html, f"Fehlendes Coding-Assist-Element im Studio-HTML: {expected_id}"

        st_css, css, _ = _http_request(base_url, "GET", "/static/styles.css")
        assert st_css == 200
        assert "var(--warn)" not in css
        assert "backdrop-filter" not in css[: css.index('[data-theme="aero')]
        assert "gsap" not in css.lower()

        st_js, js, _ = _http_request(base_url, "GET", "/static/app.js")
        assert st_js == 200
        for fn_name in (
            "function updateCodingAssist(",
            "function findActiveCallContext(",
            "function detectEditorBlockContext(",
            "function computeQuickFixesForDiagnostic(",
            "function extractLocalSymbols(",
            "function toggleCodingHelpDrawer(",
        ):
            assert fn_name in js, f"Fehlende Coding-Assist-Funktion in app.js: {fn_name}"

    def test_aero_optical_glass_lens_assets_served_cleanly(
        self, studio_server: tuple[str, Path]
    ) -> None:
        import re

        base_url, _ = studio_server

        st_html, html, _ = _http_request(base_url, "GET", "/")
        assert st_html == 200
        for fid in (
            'id="aero-glass-lens-filter"',
            'id="aero-glass-lens-row-filter"',
            'id="aero-glass-lens-ring-filter"',
            'id="aero-lens-disp-r"',
            'id="aero-lens-disp-g"',
            'id="aero-lens-disp-b"',
        ):
            assert fid in html, f"Fehlende optische SVG-Filter-ID im Studio-HTML: {fid}"
        html_no_vendor = html.replace('<script src="/static/vendor/gsap.min.js" defer></script>', "")
        assert "gsap" not in html_no_vendor.lower()

        st_css, css, _ = _http_request(base_url, "GET", "/static/styles.css")
        assert st_css == 200
        assert "url(#aero-glass-lens-filter)" in css
        assert "url(#aero-glass-lens-row-filter)" in css
        assert "url(#aero-glass-lens-ring-filter)" in css
        assert "backdrop-filter" not in css[: css.index('[data-theme="aero')]
        assert "var(--warn)" not in css
        assert "gsap" not in css.lower()

        st_js, js, _ = _http_request(base_url, "GET", "/static/app.js")
        assert st_js == 200
        assert "buildCapsuleRefractionMap" in js
        assert "buildCircularRingRefractionMap" in js
        assert "initAeroPillDragScrub" in js
        m_i18n = re.search(r"const I18N\s*=\s*\{.*?\n\s*\};", js, flags=re.S)
        assert m_i18n is not None
        assert "gsap" not in m_i18n.group(0).lower()

    def test_studio_clarifying_questions_and_strict_en_de_separation(
        self, studio_server: tuple[str, Path]
    ) -> None:
        """Prüft KI-Rückfragen (inkl. belegtem Editor) sowie strikte EN/DE-Trennung aller Endpunkte."""
        import re

        base_url, _ = studio_server

        # 1. Mock-Provider aktivieren und Rückfragen in EN + DE testen (auch mit current_code!)
        _http_request(base_url, "POST", "/api/ai/config", {"provider": "mock"})

        st_en, body_en, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/generate",
            {
                "prompt": "build an app",
                "mode": "python",
                "current_code": 'F N"Hello"',
                "allow_questions": True,
                "ui_language": "en",
            },
        )
        assert st_en == 200
        res_en = json.loads(body_en)
        assert res_en["ok"] is True
        assert res_en["needs_clarification"] is True
        assert len(res_en["questions"]) >= 2
        en_q_blob = json.dumps(res_en["questions"], ensure_ascii=False)
        assert not re.search(r"[äöüÄÖÜß]", en_q_blob), f"German leaked in EN questions: {en_q_blob}"

        st_de, body_de, _ = _http_request(
            base_url,
            "POST",
            "/api/ai/generate",
            {
                "prompt": "erstelle eine app",
                "mode": "python",
                "current_code": 'F N"Hallo"',
                "allow_questions": True,
                "ui_language": "de",
            },
        )
        assert st_de == 200
        res_de = json.loads(body_de)
        assert res_de["ok"] is True
        assert res_de["needs_clarification"] is True
        assert len(res_de["questions"]) >= 2
        de_q_blob = json.dumps(res_de["questions"], ensure_ascii=False)
        assert not re.search(r"\b(?:Which|What main task|Please clarify)\b", de_q_blob)

        # 2. Strikte EN-Trennung auf /api/modes, /api/examples und /api/docs/commands
        st_m, body_m, _ = _http_request(base_url, "GET", "/api/modes?lang=en")
        assert st_m == 200
        assert not re.search(r"[äöüÄÖÜß]|\b(?:Aktiv|Geplant|Vollständig)\b", body_m)

        for mode in ("python", "javascript", "java"):
            st_ex, body_ex, _ = _http_request(base_url, "GET", f"/api/examples?mode={mode}&lang=en")
            assert st_ex == 200
            assert not re.search(r"[äöüÄÖÜß]|\b(?:Einstieg|Grundlagen|Datenstrukturen|Hallo Welt)\b", body_ex), (
                f"German leaked into EN examples ({mode}): {body_ex[:200]}"
            )

            st_doc, body_doc, _ = _http_request(base_url, "GET", f"/api/docs/commands?mode={mode}&lang=en")
            assert st_doc == 200
            doc_data = json.loads(body_doc)
            class_blob = json.dumps(doc_data.get("class_descriptions", {}), ensure_ascii=False)
            assert not re.search(r"[äöüÄÖÜß]", class_blob), f"German leaked into EN class_descriptions ({mode})"


