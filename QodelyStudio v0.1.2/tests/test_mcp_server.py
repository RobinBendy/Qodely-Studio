"""Tests für den Qodely-Cheap Model Context Protocol (MCP) Server (JSON-RPC 2.0, Stdio, HTTP, CLI)."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys

from qodely_cheap.cli import main as cli_main
from qodely_cheap.mcp import (
    MCP_PROTOCOL_VERSION,
    QodelyMCPServer,
    build_mcp_client_config,
    serve_mcp_stdio,
)


def _rpc(method: str, params: dict | None = None, req_id: int | None = 1) -> dict:
    msg: dict = {"jsonrpc": "2.0", "method": method}
    if req_id is not None:
        msg["id"] = req_id
    if params is not None:
        msg["params"] = params
    return msg


class TestMCPProtocolAndTools:
    """Vollständige JSON-RPC-2.0-Tests für Handshake, Tools, Resources und Prompts."""

    def test_handshake_ping_and_capabilities(self, tmp_path: Path) -> None:
        server = QodelyMCPServer(export_dir=tmp_path)

        init = server.handle_message(_rpc("initialize", {"clientInfo": {"name": "test"}}, req_id=1))
        assert init is not None
        assert init["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
        assert init["result"]["serverInfo"]["name"] == "qodely-cheap"
        assert "tools" in init["result"]["capabilities"]
        assert "resources" in init["result"]["capabilities"]
        assert "prompts" in init["result"]["capabilities"]

        # Notification liefert None (keine Antwort)
        notif = server.handle_message(_rpc("notifications/initialized", req_id=None))
        assert notif is None

        ping = server.handle_message(_rpc("ping", req_id=2))
        assert ping == {"jsonrpc": "2.0", "id": 2, "result": {}}

    def test_tools_list_and_transpile_validate_all_three_modes(self, tmp_path: Path) -> None:
        server = QodelyMCPServer(export_dir=tmp_path)

        listed = server.handle_message(_rpc("tools/list", req_id=10))
        assert listed is not None
        names = {tool["name"] for tool in listed["result"]["tools"]}
        assert names == {
            "qodely_transpile",
            "qodely_validate",
            "qodely_run_sandbox",
            "qodely_lookup_commands",
            "qodely_export_code",
        }

        for mode, expected_snippet in (
            ("python", 'print("Hallo MCP")'),
            ("javascript", 'console.log("Hallo MCP");'),
            ("java", 'System.out.println("Hallo MCP");'),
        ):
            res = server.handle_message(
                _rpc(
                    "tools/call",
                    {"name": "qodely_transpile", "arguments": {"source": 'f1(n"Hallo MCP")', "mode": mode}},
                    req_id=11,
                )
            )
            assert res is not None
            tool_res = res["result"]
            assert tool_res["isError"] is False
            data = tool_res["structuredContent"]
            assert data["ok"] is True
            assert expected_snippet in data["output_code"]

            val = server.handle_message(
                _rpc(
                    "tools/call",
                    {"name": "qodely_validate", "arguments": {"source": 'F1(N"OK")', "mode": mode}},
                    req_id=12,
                )
            )
            assert val is not None and val["result"]["structuredContent"]["ok"] is True

    def test_mcp_run_sandbox_python_javascript_and_java(self, tmp_path: Path) -> None:
        server = QodelyMCPServer(export_dir=tmp_path)

        for mode, qc, expected in (
            ("python", 'B1(x, 21)\nF1(N"Py={x * 2}")\n', "Py=42\n"),
            ("javascript", 'B1(x, 21)\nF1(N"JS={x * 2}")\n', "JS=42\n"),
            ("java", 'B1(x, 21)\nF1(N"Java={x * 2}")\n', "Java=42\n"),
        ):
            res = server.handle_message(
                _rpc(
                    "tools/call",
                    {"name": "qodely_run_sandbox", "arguments": {"source": qc, "mode": mode}},
                    req_id=20,
                )
            )
            assert res is not None
            payload = res["result"]["structuredContent"]
            assert res["result"]["isError"] is False, payload
            assert payload["ok"] is True
            assert payload["sandbox"]["stdout"] == expected

    def test_mcp_lookup_commands_and_safe_export_blocks_path_traversal(self, tmp_path: Path) -> None:
        server = QodelyMCPServer(export_dir=tmp_path)

        lookup = server.handle_message(
            _rpc(
                "tools/call",
                {"name": "qodely_lookup_commands", "arguments": {"mode": "java", "query": "println"}},
                req_id=30,
            )
        )
        assert lookup is not None
        cmds = lookup["result"]["structuredContent"]["commands"]
        assert any(c["id"] == "F1" for c in cmds)

        # Sicheres Exportieren im export_dir
        exp_ok = server.handle_message(
            _rpc(
                "tools/call",
                {
                    "name": "qodely_export_code",
                    "arguments": {
                        "source": 'F1(N"Export OK")',
                        "filename": "hello_mcp.js",
                        "mode": "javascript",
                        "overwrite": True,
                    },
                },
                req_id=31,
            )
        )
        assert exp_ok is not None
        assert exp_ok["result"]["isError"] is False
        assert (tmp_path / "hello_mcp.js").is_file()

        # Path Traversal wird strikt blockiert
        exp_bad = server.handle_message(
            _rpc(
                "tools/call",
                {
                    "name": "qodely_export_code",
                    "arguments": {
                        "source": 'F1(N"nope")',
                        "filename": "../escape.py",
                        "mode": "python",
                    },
                },
                req_id=32,
            )
        )
        assert exp_bad is not None
        assert exp_bad["result"]["isError"] is True
        assert exp_bad["result"]["structuredContent"]["ok"] is False

    def test_resources_and_prompts_and_error_codes(self, tmp_path: Path) -> None:
        server = QodelyMCPServer(export_dir=tmp_path)

        res_list = server.handle_message(_rpc("resources/list", req_id=40))
        assert res_list is not None
        uris = [r["uri"] for r in res_list["result"]["resources"]]
        assert set(uris) == {
            "qodely://spec/syntax",
            "qodely://docs/python",
            "qodely://docs/javascript",
            "qodely://docs/java",
        }

        for uri in uris:
            read_res = server.handle_message(_rpc("resources/read", {"uri": uri}, req_id=41))
            assert read_res is not None
            contents = read_res["result"]["contents"]
            assert len(contents) == 1
            assert len(contents[0]["text"]) > 100

        pr_list = server.handle_message(_rpc("prompts/list", req_id=42))
        assert pr_list is not None
        assert pr_list["result"]["prompts"][0]["name"] == "qodely_write_program"

        pr_get = server.handle_message(
            _rpc(
                "prompts/get",
                {"name": "qodely_write_program", "arguments": {"task": "Fibonacci", "mode": "java"}},
                req_id=43,
            )
        )
        assert pr_get is not None
        assert "Fibonacci" in pr_get["result"]["messages"][0]["content"]["text"]

        # Unbekannte Methode -> -32601
        err_method = server.handle_message(_rpc("unknown/method", req_id=44))
        assert err_method is not None and err_method["error"]["code"] == -32601


class TestMCPStdioAndCLI:
    """Tests für Stdio-Transport (Newline + Content-Length) sowie CLI `mcp` & `run --mode`."""

    def test_stdio_newline_and_content_length_framing(self, tmp_path: Path) -> None:
        # 1. Standard Newline-delimited JSON-RPC
        req_lines = (
            json.dumps(_rpc("initialize", {}, req_id=1)) + "\n"
            + json.dumps(_rpc("notifications/initialized", req_id=None)) + "\n"
            + json.dumps(_rpc("ping", req_id=2)) + "\n"
        ).encode("utf-8")
        out_buf = io.BytesIO()
        assert serve_mcp_stdio(export_dir=tmp_path, stdin_stream=io.BytesIO(req_lines), stdout_stream=out_buf) == 0
        lines = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
        assert len(lines) == 2
        assert lines[0]["id"] == 1
        assert lines[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}

        # 2. Content-Length framed JSON-RPC
        body = json.dumps(_rpc("ping", req_id=99)).encode("utf-8")
        framed_in = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body
        framed_out = io.BytesIO()
        assert serve_mcp_stdio(export_dir=tmp_path, stdin_stream=io.BytesIO(framed_in), stdout_stream=framed_out) == 0
        raw = framed_out.getvalue().decode("utf-8")
        assert raw.startswith("Content-Length:")
        json_part = raw.split("\r\n\r\n", 1)[1]
        assert json.loads(json_part) == {"jsonrpc": "2.0", "id": 99, "result": {}}

    def test_cli_mcp_print_config_and_stdio_subprocess(self, tmp_path: Path, capsys) -> None:
        rc = cli_main(["mcp", "--export-dir", str(tmp_path), "--print-config"])
        assert rc == 0
        cfg = json.loads(capsys.readouterr().out)
        assert cfg["mcpServers"]["qodely-cheap"]["command"] == "qodely-cheap"
        assert "mcp" in cfg["mcpServers"]["qodely-cheap"]["args"]

        # Echter Subprozess-Roundtrip via `python -m qodely_cheap.cli mcp`
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        proc = subprocess.run(
            [sys.executable, "-m", "qodely_cheap.cli", "mcp", "--export-dir", str(tmp_path)],
            input=(json.dumps(_rpc("tools/call", {"name": "qodely_transpile", "arguments": {"source": 'F1(N"Sub")', "mode": "python"}}, req_id=7)) + "\n").encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=10,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
        reply = json.loads(proc.stdout.decode("utf-8").strip())
        assert reply["id"] == 7
        assert reply["result"]["structuredContent"]["ok"] is True

    def test_cli_run_supports_javascript_and_java_modes(self, tmp_path: Path, capsys) -> None:
        js_qc = tmp_path / "demo_js.qc"
        js_qc.write_text('B1(n, 7)\nF1(N"JS={n * 6}")\n', encoding="utf-8")
        assert cli_main(["run", "--mode", "javascript", str(js_qc)]) == 0
        assert capsys.readouterr().out == "JS=42\n"

        java_qc = tmp_path / "demo_java.qc"
        java_qc.write_text('B1(n, 7)\nF1(N"Java={n * 6}")\n', encoding="utf-8")
        assert cli_main(["run", "--mode", "java", str(java_qc)]) == 0
        assert capsys.readouterr().out == "Java=42\n"

    def test_studio_http_mcp_endpoints(self, tmp_path: Path) -> None:
        import socket
        import threading
        import time
        from urllib import request as url_request

        import uvicorn
        from qodely_cheap.studio.server import create_app

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

        app = create_app(export_dir=tmp_path)
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()

        base_url = f"http://127.0.0.1:{port}"
        try:
            for _ in range(50):
                try:
                    with url_request.urlopen(f"{base_url}/api/health", timeout=1) as resp:
                        if resp.status == 200:
                            break
                except OSError:
                    time.sleep(0.05)

            with url_request.urlopen(f"{base_url}/api/mcp/info", timeout=5) as resp:
                assert resp.status == 200
                info = json.loads(resp.read().decode("utf-8"))
            assert info["protocol_version"] == MCP_PROTOCOL_VERSION
            assert len(info["tools"]) == 5
            assert info["http_endpoint"].endswith("/api/mcp")

            def post_mcp(body: dict) -> tuple[int, str]:
                req = url_request.Request(
                    f"{base_url}/api/mcp",
                    data=json.dumps(body).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with url_request.urlopen(req, timeout=15) as resp:
                    return resp.status, resp.read().decode("utf-8")

            st_init, body_init = post_mcp(_rpc("initialize", {}, req_id=1))
            assert st_init == 200
            assert json.loads(body_init)["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION

            st_notif, _ = post_mcp(_rpc("notifications/initialized", req_id=None))
            assert st_notif == 204

            st_run, body_run = post_mcp(
                _rpc(
                    "tools/call",
                    {"name": "qodely_run_sandbox", "arguments": {"source": 'F1(N"HTTP-MCP-JS")', "mode": "javascript"}},
                    req_id=2,
                )
            )
            assert st_run == 200
            assert json.loads(body_run)["result"]["structuredContent"]["sandbox"]["stdout"] == "HTTP-MCP-JS\n"
        finally:
            server.should_exit = True
            thread.join(timeout=5)

        cfg = build_mcp_client_config(export_dir=tmp_path)
        assert cfg["server_name"] == "qodely-cheap"
