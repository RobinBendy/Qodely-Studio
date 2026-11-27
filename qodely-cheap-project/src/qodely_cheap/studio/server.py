"""FastAPI-Backend für Qodely Studio (Human Mode, AI Mode, Doku, Sandbox, Export)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import sys

from qodely_cheap import __version__
from qodely_cheap.common.exporter import export_python_file
from qodely_cheap.common.mode_interface import SUPPORTED_MODES
from qodely_cheap.modes.python.pipeline import transpile_python, validate_python
from qodely_cheap.modes.python.registry import DEFAULT_REGISTRY
from qodely_cheap.security.sandbox import run_python_sandboxed


def _resolve_static_dir() -> Path:
    """Ermittelt das statische Frontend-Verzeichnis für Source- und PyInstaller-.exe-Betrieb."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        bundled = Path(meipass) / "qodely_cheap" / "studio" / "static"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent / "static"


def _resolve_default_export_dir() -> Path:
    """Ermittelt das Standard-Exportverzeichnis (neben der .exe im Frozen-Modus)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "exports"
    return Path("exports")


_LEGAL_DOC_SPECS: tuple[dict[str, str], ...] = (
    {
        "id": "license",
        "title": "Proprietary License",
        "title_de": "Proprietäre Lizenz",
        "filename": "LICENSE",
        "repo_rel": "LICENSE",
        "frozen_rel": "legal/LICENSE",
    },
    {
        "id": "eula",
        "title": "EULA",
        "title_de": "EULA (Nutzungsvertrag)",
        "filename": "docs/policies/EULA.md",
        "repo_rel": "docs/policies/EULA.md",
        "frozen_rel": "legal/policies/EULA.md",
    },
    {
        "id": "privacy",
        "title": "Privacy Policy",
        "title_de": "Datenschutz (DSGVO/CCPA)",
        "filename": "docs/policies/PRIVACY_POLICY.md",
        "repo_rel": "docs/policies/PRIVACY_POLICY.md",
        "frozen_rel": "legal/policies/PRIVACY_POLICY.md",
    },
    {
        "id": "ai_security",
        "title": "AI & Security",
        "title_de": "KI & Sicherheit",
        "filename": "docs/policies/AI_AND_SECURITY_POLICY.md",
        "repo_rel": "docs/policies/AI_AND_SECURITY_POLICY.md",
        "frozen_rel": "legal/policies/AI_AND_SECURITY_POLICY.md",
    },
    {
        "id": "nda",
        "title": "NDA & Contributor IP",
        "title_de": "NDA & Urheberrecht",
        "filename": "docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
        "repo_rel": "docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
        "frozen_rel": "legal/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
    },
    {
        "id": "third_party",
        "title": "Third-Party Notices",
        "title_de": "Drittanbieter-Lizenzen",
        "filename": "THIRD_PARTY_NOTICES.md",
        "repo_rel": "THIRD_PARTY_NOTICES.md",
        "frozen_rel": "legal/THIRD_PARTY_NOTICES.md",
    },
)


def _load_legal_documents() -> list[dict[str, str]]:
    """Lädt Lizenz- und Richtliniendokumente aus dem Repo oder dem Frozen-PyInstaller-Bundle."""
    project_root = Path(__file__).resolve().parents[3]
    meipass = getattr(sys, "_MEIPASS", None)
    docs: list[dict[str, str]] = []
    for spec in _LEGAL_DOC_SPECS:
        candidates: list[Path] = []
        if getattr(sys, "frozen", False) and meipass:
            candidates.append(Path(meipass) / spec["frozen_rel"])
            candidates.append(Path(sys.executable).resolve().parent / spec["repo_rel"])
        candidates.append(project_root / spec["repo_rel"])
        candidates.append(Path.cwd() / spec["repo_rel"])

        content = ""
        for path in candidates:
            if path.is_file():
                try:
                    content = path.read_text(encoding="utf-8")
                    break
                except OSError:
                    continue
        docs.append(
            {
                "id": spec["id"],
                "title": spec["title"],
                "title_de": spec["title_de"],
                "filename": spec["filename"],
                "content": content or f"{spec['filename']} not found.",
            }
        )
    return docs


_STATIC_DIR = _resolve_static_dir()
_DEFAULT_EXPORT_DIR = _resolve_default_export_dir()
_ALLOWED_PROVIDERS = (
    "mock",
    "ollama",
    "groq",
    "freellm",
    "openrouter",
    "gemini",
    "deepseek",
    "mistral",
    "api",
)


# =============================================================================
# Beispielprogramme (alle deterministisch validiert)
# =============================================================================

STUDIO_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "hallo_welt",
        "title": "Hallo Welt (v0.1.1 Kompakt)",
        "category": "Einstieg",
        "description": "Kompakte Zuweisung (B1) und direkte {expr}-Interpolation in N\"...\".",
        "source": (
            "# Kompaktes Begrüßungsprogramm (v0.1.1)\n"
            'B1(name, N"Qodely Studio")\n'
            'F1(N"Hallo, {name}!")\n'
            'F1(N"Deterministische Übersetzung nach Python funktioniert.")\n'
        ),
    },
    {
        "id": "addition_bedingungen",
        "title": "Addition & Bedingungen",
        "category": "Grundlagen",
        "description": "Kompakte Infix-Operatoren (+, >, ==), if/elif/else (C1–C3) und Ternary (C4).",
        "source": (
            "# Variablen, Infix-Arithmetik und Verzweigungen\n"
            "B1(a, 14); B1(b, 28); B1(summe, a + b)\n"
            'F1(N"{a} + {b} = {summe}")\n'
            'C1(summe > 50){ F1(N"Größer als 50") } C2(summe == 42){ F1(N"Exakt 42!") } C3{ F1(N"Kleiner als 50") }\n'
            'B1(status, C4(summe >= 0, N"positiv", N"negativ"))\n'
            'F1(N"Status: {status}")\n'
        ),
    },
    {
        "id": "schleifen_listen",
        "title": "Schleifen & Listen",
        "category": "Datenstrukturen",
        "description": "Listen (G1, G9, G13), List Comprehension (G18), sum (K16) und for-Schleife (D1, D3).",
        "source": (
            "# Listen, List Comprehension und for-Schleife (kompakt)\n"
            "B1(zahlen, G1(4, 1, 9, 2, 7))\n"
            "G9(zahlen, 5)\n"
            'F1(N"Sortiert:", G13(zahlen))\n'
            "B1(quadrate, G18(x, D3(1, 6), x * x))\n"
            'F1(N"Quadrate 1..5: {quadrate} | Summe: {K16(quadrate)}")\n'
            'D1(i, D3(1, 4)){ F1(N"Schritt {i}") }\n'
        ),
    },
    {
        "id": "funktionen_mathe",
        "title": "Funktionen & Mathematik",
        "category": "Funktionen",
        "description": "Funktionsdefinition (E1–E2), direkter Aufruf, Potenz (**), Auto-Import math (K11) und Runden (K10).",
        "source": (
            "# Hypotenuse mit automatischem math-Import\n"
            "E1(hypotenuse, a, b){ E2(K10(K11(a ** 2 + b ** 2), 2)) }\n"
            'F1(N"Hypotenuse (3, 4) = {hypotenuse(3, 4)}")\n'
            'F1(N"Hypotenuse (5, 12) = {hypotenuse(5, 12)}")\n'
        ),
    },
    {
        "id": "klassen_fehlerbehandlung",
        "title": "Klassen & Fehlerbehandlung (Kompakt)",
        "category": "OOP & Exceptions",
        "description": "Auto-Konstruktor (M1), Auto-self (E1), Punkt-Notation, Interpolation und try/except/finally — kürzer als Python!",
        "source": (
            "# Objektorientierung + try/except/finally (v0.1.1 — ~29% kürzer als Python!)\n"
            "M1(Konto, inhaber, stand){\n"
            "  E1(abheben, betrag){\n"
            '    C1(betrag > self.stand){ I5(ValueError, N"Guthaben reicht nicht aus") }\n'
            "    B3(self.stand, betrag); E2(self.stand)\n"
            "  }\n"
            "}\n"
            'B1(konto, Konto(N"Ada", 100))\n'
            'F1(N"Neuer Stand: {konto.abheben(35)} EUR")\n'
            'I1{ konto.abheben(200) } I2(ValueError, err){ F1(N"Abgefangen:", err) } I3{ F1(N"Endstand für {konto.inhaber}: {konto.stand} EUR") }\n'
        ),
    },
)

STUDIO_JS_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "js_hallo_welt",
        "title": "Hallo Welt (JavaScript)",
        "category": "Einstieg",
        "description": "Konstante (B2), Template-Literal-Interpolation und console.log (F1).",
        "source": (
            "# Kompaktes JavaScript-Begrüßungsprogramm (v0.1.1-js)\n"
            'B2(name, N"Qodely Studio")\n'
            'F1(N"Hallo, {name}!")\n'
            'F1(N"Deterministische Übersetzung nach ES2022+ JavaScript.")\n'
        ),
    },
    {
        "id": "js_konto_oop",
        "title": "Konto-Klasse & Fehlerbehandlung (JS)",
        "category": "OOP & Exceptions",
        "description": "ES2022-Klasse mit Auto-constructor (M1), Template Literals und try/catch (I1–I4).",
        "source": (
            "# ES2022-Klasse + try/catch (kürzer als reines JS!)\n"
            "M1(Konto, inhaber, stand){\n"
            "  E1(abheben, betrag){\n"
            '    C1(betrag > this.stand){ I4(N"Guthaben reicht nicht aus") }\n'
            "    B4(this.stand, betrag); E2(this.stand)\n"
            "  }\n"
            "}\n"
            'B2(k, M2(Konto, N"Ada", 100))\n'
            'F1(N"Neuer Stand: {k.abheben(35)} EUR")\n'
            'I1{ k.abheben(200) } I2(err){ F1(N"Abgefangen:", err.message) }\n'
        ),
    },
    {
        "id": "js_arrays_arrow",
        "title": "Arrays, Map & Filter (JS)",
        "category": "Datenstrukturen",
        "description": "Arrays (G1), Arrow Functions (E4), map/filter (G9, G10) und JSON (A4).",
        "source": (
            "# Arrays, Arrow-Funktionen und funktionale Transformationen\n"
            "B2(werte, G1(1, 2, 3, 4, 5, 6))\n"
            "B2(gerade, G10(werte, E4(x, x % 2 == 0)))\n"
            "B2(quadrate, G9(gerade, E4(x, x * x)))\n"
            'F1(N"Quadrate gerader Zahlen: {A4(quadrate)}")\n'
        ),
    },
)


STUDIO_JAVA_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "java_hallo_welt",
        "title": "Hello World (Java)",
        "category": "Einstieg",
        "description": "Konstante (B2), String-Interpolation und System.out.println (F1) in deterministischem Java 17/21.",
        "source": (
            "# Kompaktes Java-Begrüßungsprogramm (v0.1.1-java)\n"
            'B2(name, N"Qodely Studio")\n'
            'F1(N"Hallo, {name}!")\n'
            'F1(N"Deterministische Übersetzung nach Java 17/21.")\n'
        ),
    },
    {
        "id": "java_konto_oop",
        "title": "Account Class & Try/Catch (Java)",
        "category": "OOP & Exceptions",
        "description": "Java-Klasse mit Auto-Konstruktor (M1), Typ-Inferenz, self -> this und try/catch/finally (I1–I4).",
        "source": (
            "# Java-Klasse mit Auto-Konstruktor + try/catch/finally\n"
            "M1(Account, owner, balance){\n"
            "  E1(deposit, amount){\n"
            "    B4(self.balance, amount)\n"
            "  }\n"
            "  E1(summary){\n"
            '    E2(N"{self.owner}: {self.balance} EUR")\n'
            "  }\n"
            "}\n"
            'B1(acc, M2(Account, N"Ada", 100))\n'
            "acc.deposit(50)\n"
            "F1(acc.summary())\n"
            'I1{ I4(N"Limit exceeded") } I2(err){ F1(N"Caught: {err.getMessage()}") } I3{ F1(N"Done.") }\n'
        ),
    },
    {
        "id": "java_lists_streams",
        "title": "ArrayList, Streams & Math (Java)",
        "category": "Datenstrukturen",
        "description": "ArrayList (G1), Stream Filter/Map (G11, G12), Schleife (D1) und Math.sqrt (K5).",
        "source": (
            "# ArrayList, Streams und Math in kompaktem Qodely-Cheap\n"
            "B1(nums, G1(1, 2, 3, 4, 5, 6))\n"
            "B1(evens, G12(nums, E4(x, x % 2 == 0)))\n"
            "B1(squares, G11(evens, E4(x, x * x)))\n"
            'F1(N"Even squares: {squares}")\n'
            'F1(N"sqrt(81) = {K5(81)}")\n'
            'D1(i, 1, 4){ F1(N"Step {i}") }\n'
        ),
    },
)


# =============================================================================
# Request-Modelle (Pydantic)
# =============================================================================


class SourceRequest(BaseModel):
    """Anfrage für Transpile- oder Validierungs-Endpunkte."""

    source: str = ""
    mode: str = "python"


class RunRequest(BaseModel):
    """Anfrage für isolierte Sandbox-Ausführung."""

    source: str = ""
    stdin: str = ""
    allow_file_ops: bool = False
    mode: str = "python"


class ExportRequest(BaseModel):
    """Anfrage für den sicheren .py-, .js- oder .java-Dateiexport."""

    source: str = ""
    filename: str = Field(..., min_length=1)
    overwrite: bool = False
    mode: str = "python"


class AIConfigUpdateRequest(BaseModel):
    """Aktualisierung der KI-Konfiguration inkl. optionaler lokaler API-Key-Speicherung."""

    provider: str | None = None
    model: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    api_key: str | None = None
    clear_saved_api_key: bool = False


class AITestRequest(BaseModel):
    """Optionale Sitzungs-API-Key-Übergabe für Verbindungstests."""

    api_key_override: str | None = None


class AIGenerateRequest(BaseModel):
    """Aufgabenbeschreibung für den AI Mode (mit Multi-Mode, Editor-Kontext, Chat-ID & Gedächtnis)."""

    prompt: str = Field(..., min_length=1)
    mode: str = "python"
    current_code: str | None = None
    use_memory: bool = True
    chat_id: str | None = None
    api_key_override: str | None = None


class MemoryStateRequest(BaseModel):
    """Aktualisierung von Studio-Einstellungen und/oder aktuellem .qc-Entwurf."""

    preferences: dict[str, Any] | None = None
    workspace_draft: dict[str, Any] | None = None


class MemoryHistoryRequest(BaseModel):
    """Neuer Eintrag im persistenten Code-Verlauf."""

    title: str = "Untitled Draft"
    mode: str = "python"
    source: str = Field(..., min_length=1)
    output_code: str = ""
    origin: str = "human"


class ChatCreateRequest(BaseModel):
    """Erstellt eine neue Chat-/Arbeits-Session im Verlauf (auch leer erlaubt)."""

    title: str = "New Chat"
    mode: str = "python"
    source: str = ""
    output_code: str = ""
    origin: str = "human"


class ChatSaveRequest(BaseModel):
    """Auto-Save-Aktualisierung für eine bestehende oder neue Chat-Session."""

    title: str | None = None
    mode: str | None = None
    source: str | None = None
    output_code: str | None = None
    origin: str | None = None
    messages: list[dict[str, Any]] | None = None
    select: bool = True


# =============================================================================
# Hilfsfunktionen
# =============================================================================


def _ensure_python_mode(mode: str) -> None:
    """Prüft den gewählten Sprachmodus und lehnt nicht implementierte / nicht unterstützte Modi mit HTTP 400 ab."""
    normalized = mode.strip().lower()
    if normalized != "python":
        by_id = {m.id: m for m in SUPPORTED_MODES}
        info = by_id.get(normalized)
        label = info.name if info is not None else mode
        if info is not None and info.implemented:
            detail = (
                f"Modus {label} unterstützt diese Aktion (isolierte Python-Sandbox) derzeit nicht. "
                "Die Sandbox ist exklusiv für Python ('python') verfügbar."
            )
        else:
            detail = (
                f"Modus {label} ist noch nicht implementiert. "
                "Aktuell unterstützt Qodely-Cheap Python ('python'), JavaScript ('javascript') und Java ('java')."
            )
        raise HTTPException(status_code=400, detail=detail)


def _load_ai_mode_classes() -> tuple[Any, Any]:
    """Importiert AIConfig und AIModeService aus qodely_cheap.ai_mode."""
    try:
        from qodely_cheap.ai_mode import AIConfig, AIModeService
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI-Mode-Modul (qodely_cheap.ai_mode) ist derzeit nicht verfügbar.",
        ) from exc
    return AIConfig, AIModeService


def _get_or_init_ai_service(fastapi_app: FastAPI) -> Any:
    """Initialisiert oder liefert die App-gebundene AIModeService-Instanz."""
    service = getattr(fastapi_app.state, "ai_service", None)
    if service is None:
        ai_config_cls, ai_service_cls = _load_ai_mode_classes()
        saved_cfg = fastapi_app.state.memory_store.get_ai_config()
        if saved_cfg:
            try:
                cfg = ai_config_cls(**saved_cfg)
            except ValueError:
                cfg = ai_config_cls()
        else:
            cfg = ai_config_cls()
        service = ai_service_cls(config=cfg)
        fastapi_app.state.ai_service = service
    return service


def _public_ai_config(fastapi_app: FastAPI, ai_service: Any) -> dict[str, Any]:
    """Erweitert `to_public_dict()` um den Status lokal gespeicherter API-Keys (niemals Klartext!)."""
    pub = ai_service.config.to_public_dict()
    creds = fastapi_app.state.credentials_store
    provider = str(pub["provider"])
    saved_masked = creds.get_masked_key(provider)
    has_saved = saved_masked is not None
    pub["saved_api_key_configured"] = has_saved
    pub["saved_api_key_masked"] = saved_masked
    pub["api_key_configured"] = bool(pub.get("api_key_configured")) or has_saved
    pub["saved_providers"] = creds.list_configured_providers()
    return pub


# =============================================================================
# FastAPI App Factory
# =============================================================================


def create_app(
    export_dir: Path | None = None,
    memory_path: Path | None = None,
    credentials_path: Path | None = None,
) -> FastAPI:
    """Erstellt und konfiguriert die Qodely-Studio FastAPI-Anwendung."""
    from qodely_cheap.common.memory import (
        LocalCredentialsStore,
        PersistentMemoryStore,
        resolve_default_credentials_path,
        resolve_default_memory_path,
    )

    resolved_export_dir = Path(export_dir) if export_dir is not None else _DEFAULT_EXPORT_DIR
    resolved_memory_path = (
        Path(memory_path)
        if memory_path is not None
        else (resolved_export_dir / ".qodely_memory.json" if export_dir is not None else resolve_default_memory_path())
    )
    resolved_credentials_path = (
        Path(credentials_path)
        if credentials_path is not None
        else (
            resolved_export_dir / ".qodely_credentials.json"
            if export_dir is not None
            else resolve_default_credentials_path(resolved_memory_path)
        )
    )

    fastapi_app = FastAPI(
        title="Qodely Studio",
        description="Deterministic IDE for Qodely-Cheap (Python, JavaScript & Java).",
        version=__version__,
    )
    fastapi_app.state.export_dir = resolved_export_dir
    fastapi_app.state.memory_store = PersistentMemoryStore(path=resolved_memory_path)
    fastapi_app.state.credentials_store = LocalCredentialsStore(path=resolved_credentials_path)
    fastapi_app.state.ai_service = None

    # Falls qodely_cheap.ai_mode bereits bereitsteht, direkt mit gespeicherter Konfig vorinitialisieren
    try:
        _get_or_init_ai_service(fastapi_app)
    except HTTPException:
        fastapi_app.state.ai_service = None

    if _STATIC_DIR.is_dir():
        fastapi_app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @fastapi_app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        """Liefert die Startseite von Qodely Studio aus."""
        index_path = _STATIC_DIR / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="Studio-Frontend nicht gefunden.")
        return FileResponse(index_path, media_type="text/html; charset=utf-8")

    @fastapi_app.get("/api/health")
    def api_health() -> dict[str, str]:
        """Liefert Systemstatus, Version und aktiven Sprachmodus."""
        return {
            "status": "ok",
            "version": __version__,
            "active_mode": "python",
        }

    @fastapi_app.get("/api/modes")
    def api_modes() -> dict[str, Any]:
        """Liefert alle architektonisch definierten Sprachmodi aus SUPPORTED_MODES."""
        return {
            "active_mode": "python",
            "modes": [mode.to_dict() for mode in SUPPORTED_MODES],
        }

    @fastapi_app.get("/api/docs/commands")
    def api_docs_commands(
        q: str | None = Query(default=None, description="Volltextsuche über ID, Name und Beschreibung."),
        command_class: str | None = Query(default=None, description="Filter nach Befehlsklasse (N, A–M)."),
        mode: str = Query(default="python", description="Sprachmodus ('python', 'javascript' oder 'java')."),
    ) -> dict[str, Any]:
        """Liefert das zentrale Befehlsregister (Single Source of Truth) mit optionalen Filtern."""
        normalized_mode = mode.strip().lower()
        if normalized_mode == "javascript":
            from qodely_cheap.modes.javascript import DEFAULT_JS_REGISTRY

            payload = DEFAULT_JS_REGISTRY.to_json_dict()
        elif normalized_mode == "java":
            from qodely_cheap.modes.java import DEFAULT_JAVA_REGISTRY

            payload = DEFAULT_JAVA_REGISTRY.to_json_dict()
        elif normalized_mode == "python":
            payload = DEFAULT_REGISTRY.to_json_dict()
        else:
            _ensure_python_mode(mode)
            payload = DEFAULT_REGISTRY.to_json_dict()

        commands: list[dict[str, Any]] = list(payload["commands"])

        if command_class is not None:
            cls_filter = command_class.strip().upper()
            if cls_filter and cls_filter != "ALL":
                commands = [
                    cmd
                    for cmd in commands
                    if cmd.get("command_class", cmd.get("class")) == cls_filter
                ]

        if q is not None:
            needle = q.strip().lower()
            if needle:
                commands = [
                    cmd
                    for cmd in commands
                    if needle in str(cmd.get("id", "")).lower()
                    or needle in str(cmd.get("name", "")).lower()
                    or needle in str(cmd.get("description", cmd.get("summary", ""))).lower()
                    or needle in str(cmd.get("signature", "")).lower()
                    or needle in str(
                        cmd.get("python_template", cmd.get("js_template", cmd.get("java_output", "")))
                    ).lower()
                ]

        payload["commands"] = commands
        payload["filtered_commands"] = len(commands)
        return payload

    @fastapi_app.get("/api/examples")
    def api_examples(
        mode: str = Query(default="python", description="Sprachmodus ('python', 'javascript' oder 'java')."),
    ) -> dict[str, Any]:
        """Liefert vorgefertigte, gültige Qodely-Cheap-Beispielprogramme."""
        normalized = mode.strip().lower()
        if normalized == "javascript":
            return {
                "mode": "javascript",
                "examples": [dict(example) for example in STUDIO_JS_EXAMPLES],
            }
        if normalized == "java":
            return {
                "mode": "java",
                "examples": [dict(example) for example in STUDIO_JAVA_EXAMPLES],
            }
        _ensure_python_mode(mode)
        return {
            "mode": "python",
            "examples": [dict(example) for example in STUDIO_EXAMPLES],
        }

    @fastapi_app.post("/api/transpile")
    def api_transpile(payload: SourceRequest) -> dict[str, Any]:
        """Übersetzt Qodely-Cheap-Quellcode deterministisch in Python, JavaScript oder Java."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.modes.javascript import transpile_javascript

            return transpile_javascript(payload.source).to_dict()
        if normalized == "java":
            from qodely_cheap.modes.java import transpile_java

            return transpile_java(payload.source).to_dict()
        _ensure_python_mode(payload.mode)
        return transpile_python(payload.source).to_dict()

    @fastapi_app.post("/api/validate")
    def api_validate(payload: SourceRequest) -> dict[str, Any]:
        """Prüft Qodely-Cheap-Quellcode (Lexer, Parser, Validator) für Python, JavaScript oder Java."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.modes.javascript import validate_javascript

            return validate_javascript(payload.source).to_dict()
        if normalized == "java":
            from qodely_cheap.modes.java import validate_java

            return validate_java(payload.source).to_dict()
        _ensure_python_mode(payload.mode)
        return validate_python(payload.source).to_dict()

    @fastapi_app.post("/api/run")
    def api_run(payload: RunRequest) -> dict[str, Any]:
        """Transpiliert Qodely-Cheap-Code und führt gültigen Python-Code isoliert in der Sandbox aus."""
        _ensure_python_mode(payload.mode)
        transpile_result = transpile_python(payload.source)
        if not transpile_result.ok or transpile_result.python_code is None:
            return {
                "ok": False,
                "transpile": transpile_result.to_dict(),
                "sandbox": None,
            }

        sandbox_result = run_python_sandboxed(
            transpile_result.python_code,
            stdin_data=payload.stdin,
            allow_file_ops=payload.allow_file_ops,
        )
        return {
            "ok": sandbox_result.ok,
            "transpile": transpile_result.to_dict(),
            "sandbox": sandbox_result.to_dict(),
        }

    @fastapi_app.post("/api/export")
    def api_export(payload: ExportRequest) -> dict[str, Any]:
        """Transpiliert Qodely-Cheap-Code und exportiert sicher als .py-, .js- oder .java-Datei."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.common.exporter import export_js_file
            from qodely_cheap.modes.javascript import transpile_javascript

            transpile_result = transpile_javascript(payload.source)
            if not transpile_result.ok or transpile_result.js_code is None:
                return {
                    "ok": False,
                    "transpile": transpile_result.to_dict(),
                    "export": {
                        "ok": False,
                        "path": None,
                        "bytes_written": 0,
                        "error": "Export abgebrochen: Qodely-Cheap-Quellcode enthält Fehler.",
                    },
                }
            export_result = export_js_file(
                transpile_result.js_code,
                payload.filename,
                overwrite=payload.overwrite,
                base_dir=fastapi_app.state.export_dir,
            )
            return {
                "ok": export_result.ok,
                "transpile": transpile_result.to_dict(),
                "export": export_result.to_dict(),
            }

        if normalized == "java":
            from qodely_cheap.common.exporter import export_java_file
            from qodely_cheap.modes.java import transpile_java

            transpile_result = transpile_java(payload.source)
            if not transpile_result.ok or transpile_result.java_code is None:
                return {
                    "ok": False,
                    "transpile": transpile_result.to_dict(),
                    "export": {
                        "ok": False,
                        "path": None,
                        "bytes_written": 0,
                        "error": "Export abgebrochen: Qodely-Cheap-Quellcode enthält Fehler.",
                    },
                }
            export_result = export_java_file(
                transpile_result.java_code,
                payload.filename,
                overwrite=payload.overwrite,
                base_dir=fastapi_app.state.export_dir,
            )
            return {
                "ok": export_result.ok,
                "transpile": transpile_result.to_dict(),
                "export": export_result.to_dict(),
            }

        _ensure_python_mode(payload.mode)
        transpile_result = transpile_python(payload.source)
        if not transpile_result.ok or transpile_result.python_code is None:
            return {
                "ok": False,
                "transpile": transpile_result.to_dict(),
                "export": {
                    "ok": False,
                    "path": None,
                    "bytes_written": 0,
                    "error": "Export abgebrochen: Qodely-Cheap-Quellcode enthält Fehler.",
                },
            }

        export_result = export_python_file(
            transpile_result.python_code,
            payload.filename,
            overwrite=payload.overwrite,
            base_dir=fastapi_app.state.export_dir,
        )
        return {
            "ok": export_result.ok,
            "transpile": transpile_result.to_dict(),
            "export": export_result.to_dict(),
        }

    @fastapi_app.get("/api/ai/providers")
    def api_ai_providers() -> dict[str, Any]:
        """Liefert alle unterstützten AI-Provider inkl. Standard-URLs, Modellen & Key-Status."""
        from qodely_cheap.ai_mode import list_provider_presets

        creds = fastapi_app.state.credentials_store
        providers = []
        for preset in list_provider_presets():
            item = dict(preset)
            masked = creds.get_masked_key(str(item["id"]))
            item["has_saved_key"] = masked is not None
            item["saved_key_masked"] = masked
            providers.append(item)
        return {"providers": providers}

    @fastapi_app.get("/api/ai/config")
    def api_ai_get_config() -> dict[str, Any]:
        """Liefert die öffentliche KI-Konfiguration (niemals API-Keys im Klartext)."""
        ai_service = _get_or_init_ai_service(fastapi_app)
        return _public_ai_config(fastapi_app, ai_service)

    @fastapi_app.post("/api/ai/config")
    def api_ai_update_config(payload: AIConfigUpdateRequest) -> dict[str, Any]:
        """Aktualisiert und persistiert die KI-Konfiguration sowie optional den lokalen API-Key."""
        from qodely_cheap.ai_mode import get_provider_preset

        ai_config_cls, _ = _load_ai_mode_classes()
        ai_service = _get_or_init_ai_service(fastapi_app)
        current = ai_service.config

        provider = (payload.provider if payload.provider is not None else current.provider).strip().lower()
        if provider not in _ALLOWED_PROVIDERS:
            raise HTTPException(
                status_code=400,
                detail=f"Unbekannter KI-Provider '{provider}'. Erlaubt sind: {', '.join(_ALLOWED_PROVIDERS)}.",
            )

        switched = provider != current.provider
        preset = get_provider_preset(provider)

        model = (
            payload.model
            if payload.model is not None
            else (str(preset["default_model"]) if switched else current.model)
        )
        base_url = (
            payload.base_url
            if payload.base_url is not None
            else (str(preset["default_base_url"]) if switched else current.base_url)
        )
        api_key_env = (
            payload.api_key_env
            if payload.api_key_env is not None
            else (str(preset["default_api_key_env"]) if switched else current.api_key_env)
        )

        new_config = ai_config_cls(
            provider=provider,
            model=model,
            base_url=base_url,
            api_key_env=api_key_env,
            timeout_seconds=(
                payload.timeout_seconds if payload.timeout_seconds is not None else current.timeout_seconds
            ),
            temperature=payload.temperature if payload.temperature is not None else current.temperature,
        )
        try:
            ai_service.update_config(new_config)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Persistente Speicherung von AI-Config (ohne Key) + lokalem API-Key-Tresor
        fastapi_app.state.memory_store.save_ai_config(ai_service.config.to_public_dict())
        creds = fastapi_app.state.credentials_store
        if payload.clear_saved_api_key:
            creds.delete_key(provider)
        elif payload.api_key is not None and payload.api_key.strip():
            creds.set_key(provider, payload.api_key.strip())

        return _public_ai_config(fastapi_app, ai_service)

    @fastapi_app.post("/api/ai/test")
    def api_ai_test(payload: AITestRequest | None = None) -> dict[str, Any]:
        """Testet die konfigurierte KI-Verbindung (nutzt Override, gespeicherten Key oder Env)."""
        ai_service = _get_or_init_ai_service(fastapi_app)
        key_override = payload.api_key_override if payload is not None else None
        if not (key_override and key_override.strip()):
            key_override = fastapi_app.state.credentials_store.get_key(ai_service.config.provider)
        return ai_service.test_connection(api_key_override=key_override)

    @fastapi_app.post("/api/ai/generate")
    def api_ai_generate(payload: AIGenerateRequest) -> dict[str, Any]:
        """Erzeugt Qodely-Cheap-Code über den AI Mode (Python/JS/Java, mit Memory, Chat-Auto-Save & Auto-Repair)."""
        prompt_text = payload.prompt.strip()
        if not prompt_text:
            raise HTTPException(status_code=400, detail="Die Aufgabenbeschreibung darf nicht leer sein.")
        mode = payload.mode.strip().lower()
        if mode not in ("python", "javascript", "java"):
            _ensure_python_mode(payload.mode)

        ai_service = _get_or_init_ai_service(fastapi_app)
        memory_store = fastapi_app.state.memory_store
        conv_history = None
        if payload.use_memory:
            chat_msgs = (
                memory_store.get_chat_messages(payload.chat_id, limit=6)
                if payload.chat_id
                else []
            )
            conv_history = chat_msgs if chat_msgs else memory_store.get_recent_ai_turns(limit=6)

        effective_key = payload.api_key_override
        if not (effective_key and effective_key.strip()):
            effective_key = fastapi_app.state.credentials_store.get_key(ai_service.config.provider)

        result = ai_service.generate(
            prompt_text,
            mode=mode,
            current_code=payload.current_code,
            conversation_history=conv_history,
            api_key_override=effective_key,
        )
        res_dict = result.to_dict()
        turn = memory_store.append_ai_turn(
            prompt=prompt_text,
            mode=mode,
            provider=result.provider,
            model=result.model,
            qodely_code=result.qodely_code,
            output_code=res_dict.get("output_code"),
            ok=result.ok,
            attempts=getattr(result, "attempts", 1),
            error=result.error,
        )
        res_dict["memory_turn"] = turn
        if payload.chat_id:
            saved_chat = memory_store.save_chat(
                payload.chat_id,
                mode=mode,
                origin="ai",
                append_message=turn,
                select=True,
            )
            res_dict["chat"] = saved_chat
        return res_dict

    # =========================================================================
    # Persistent Memory & Chat-Session Endpunkte (Verlauf, Auto-Save, + New, Delete)
    # =========================================================================

    @fastapi_app.get("/api/memory")
    def api_memory_get() -> dict[str, Any]:
        """Liefert das gesamte persistente Studio-Gedächtnis (ohne Secrets)."""
        return fastapi_app.state.memory_store.get_all()

    @fastapi_app.post("/api/memory/state")
    def api_memory_update_state(payload: MemoryStateRequest) -> dict[str, Any]:
        """Speichert Einstellungen und/oder aktuellen .qc-Entwurf persistent."""
        return fastapi_app.state.memory_store.update_state(
            preferences=payload.preferences,
            workspace_draft=payload.workspace_draft,
        )

    @fastapi_app.post("/api/memory/chats")
    def api_memory_create_chat(payload: ChatCreateRequest | None = None) -> dict[str, Any]:
        """Erstellt eine neue Chat-Session (+ New), wählt sie aus und speichert sie sofort."""
        req = payload if payload is not None else ChatCreateRequest()
        chat = fastapi_app.state.memory_store.create_chat(
            title=req.title,
            mode=req.mode,
            source=req.source,
            output_code=req.output_code,
            origin=req.origin,
        )
        state = fastapi_app.state.memory_store.get_all()
        return {
            "ok": True,
            "chat": chat,
            "active_chat_id": state["preferences"].get("active_chat_id"),
            "history": state["history"],
        }

    @fastapi_app.put("/api/memory/chats/{chat_id}")
    @fastapi_app.post("/api/memory/chats/{chat_id}")
    def api_memory_save_chat(chat_id: str, payload: ChatSaveRequest) -> dict[str, Any]:
        """Auto-Save für eine Chat-Session (Titel, Modus, .QC-Quellcode, Output & AI-Nachrichten)."""
        chat = fastapi_app.state.memory_store.save_chat(
            chat_id,
            title=payload.title,
            mode=payload.mode,
            source=payload.source,
            output_code=payload.output_code,
            origin=payload.origin,
            messages=payload.messages,
            select=payload.select,
        )
        state = fastapi_app.state.memory_store.get_all()
        return {
            "ok": True,
            "chat": chat,
            "active_chat_id": state["preferences"].get("active_chat_id"),
            "history": state["history"],
        }

    @fastapi_app.post("/api/memory/chats/{chat_id}/select")
    def api_memory_select_chat(chat_id: str) -> dict[str, Any]:
        """Markiert einen Chat im Verlauf als aktiv."""
        chat = fastapi_app.state.memory_store.set_active_chat(chat_id)
        if chat is None:
            raise HTTPException(status_code=404, detail=f"Chat '{chat_id}' nicht gefunden.")
        return {"ok": True, "chat": chat, "active_chat_id": chat["id"]}

    @fastapi_app.delete("/api/memory/chats/{chat_id}")
    def api_memory_delete_chat(chat_id: str) -> dict[str, Any]:
        """Löscht eine Chat-Session aus dem Verlauf und liefert die nächste aktive Chat-ID."""
        outcome = fastapi_app.state.memory_store.delete_chat(chat_id)
        return {"ok": True, **outcome}

    @fastapi_app.post("/api/memory/history")
    def api_memory_add_history(payload: MemoryHistoryRequest) -> dict[str, Any]:
        """Speichert einen Code-Snapshot im persistenten Verlauf (Legacy-kompatibel)."""
        try:
            entry = fastapi_app.state.memory_store.add_history_entry(
                title=payload.title,
                mode=payload.mode,
                source=payload.source,
                output_code=payload.output_code,
                origin=payload.origin,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "entry": entry}

    @fastapi_app.delete("/api/memory/history/{entry_id}")
    def api_memory_delete_history_entry(entry_id: str) -> dict[str, Any]:
        """Entfernt einen einzelnen Verlaufseintrag."""
        outcome = fastapi_app.state.memory_store.delete_chat(entry_id)
        return {"ok": True, **outcome}

    @fastapi_app.delete("/api/memory/history")
    def api_memory_clear_history() -> dict[str, Any]:
        """Leert den gesamten persistenten Code-Verlauf."""
        fastapi_app.state.memory_store.clear_history()
        return {"ok": True, "active_chat_id": None, "history": []}

    @fastapi_app.delete("/api/memory/ai")
    def api_memory_clear_ai() -> dict[str, Any]:
        """Löscht das persistente AI-Gesprächsgedächtnis."""
        fastapi_app.state.memory_store.clear_ai_memory()
        return {"ok": True}

    @fastapi_app.get("/api/legal/documents")
    def api_legal_documents() -> dict[str, Any]:
        """Liefert die Closed-Source-Lizenz, Richtlinien (EULA, Datenschutz, AI/Security, NDA) & Drittanbieter-Hinweise."""
        return {
            "license_type": "Closed-Source Proprietary (All Rights Reserved)",
            "documents": _load_legal_documents(),
        }

    return fastapi_app


app = create_app()
