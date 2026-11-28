"""Kommandozeilen-Schnittstelle (CLI) für Qodely-Cheap (Human Mode, AI Mode, Export, Studio)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from qodely_cheap import __version__
from qodely_cheap.common.exporter import export_java_file, export_js_file, export_python_file
from qodely_cheap.common.mode_interface import SUPPORTED_MODES
from qodely_cheap.modes import get_mode
from qodely_cheap.modes.python import DEFAULT_REGISTRY, transpile_python, validate_python
from qodely_cheap.security import run_code_sandboxed


def _read_source(file_arg: str) -> str:
    if file_arg == "-":
        return sys.stdin.read()
    path = Path(file_arg)
    if not path.is_file():
        raise FileNotFoundError(f"Eingabedatei nicht gefunden: {path}")
    return path.read_text(encoding="utf-8")


def _print_diagnostics(result_diags: list[object]) -> None:
    for diag in result_diags:
        if hasattr(diag, "format_human"):
            print(diag.format_human(), file=sys.stderr)
        else:
            print(str(diag), file=sys.stderr)


def _export_for_mode(mode: str, code: str, output: str, *, overwrite: bool):
    norm = mode.strip().lower()
    if norm in ("javascript", "js"):
        return export_js_file(code, output, overwrite=overwrite)
    if norm == "java":
        return export_java_file(code, output, overwrite=overwrite)
    return export_python_file(code, output, overwrite=overwrite)


def _cmd_validate(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    mode = getattr(args, "mode", "python")
    result = get_mode(mode).validate(source) if mode != "python" else validate_python(source)
    if result.ok:
        print(f"OK: Qodely-Cheap-Code ({mode}) ist syntaktisch und semantisch gültig.")
        return 0
    _print_diagnostics(result.diagnostics)
    return 1


def _cmd_transpile(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    mode = getattr(args, "mode", "python")
    result = get_mode(mode).transpile(source) if mode != "python" else transpile_python(source)
    code = result.output_code if result.output_code is not None else result.python_code
    if not result.ok or code is None:
        _print_diagnostics(result.diagnostics)
        return 1

    if args.output:
        exp = _export_for_mode(mode, code, args.output, overwrite=args.overwrite)
        if not exp.ok:
            print(f"EXPORT-FEHLER: {exp.error}", file=sys.stderr)
            return 1
        print(f"Exportiert: {exp.path} ({exp.bytes_written} Bytes)")
        return 0

    print(code)
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    mode = getattr(args, "mode", "python")
    result = get_mode(mode).transpile(source) if mode != "python" else transpile_python(source)
    code = result.output_code if result.output_code is not None else result.python_code
    if not result.ok or code is None:
        _print_diagnostics(result.diagnostics)
        return 1
    exp = _export_for_mode(mode, code, args.output, overwrite=args.overwrite)
    if not exp.ok:
        print(f"EXPORT-FEHLER: {exp.error}", file=sys.stderr)
        return 1
    print(f"Erfolgreich exportiert nach: {exp.path} ({exp.bytes_written} Bytes)")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    source = _read_source(args.file)
    mode = getattr(args, "mode", "python")
    result = get_mode(mode).transpile(source) if mode != "python" else transpile_python(source)
    code = result.output_code if result.output_code is not None else result.python_code
    if not result.ok or code is None:
        _print_diagnostics(result.diagnostics)
        return 1

    sb = run_code_sandboxed(
        mode,
        code,
        timeout_seconds=args.timeout,
        allow_file_ops=args.allow_file_ops,
    )
    if sb.blocked:
        print(f"SICHERHEITSBLOCKADE ({mode}): Ausführung durch Sandbox-Policy verhindert.", file=sys.stderr)
        for finding in sb.findings:
            print(f"  - [{finding.code}] {finding.message}", file=sys.stderr)
        return 2
    if sb.stdout:
        sys.stdout.write(sb.stdout)
    if sb.stderr:
        sys.stderr.write(sb.stderr)
    if sb.timed_out:
        timeout_val = args.timeout if args.timeout is not None else (6.0 if mode == "java" else (3.0 if mode == "javascript" else 2.0))
        print(f"TIMEOUT ({mode}): Ausführung nach {timeout_val:.1f}s abgebrochen.", file=sys.stderr)
        return 124
    return 0 if sb.ok else (sb.exit_code or 1)


def _cmd_ai(args: argparse.Namespace) -> int:
    from qodely_cheap.ai_mode import (
        AIConfig,
        AIModeService,
        get_provider_preset,
        load_config_from_env,
    )

    base_cfg = load_config_from_env()
    chosen_provider = args.provider or base_cfg.provider
    preset = get_provider_preset(chosen_provider)
    switched = args.provider is not None and args.provider != base_cfg.provider
    config = AIConfig(
        provider=chosen_provider,
        model=args.model or (str(preset["default_model"]) if switched else base_cfg.model),
        base_url=args.base_url or (str(preset["default_base_url"]) if switched else base_cfg.base_url),
        api_key_env=str(preset["default_api_key_env"]) if switched else base_cfg.api_key_env,
        timeout_seconds=args.timeout,
        temperature=0.0,
    )
    mode = getattr(args, "mode", "python")
    service = AIModeService(config=config)
    res = service.generate(args.prompt, mode=mode)
    target_code = (
        res.pipeline_result.output_code
        if res.pipeline_result and res.pipeline_result.output_code is not None
        else (res.pipeline_result.python_code if res.pipeline_result else None)
    )
    if not res.ok or not res.pipeline_result or not target_code:
        print(f"AI-MODUS FEHLER ({res.provider}): {res.error or 'Ungültige Ausgabe'}", file=sys.stderr)
        _print_diagnostics(res.diagnostics)
        if res.qodely_code:
            print("\n--- Erzeugter Qodely-Cheap-Code (abgewiesen) ---", file=sys.stderr)
            print(res.qodely_code, file=sys.stderr)
        return 1

    print("# === Generierter Qodely-Cheap-Code ===")
    print(res.qodely_code)
    print(f"\n# === Deterministisch übersetzter {mode.capitalize()}-Code ===")
    print(target_code)

    if args.output:
        exp = _export_for_mode(mode, target_code, args.output, overwrite=args.overwrite)
        if not exp.ok:
            print(f"EXPORT-FEHLER: {exp.error}", file=sys.stderr)
            return 1
        print(f"\nExportiert nach: {exp.path}")
    return 0


_DOCS_DEFAULTS: dict[str, tuple[str, str]] = {
    "python": ("docs/commands_python.json", "docs/COMMAND_REFERENCE.md"),
    "javascript": ("docs/commands_javascript.json", "docs/COMMAND_REFERENCE_JS.md"),
    "java": ("docs/commands_java.json", "docs/COMMAND_REFERENCE_JAVA.md"),
}


def _cmd_docs(args: argparse.Namespace) -> int:
    mode = getattr(args, "mode", "python")
    mode_impl = get_mode(mode)
    default_json, default_md = _DOCS_DEFAULTS.get(mode, _DOCS_DEFAULTS["python"])
    json_path = Path(args.json_out or default_json)
    md_path = Path(args.md_out or default_md)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)

    reg_json = mode_impl.export_registry_json()
    json_path.write_text(
        json.dumps(reg_json, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md_content = mode_impl.export_registry_markdown()
    if not md_content.endswith("\n"):
        md_content += "\n"
    md_path.write_text(md_content, encoding="utf-8")
    count = reg_json.get("total_commands", len(reg_json.get("commands", [])))
    print(f"Dokumentation aktualisiert ({mode}): {json_path} und {md_path} ({count} Befehle)")
    return 0


def _cmd_modes(_args: argparse.Namespace) -> int:
    for mode in SUPPORTED_MODES:
        state = "AKTIV" if mode.implemented else "GEPLANT"
        print(f"- {mode.name:10s} ({mode.id:10s}) [{state}] — {mode.description}")
    return 0


def _cmd_studio(args: argparse.Namespace) -> int:
    import uvicorn
    from qodely_cheap.studio import create_app

    app = create_app(export_dir=Path(args.export_dir))
    print(f"Starte Qodely Studio auf http://{args.host}:{args.port} (Export-Ordner: {args.export_dir})")
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from qodely_cheap.mcp import build_mcp_client_config, serve_mcp_stdio

    if args.print_config:
        cfg = build_mcp_client_config(export_dir=args.export_dir)
        print(json.dumps(cfg["client_config"], indent=2, ensure_ascii=False))
        return 0
    return serve_mcp_stdio(export_dir=Path(args.export_dir))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qodely-cheap",
        description="Qodely-Cheap CLI — Deterministischer Python/JS/Java-Transpiler, Sandboxen, AI Mode, MCP & Qodely Studio",
    )
    parser.add_argument("--version", action="version", version=f"qodely-cheap {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Prüft eine .qc-Datei (Lexer, Parser, Validator)")
    p_val.add_argument("file", help="Pfad zur .qc-Datei oder '-' für stdin")
    p_val.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_val.set_defaults(func=_cmd_validate)

    p_tr = sub.add_parser("transpile", help="Übersetzt eine .qc-Datei deterministisch in Python, JavaScript oder Java")
    p_tr.add_argument("file", help="Pfad zur .qc-Datei oder '-' für stdin")
    p_tr.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_tr.add_argument("-o", "--output", help="Optionaler Zielpfad für .py/.js/.java-Export")
    p_tr.add_argument("--overwrite", action="store_true", help="Bestehende Zieldatei überschreiben")
    p_tr.set_defaults(func=_cmd_transpile)

    p_exp = sub.add_parser("export", help="Übersetzt und exportiert sicher als UTF-8 .py/.js/.java-Datei")
    p_exp.add_argument("file", help="Pfad zur .qc-Datei")
    p_exp.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_exp.add_argument("-o", "--output", required=True, help="Zielpfad der Ausgabedatei")
    p_exp.add_argument("--overwrite", action="store_true", help="Bestehende Zieldatei überschreiben")
    p_exp.set_defaults(func=_cmd_export)

    p_run = sub.add_parser("run", help="Übersetzt und führt Python-, JavaScript- oder Java-Code isoliert in der Sandbox aus")
    p_run.add_argument("file", help="Pfad zur .qc-Datei oder '-' für stdin")
    p_run.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_run.add_argument("--timeout", type=float, default=None, help="Timeout in Sekunden (Standard: 2.0 Py / 3.0 JS / 6.0 Java)")
    p_run.add_argument("--allow-file-ops", action="store_true", help="Datei-Ops innerhalb Sandbox-Temp erlauben")
    p_run.set_defaults(func=_cmd_run)

    p_ai = sub.add_parser("ai", help="AI Mode: Aufgabenbeschreibung -> Qodely-Cheap -> Python/JS/Java")
    p_ai.add_argument("prompt", help="Natürliche Aufgabenbeschreibung")
    p_ai.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_ai.add_argument(
        "--provider",
        choices=["mock", "ollama", "groq", "freellm", "openrouter", "gemini", "deepseek", "mistral", "api"],
        default=None,
    )
    p_ai.add_argument("--model", default=None)
    p_ai.add_argument("--base-url", default=None)
    p_ai.add_argument("--timeout", type=float, default=30.0)
    p_ai.add_argument("-o", "--output", help="Optionaler Zielpfad für Export")
    p_ai.add_argument("--overwrite", action="store_true")
    p_ai.set_defaults(func=_cmd_ai)

    p_docs = sub.add_parser("docs", help="Erzeugt JSON- & Markdown-Befehlsdoku aus der Registry")
    p_docs.add_argument("--mode", choices=["python", "javascript", "java"], default="python")
    p_docs.add_argument("--json-out", default=None, help="Zielpfad für JSON-Registry (Standard: je nach --mode)")
    p_docs.add_argument("--md-out", default=None, help="Zielpfad für Markdown-Referenz (Standard: je nach --mode)")
    p_docs.set_defaults(func=_cmd_docs)

    p_modes = sub.add_parser("modes", help="Zeigt alle Sprachmodi und deren Status")
    p_modes.set_defaults(func=_cmd_modes)

    p_studio = sub.add_parser("studio", help="Startet Qodely Studio (lokale Web-IDE)")
    p_studio.add_argument("--host", default="127.0.0.1")
    p_studio.add_argument("--port", type=int, default=8000)
    p_studio.add_argument("--export-dir", default="exports")
    p_studio.set_defaults(func=_cmd_studio)

    p_mcp = sub.add_parser("mcp", help="Startet den Qodely-Cheap MCP-Server (Model Context Protocol via stdio)")
    p_mcp.add_argument("--export-dir", default="exports", help="Export-Verzeichnis für qodely_export_code")
    p_mcp.add_argument("--print-config", action="store_true", help="Gibt kopierfertige MCP-Client-Konfiguration (JSON) aus")
    p_mcp.set_defaults(func=_cmd_mcp)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except FileNotFoundError as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
