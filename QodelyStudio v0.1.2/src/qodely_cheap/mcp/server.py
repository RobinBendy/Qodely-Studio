"""Deterministischer Model Context Protocol (MCP) Server für Qodely-Cheap.

Implementiert JSON-RPC 2.0 (MCP Protokollversion 2024-11-05) ausschließlich mit
der Python-Standardbibliothek — ohne zusätzliche externe Abhängigkeiten, damit
sowohl CLI (`qodely-cheap mcp`), Qodely Studio (`POST /api/mcp`) als auch die
Windows-Desktop-.exe nahtlos funktionieren.

Sicherheitsgrundsatz:
Jeder Code, der über MCP ausgeführt oder exportiert wird, durchläuft zwingend
den deterministischen Qodely-Cheap-Transpiler und die statische + isolierte
Sandbox-Sicherheitsprüfung (Python, JavaScript oder Java).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, BinaryIO

from qodely_cheap import __version__
from qodely_cheap.common.exporter import (
    export_java_file,
    export_js_file,
    export_python_file,
)
from qodely_cheap.modes import get_mode
from qodely_cheap.security import redact_secrets, run_code_sandboxed

MCP_PROTOCOL_VERSION = "2024-11-05"
_SUPPORTED_MCP_MODES = ("python", "javascript", "java")
_MAX_SANDBOX_TIMEOUT = 15.0
_MIN_SANDBOX_TIMEOUT = 0.1

_SYNTAX_SPEC_MARKDOWN = """# Qodely-Cheap — Ultra-Kompakte Sprachspezifikation (MCP Referenz)

## Grundprinzipien
- **Befehlscodes sind case-insensitive**: `B1` == `b1`, `F1` == `f1`, `N"Hallo"` == `n"Hallo"`.
- **1-Buchstaben-Kürzel für Top-Befehle**: `A`–`M` entsprechen `A1`–`M1` (`F`/`P`=print, `C`=if, `Q`=elif, `O`=else, `D`=for, `W`=while, `E`=def, `R`=return, `M`=class, `I`=try, `J`=import).
- **N-Literale (verbindlich)**: Strings werden immer als `N"Text"` (oder `n"Text"`) geschrieben und unterstützen direkte `{expr}`-Interpolation (`{{` / `}}` für literale Klammern).
- **Ultra-Kompakte Kurzsyntax (25–55% kürzer als Python)**:
  - Direkte Zuweisungen: `x=10`, `x+=5`, `self.stand-=betrag`, `xs[0]=99`
  - Klammerlose Befehlsaufrufe (Statement-Ebene): `F N"Hi"`, `F x`, `R a+b`, `C x>5{...}O{...}`, `D i,1..6{F i}`, `W x<5{x+=1}`, `M Konto,inhaber,stand{...}`
  - Arrow-Funktionen: `E add,a,b=>a+b` (oder `E1(add,a,b)=>a+b`)
  - Listen- & Dict-Literale + Slicing: `[1,2,3]`, `{N"a":1}`, `xs[0]`, `xs[1:4]`, `xs[:3]`
  - Range-Operator & Ternär: `1..6` (`range(1, 6)`), `0..10..2`, `cond ? a : b`
- **Klassen A–M**:
  - `A`: Programm- & Modulsteuerung (Imports, Sleep, JSON, Pass)
  - `B`: Zuweisungen & Typkonvertierung (`B1`–`B5` oder direkt `=`, `+=`, `-=`, `*=`, `/=`)
  - `C`: Kontrollfluss (`C`/`C1` if, `Q`/`C2` elif, `O`/`C3` else, `C4` / `?:` ternär)
  - `D`: Schleifen (`D`/`D1` for, `W`/`D2` while, `D3`/`..` range, `D4` break, `D5` continue)
  - `E`: Funktionen & Rückgaben (`E`/`E1` def / `=>`, `R`/`E2` return, `E5` lambda)
  - `F`: Ein-/Ausgabe (`F`/`P`/`F1` print / console.log / System.out.println)
  - `G`–`H`: Listen/Dicts (`[...]`/`{...}`/`xs[i]`) & Dateien
  - `I`: Fehlerbehandlung (`I`/`I1` try, `I2` except/catch, `I3`/`I4` finally, `I5` raise)
  - `J`: Module & Importe (`J`/`J1` import)
  - `K`: Mathematik & Operatoren
  - `L`: Logik & Vergleiche
  - `M`: Klassen & OOP (`M`/`M1` Klasse mit Auto-Konstruktor & Auto-`self`/`this`)

## Unterstützte Zielmodi & Isolierte Sandboxen
1. **`python`** — Transpiler + AST-Audit + isolierte Python-Sandbox (`-I -S -X utf8`, Audit-Hook)
2. **`javascript`** — Transpiler + statischer JS-Audit + isolierte Node.js-Sandbox (`--disallow-code-generation-from-strings`, gehärteter Preload)
3. **`java`** — Transpiler + statischer Java-Audit + isolierte JDK-Sandbox (`javac` + `java -Xmx128m`)

## Empfohlener MCP-Workflow
1. Relevante Befehle bei Bedarf über `qodely_lookup_commands` nachschlagen.
2. Ultra-kompakten `.QC`-Code mit `qodely_transpile` prüfen und deterministisch übersetzen.
3. Optional mit `qodely_run_sandbox` in der isolierten Sandbox verifizieren.
4. Optional mit `qodely_export_code` sicher in das Export-Verzeichnis schreiben.
"""


def _normalize_mode(raw_mode: Any) -> str:
    mode = str(raw_mode or "python").strip().lower()
    if mode == "js":
        mode = "javascript"
    if mode not in _SUPPORTED_MCP_MODES:
        raise ValueError(
            f"Unbekannter oder nicht unterstützter Sprachmodus '{raw_mode}'. "
            f"Erlaubt: {', '.join(_SUPPORTED_MCP_MODES)}."
        )
    return mode


def _default_extension(mode: str) -> str:
    if mode == "javascript":
        return ".js"
    if mode == "java":
        return ".java"
    return ".py"


def build_mcp_client_config(
    *,
    export_dir: str | Path | None = None,
    studio_url: str = "http://127.0.0.1:8000",
) -> dict[str, Any]:
    """Erstellt eine kopierfertige MCP-Client-Konfiguration für Stdio- & Studio-Clients."""
    args = ["mcp"]
    if export_dir is not None:
        args.extend(["--export-dir", str(export_dir)])

    stdio_config = {
        "mcpServers": {
            "qodely-cheap": {
                "command": "qodely-cheap",
                "args": args,
            }
        }
    }
    return {
        "protocol_version": MCP_PROTOCOL_VERSION,
        "server_name": "qodely-cheap",
        "server_version": __version__,
        "stdio_command": " ".join(["qodely-cheap", *args]),
        "http_endpoint": f"{studio_url.rstrip('/')}/api/mcp",
        "client_config": stdio_config,
    }


class QodelyMCPServer:
    """Zustandsloser JSON-RPC-2.0-MCP-Server für Qodely-Cheap (Python, JavaScript, Java)."""

    def __init__(self, *, export_dir: Path | str | None = None) -> None:
        self.export_dir = Path(export_dir) if export_dir is not None else Path("exports")
        self._initialized = False

    def list_tools(self) -> list[dict[str, Any]]:
        """Liefert alle MCP-Tool-Definitionen mit JSON-Schema."""
        mode_schema = {
            "type": "string",
            "enum": list(_SUPPORTED_MCP_MODES),
            "default": "python",
            "description": "Ziel-Sprachmodus: 'python', 'javascript' oder 'java'.",
        }
        return [
            {
                "name": "qodely_transpile",
                "description": (
                    "Übersetzt Qodely-Cheap-Quellcode (.QC) deterministisch in Python, "
                    "JavaScript oder Java und liefert Zielcode sowie strukturierte Diagnostik."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Qodely-Cheap (.QC) Quellcode.",
                        },
                        "mode": mode_schema,
                    },
                    "required": ["source"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "qodely_validate",
                "description": (
                    "Prüft Qodely-Cheap-Quellcode (.QC) über Lexer, Parser und Validator "
                    "für Python, JavaScript oder Java."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Qodely-Cheap (.QC) Quellcode.",
                        },
                        "mode": mode_schema,
                    },
                    "required": ["source"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "qodely_run_sandbox",
                "description": (
                    "Transpiliert Qodely-Cheap-Quellcode (.QC) deterministisch, führt die "
                    "statische Sicherheitsprüfung durch und startet gültigen Code in der "
                    "isolierten Python-, JavaScript- (Node.js) oder Java- (JDK) Sandbox."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Qodely-Cheap (.QC) Quellcode.",
                        },
                        "mode": mode_schema,
                        "stdin": {
                            "type": "string",
                            "default": "",
                            "description": "Optionale Standardeingabe (stdin) für die Sandbox.",
                        },
                        "allow_file_ops": {
                            "type": "boolean",
                            "default": False,
                            "description": "Erlaubt relative Datei-Operationen streng innerhalb des temporären Sandbox-Verzeichnisses.",
                        },
                        "timeout_seconds": {
                            "type": "number",
                            "minimum": _MIN_SANDBOX_TIMEOUT,
                            "maximum": _MAX_SANDBOX_TIMEOUT,
                            "description": "Optionales Ausführungs-Timeout in Sekunden (0.1 bis 15.0).",
                        },
                    },
                    "required": ["source"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "qodely_lookup_commands",
                "description": (
                    "Durchsucht die verbindliche Qodely-Cheap-Befehlsregistry nach Code (z. B. B1, F1, M1), "
                    "Klasse (A-M), Name oder Beschreibung."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "mode": mode_schema,
                        "query": {
                            "type": "string",
                            "default": "",
                            "description": "Optionaler Suchbegriff (Befehlscode, Name oder Beschreibung).",
                        },
                        "command_class": {
                            "type": "string",
                            "default": "",
                            "description": "Optionaler Klassenfilter (A bis M).",
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 150,
                            "default": 30,
                            "description": "Maximale Anzahl zurückgegebener Befehle.",
                        },
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "qodely_export_code",
                "description": (
                    "Transpiliert Qodely-Cheap-Quellcode (.QC) und exportiert den erzeugten "
                    "Python-, JavaScript- oder Java-Code sicher in das konfigurierte Export-Verzeichnis."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Qodely-Cheap (.QC) Quellcode.",
                        },
                        "filename": {
                            "type": "string",
                            "description": "Relativer Zieldateiname im Export-Verzeichnis (z. B. 'demo.py', 'app.js', 'Main.java').",
                        },
                        "mode": mode_schema,
                        "overwrite": {
                            "type": "boolean",
                            "default": False,
                            "description": "Ob eine bestehende Zieldatei überschrieben werden darf.",
                        },
                    },
                    "required": ["source", "filename"],
                    "additionalProperties": False,
                },
            },
        ]

    def list_resources(self) -> list[dict[str, Any]]:
        """Liefert alle lesbaren MCP-Dokumentationsressourcen."""
        return [
            {
                "uri": "qodely://spec/syntax",
                "name": "Qodely-Cheap v0.1.2 Sprachspezifikation",
                "description": "Kompakte Syntaxregeln, N-Literale, Klassen A-M und Sandbox-Garantien.",
                "mimeType": "text/markdown",
            },
            {
                "uri": "qodely://docs/python",
                "name": "Qodely-Cheap Befehlsreferenz (Python)",
                "description": "Vollständige generierte Befehlsreferenz für den Python-Modus.",
                "mimeType": "text/markdown",
            },
            {
                "uri": "qodely://docs/javascript",
                "name": "Qodely-Cheap Befehlsreferenz (JavaScript)",
                "description": "Vollständige generierte Befehlsreferenz für den JavaScript-Modus.",
                "mimeType": "text/markdown",
            },
            {
                "uri": "qodely://docs/java",
                "name": "Qodely-Cheap Befehlsreferenz (Java)",
                "description": "Vollständige generierte Befehlsreferenz für den Java-Modus.",
                "mimeType": "text/markdown",
            },
        ]

    def read_resource(self, uri: str) -> dict[str, Any]:
        """Liest eine MCP-Ressource anhand ihrer URI."""
        if uri == "qodely://spec/syntax":
            text = _SYNTAX_SPEC_MARKDOWN
        elif uri == "qodely://docs/python":
            text = get_mode("python").export_registry_markdown()
        elif uri == "qodely://docs/javascript":
            text = get_mode("javascript").export_registry_markdown()
        elif uri == "qodely://docs/java":
            text = get_mode("java").export_registry_markdown()
        else:
            raise KeyError(f"Unbekannte MCP-Ressource: {uri}")

        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "text/markdown",
                    "text": text,
                }
            ]
        }

    def list_prompts(self) -> list[dict[str, Any]]:
        """Liefert alle wiederverwendbaren MCP-Prompt-Vorlagen."""
        return [
            {
                "name": "qodely_write_program",
                "description": (
                    "Erstellt einen strukturierten Auftrag, um ein kompaktes Qodely-Cheap-Programm (.QC) "
                    "zu schreiben, zu transpilieren und in der isolierten Sandbox zu testen."
                ),
                "arguments": [
                    {
                        "name": "task",
                        "description": "Aufgabenbeschreibung für das gewünschte Programm.",
                        "required": True,
                    },
                    {
                        "name": "mode",
                        "description": "Zielsprache: python, javascript oder java (Standard: python).",
                        "required": False,
                    },
                ],
            }
        ]

    def get_prompt(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Liefert die konkrete Nachrichtensequenz für einen MCP-Prompt."""
        if name != "qodely_write_program":
            raise KeyError(f"Unbekannter MCP-Prompt: {name}")
        args = arguments or {}
        task = str(args.get("task", "")).strip()
        if not task:
            raise ValueError("Prompt-Argument 'task' darf nicht leer sein.")
        mode = _normalize_mode(args.get("mode", "python"))
        prompt_text = (
            f"Schreibe ein kompaktes, idiomatisches Qodely-Cheap-Programm (.QC) für den Modus '{mode}'.\n"
            f"Aufgabe: {task}\n\n"
            "Vorgehen:\n"
            f"1. Nutze bei Bedarf `qodely_lookup_commands(mode=\"{mode}\")` für exakte Befehlscodes.\n"
            "2. Verwende N-Literale (`N\"...\"`) mit direkter `{expr}`-Interpolation und direkte Bezeichner/Operatoren.\n"
            f"3. Prüfe deinen Code zwingend mit `qodely_transpile(source=..., mode=\"{mode}\")`.\n"
            f"4. Verifiziere das Laufzeitverhalten mit `qodely_run_sandbox(source=..., mode=\"{mode}\")`."
        )
        return {
            "description": f"Qodely-Cheap Programmierauftrag ({mode})",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": prompt_text,
                    },
                }
            ],
        }

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Führt ein MCP-Tool deterministisch aus und gibt eine MCP-konforme Tool-Antwort zurück."""
        args = arguments if isinstance(arguments, dict) else {}

        if name == "qodely_transpile":
            return self._tool_transpile(args)
        if name == "qodely_validate":
            return self._tool_validate(args)
        if name == "qodely_run_sandbox":
            return self._tool_run_sandbox(args)
        if name == "qodely_lookup_commands":
            return self._tool_lookup_commands(args)
        if name == "qodely_export_code":
            return self._tool_export_code(args)
        raise KeyError(f"Unbekanntes MCP-Tool: {name}")

    def _pack_tool_result(self, payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
        text = redact_secrets(json.dumps(payload, indent=2, ensure_ascii=False))
        return {
            "content": [{"type": "text", "text": text}],
            "structuredContent": payload,
            "isError": is_error,
        }

    def _tool_transpile(self, args: dict[str, Any]) -> dict[str, Any]:
        source = args.get("source")
        if not isinstance(source, str):
            raise ValueError("Argument 'source' muss eine Zeichenkette sein.")
        mode = _normalize_mode(args.get("mode", "python"))
        result = get_mode(mode).transpile(source)
        code = result.output_code if result.output_code is not None else result.python_code
        payload = {
            "ok": result.ok,
            "mode": mode,
            "output_code": code,
            "diagnostics": [d.to_dict() for d in result.diagnostics],
        }
        return self._pack_tool_result(payload, is_error=not result.ok)

    def _tool_validate(self, args: dict[str, Any]) -> dict[str, Any]:
        source = args.get("source")
        if not isinstance(source, str):
            raise ValueError("Argument 'source' muss eine Zeichenkette sein.")
        mode = _normalize_mode(args.get("mode", "python"))
        result = get_mode(mode).validate(source)
        payload = {
            "ok": result.ok,
            "mode": mode,
            "diagnostics": [d.to_dict() for d in result.diagnostics],
        }
        return self._pack_tool_result(payload, is_error=not result.ok)

    def _tool_run_sandbox(self, args: dict[str, Any]) -> dict[str, Any]:
        source = args.get("source")
        if not isinstance(source, str):
            raise ValueError("Argument 'source' muss eine Zeichenkette sein.")
        mode = _normalize_mode(args.get("mode", "python"))
        stdin_data = str(args.get("stdin", "") or "")
        allow_file_ops = bool(args.get("allow_file_ops", False))

        timeout_raw = args.get("timeout_seconds")
        timeout_seconds: float | None = None
        if timeout_raw is not None:
            try:
                parsed = float(timeout_raw)
            except (TypeError, ValueError) as exc:
                raise ValueError("Argument 'timeout_seconds' muss eine Zahl sein.") from exc
            timeout_seconds = max(_MIN_SANDBOX_TIMEOUT, min(_MAX_SANDBOX_TIMEOUT, parsed))

        transpile_res = get_mode(mode).transpile(source)
        code = transpile_res.output_code if transpile_res.output_code is not None else transpile_res.python_code
        if not transpile_res.ok or code is None:
            payload = {
                "ok": False,
                "mode": mode,
                "transpile": transpile_res.to_dict(),
                "sandbox": None,
            }
            return self._pack_tool_result(payload, is_error=True)

        sb = run_code_sandboxed(
            mode,
            code,
            timeout_seconds=timeout_seconds,
            stdin_data=stdin_data,
            allow_file_ops=allow_file_ops,
        )
        payload = {
            "ok": sb.ok,
            "mode": mode,
            "output_code": code,
            "sandbox": sb.to_dict(),
        }
        return self._pack_tool_result(payload, is_error=not sb.ok)

    def _tool_lookup_commands(self, args: dict[str, Any]) -> dict[str, Any]:
        mode = _normalize_mode(args.get("mode", "python"))
        query = str(args.get("query", "") or "").strip().lower()
        command_class = str(args.get("command_class", "") or "").strip().upper()
        try:
            limit = int(args.get("limit", 30))
        except (TypeError, ValueError):
            limit = 30
        limit = max(1, min(150, limit))

        reg = get_mode(mode).export_registry_json()
        all_cmds = reg.get("commands", [])
        matches: list[dict[str, Any]] = []

        for cmd in all_cmds:
            cls = str(cmd.get("command_class") or cmd.get("class") or "").upper()
            if command_class and cls != command_class:
                continue
            cid = str(cmd.get("id") or "")
            cname = str(cmd.get("name") or "")
            desc = str(cmd.get("description") or cmd.get("summary") or "")
            sig = str(cmd.get("signature") or "")
            template = str(
                cmd.get("python_template")
                or cmd.get("js_template")
                or cmd.get("java_output")
                or ""
            )
            if query:
                haystack = f"{cid} {cname} {sig} {desc} {template}".lower()
                if query not in haystack:
                    continue
            matches.append(
                {
                    "id": cid,
                    "class": cls,
                    "name": cname,
                    "signature": sig,
                    "description": desc,
                    "template": template,
                    "examples": cmd.get("examples", [])[:2],
                }
            )
            if len(matches) >= limit:
                break

        payload = {
            "ok": True,
            "mode": mode,
            "total_in_mode": len(all_cmds),
            "returned": len(matches),
            "commands": matches,
        }
        return self._pack_tool_result(payload, is_error=False)

    def _tool_export_code(self, args: dict[str, Any]) -> dict[str, Any]:
        source = args.get("source")
        filename = args.get("filename")
        if not isinstance(source, str):
            raise ValueError("Argument 'source' muss eine Zeichenkette sein.")
        if not isinstance(filename, str) or not filename.strip():
            raise ValueError("Argument 'filename' darf nicht leer sein.")

        mode = _normalize_mode(args.get("mode", "python"))
        overwrite = bool(args.get("overwrite", False))

        transpile_res = get_mode(mode).transpile(source)
        code = transpile_res.output_code if transpile_res.output_code is not None else transpile_res.python_code
        if not transpile_res.ok or code is None:
            payload = {
                "ok": False,
                "mode": mode,
                "transpile": transpile_res.to_dict(),
                "export": None,
            }
            return self._pack_tool_result(payload, is_error=True)

        target_name = filename.strip()
        expected_ext = _default_extension(mode)
        if not target_name.lower().endswith(expected_ext):
            target_name += expected_ext

        if mode == "javascript":
            exp = export_js_file(code, target_name, overwrite=overwrite, base_dir=self.export_dir)
        elif mode == "java":
            exp = export_java_file(code, target_name, overwrite=overwrite, base_dir=self.export_dir)
        else:
            exp = export_python_file(code, target_name, overwrite=overwrite, base_dir=self.export_dir)

        payload = {
            "ok": exp.ok,
            "mode": mode,
            "export": exp.to_dict(),
        }
        return self._pack_tool_result(payload, is_error=not exp.ok)

    def get_server_info(self, *, studio_url: str = "http://127.0.0.1:8000") -> dict[str, Any]:
        """Liefert Metadaten, Fähigkeiten und kopierfertige Client-Konfiguration."""
        cfg = build_mcp_client_config(export_dir=self.export_dir, studio_url=studio_url)
        return {
            **cfg,
            "supported_modes": list(_SUPPORTED_MCP_MODES),
            "tools": [
                {"name": tool["name"], "description": tool["description"]}
                for tool in self.list_tools()
            ],
            "resources": [
                {"uri": res["uri"], "name": res["name"]}
                for res in self.list_resources()
            ],
            "prompts": [
                {"name": pr["name"], "description": pr["description"]}
                for pr in self.list_prompts()
            ],
        }

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        """Verarbeitet eine einzelne JSON-RPC-2.0-Nachricht und liefert die Antwort (oder None bei Notification)."""
        if not isinstance(message, dict):
            return self._jsonrpc_error(None, -32600, "Invalid Request: JSON-RPC-Nachricht muss ein Objekt sein.")

        req_id = message.get("id")
        is_notification = "id" not in message
        method = message.get("method")
        params = message.get("params")

        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
            return self._jsonrpc_error(req_id, -32600, "Invalid Request: 'jsonrpc': '2.0' und 'method' erforderlich.")

        if params is not None and not isinstance(params, dict):
            return self._jsonrpc_error(req_id, -32602, "Invalid params: 'params' muss ein Objekt sein.")
        params_dict: dict[str, Any] = params or {}

        # Benachrichtigungen (keine Antwort senden)
        if method.startswith("notifications/"):
            if method == "notifications/initialized":
                self._initialized = True
            return None if is_notification else self._jsonrpc_result(req_id, {})

        try:
            if method == "initialize":
                self._initialized = True
                result: dict[str, Any] = {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                        "prompts": {"listChanged": False},
                    },
                    "serverInfo": {
                        "name": "qodely-cheap",
                        "version": __version__,
                    },
                    "instructions": (
                        "Qodely-Cheap MCP Server: Nutze qodely_transpile, qodely_validate, "
                        "qodely_run_sandbox (Python/JavaScript/Java), qodely_lookup_commands "
                        "und qodely_export_code für deterministische Code-Erzeugung und sichere Ausführung."
                    ),
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": self.list_tools()}
            elif method == "tools/call":
                tool_name = params_dict.get("name")
                if not isinstance(tool_name, str) or not tool_name:
                    return self._jsonrpc_error(req_id, -32602, "Invalid params: 'name' erforderlich.")
                tool_args = params_dict.get("arguments")
                if tool_args is not None and not isinstance(tool_args, dict):
                    return self._jsonrpc_error(req_id, -32602, "Invalid params: 'arguments' muss ein Objekt sein.")
                result = self.call_tool(tool_name, tool_args)
            elif method == "resources/list":
                result = {"resources": self.list_resources()}
            elif method == "resources/read":
                uri = params_dict.get("uri")
                if not isinstance(uri, str) or not uri:
                    return self._jsonrpc_error(req_id, -32602, "Invalid params: 'uri' erforderlich.")
                result = self.read_resource(uri)
            elif method == "prompts/list":
                result = {"prompts": self.list_prompts()}
            elif method == "prompts/get":
                prompt_name = params_dict.get("name")
                if not isinstance(prompt_name, str) or not prompt_name:
                    return self._jsonrpc_error(req_id, -32602, "Invalid params: 'name' erforderlich.")
                prompt_args = params_dict.get("arguments")
                if prompt_args is not None and not isinstance(prompt_args, dict):
                    return self._jsonrpc_error(req_id, -32602, "Invalid params: 'arguments' muss ein Objekt sein.")
                result = self.get_prompt(prompt_name, prompt_args)
            else:
                return self._jsonrpc_error(req_id, -32601, f"Method not found: '{method}'.")
        except KeyError as exc:
            return self._jsonrpc_error(req_id, -32602, redact_secrets(str(exc.args[0] if exc.args else exc)))
        except ValueError as exc:
            return self._jsonrpc_error(req_id, -32602, redact_secrets(str(exc)))
        except Exception as exc:  # pragma: no cover - defensive Schutzschicht
            return self._jsonrpc_error(req_id, -32603, redact_secrets(f"Internal error: {exc}"))

        if is_notification:
            return None
        return self._jsonrpc_result(req_id, result)

    @staticmethod
    def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    @staticmethod
    def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": redact_secrets(message)},
        }


def _read_stdio_message(stream: BinaryIO) -> tuple[str | None, bool]:
    """Liest eine JSON-RPC-Nachricht via Zeilenformat oder Content-Length-Header.

    Gibt `(raw_json_str, use_content_length_framing)` zurück. Bei EOF -> `(None, False)`.
    """
    while True:
        first_line = stream.readline()
        if not first_line:
            return None, False
        stripped = first_line.strip()
        if not stripped:
            continue

        lower = stripped.lower()
        if lower.startswith(b"content-length:"):
            try:
                content_length = int(stripped.split(b":", 1)[1].strip())
            except ValueError:
                return "", True
            # Weitere Header bis zur Leerzeile überspringen
            while True:
                header_line = stream.readline()
                if not header_line or header_line in (b"\r\n", b"\n"):
                    break
            body = stream.read(max(0, content_length))
            return body.decode("utf-8", errors="replace"), True

        return stripped.decode("utf-8", errors="replace"), False


def _write_stdio_message(
    stream: BinaryIO,
    payload: dict[str, Any],
    *,
    use_content_length: bool = False,
) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if use_content_length:
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stream.write(header)
        stream.write(encoded)
    else:
        stream.write(encoded + b"\n")
    stream.flush()


def serve_mcp_stdio(
    *,
    export_dir: Path | str | None = None,
    stdin_stream: BinaryIO | None = None,
    stdout_stream: BinaryIO | None = None,
) -> int:
    """Startet den Qodely-Cheap MCP-Server über stdin/stdout (JSON-RPC 2.0)."""
    server = QodelyMCPServer(export_dir=export_dir)
    in_stream = stdin_stream if stdin_stream is not None else sys.stdin.buffer
    out_stream = stdout_stream if stdout_stream is not None else sys.stdout.buffer

    while True:
        raw_text, framed = _read_stdio_message(in_stream)
        if raw_text is None:
            return 0
        if not raw_text.strip():
            continue

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            err = QodelyMCPServer._jsonrpc_error(None, -32700, f"Parse error: {exc.msg}")
            _write_stdio_message(out_stream, err, use_content_length=framed)
            continue

        if isinstance(parsed, list):
            responses = []
            for item in parsed:
                resp = server.handle_message(item)
                if resp is not None:
                    responses.append(resp)
            if responses:
                encoded = json.dumps(responses, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                if framed:
                    out_stream.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded)
                else:
                    out_stream.write(encoded + b"\n")
                out_stream.flush()
            continue

        response = server.handle_message(parsed)
        if response is not None:
            _write_stdio_message(out_stream, response, use_content_length=framed)
