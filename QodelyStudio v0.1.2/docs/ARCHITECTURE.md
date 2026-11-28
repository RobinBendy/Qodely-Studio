# Qodely-Cheap — Systemarchitektur (`ARCHITECTURE.md`)

> **Version:** 0.1.0-phase1  
> **Status:** Zielarchitektur Phase 1 (`[VORSCHLAG]` für Implementierungsdetails — offen für Entwicklerbestätigung)  
> **Verantwortlich:** Chief Orchestrator

---

## 1. Vorhandene Systemumgebung (Ist-Analyse)

Ermittelt am aktuellen Arbeitsverzeichnis `/home/antigravity`:
- **Vorhandene Projektdateien:** Keine Code-Dateien; bislang existiert ausschließlich die zentrale Wissensbasis unter `/home/antigravity/docs/` (6 Markdown-Dokumente) sowie der registrierte Antigravity-Skill `qodely-cheap-development-orchestrator`.
- **Verfügbare Laufzeiten & Pakete:**
  - `Python 3.12.16`
  - `pytest 9.2.0`
  - `FastAPI`, `Uvicorn`, `Pydantic` (vorinstalliert)
  - `Node.js v22.23.5` / `npm 12.2.2`
  - Python-Standardbibliothek (`ast`, `urllib.request`, `subprocess`, `json`, `pathlib`) — ermöglicht geringe externe Abhängigkeiten.

---

## 2. Architekturprinzipien (Bestätigt)

1. **Modulare Trennung nach Zielmodus:** Jede Zielsprache liegt in einem eigenen Modus-Paket (`modes/python/`). Spätere Modi (`csharp`, `cpp`, `javascript`) lassen sich ohne Umbau des Kerns ergänzen — aktuell wird **ausschließlich `python`** implementiert.
2. **Single Source of Truth (Command Registry):** Alle Befehlsdefinitionen (ID, Klasse, Name, Beschreibung, Parametersignatur, Typen, Pflicht/Optional, Übersetzungsregel, Fehlerbedingungen, Beispiele) werden zentral strukturiert gepflegt; daraus werden Validator-Regeln, menschliche Dokumentation und die maschinenlesbare JSON-Dokumentation für AI Mode & Qodely Studio abgeleitet.
3. **Deterministische Übersetzungspipeline (kein QIR):**
   `Qodely-Cheap Quelltext -> Lexer -> Parser -> AST (Python-Modus) -> Validator -> Python-Transpiler -> File Exporter`
4. **Identische Pipeline für Human Mode & AI Mode:**
   `Aufgabenbeschreibung -> AI Provider (Mock / Ollama / API) -> Qodely-Cheap Quelltext -> [identische Pipeline]`
5. **Defense in Depth:** Syntaxprüfung ≠ Sicherheit. Isolierte Sandbox-Ausführung für Tests und optionale Ausführungsvorschau; API-Keys nur über Umgebungsvariablen / sichere lokale Konfiguration (niemals im Code).

---

## 3. Vorgeschlagene Projektstruktur `[VORSCHLAG]`

Implementierungssprache Kern + Backend: **Python 3.12** (einheitlich mit Zielsprache Python, nativer `ast`/`compile`-Validierung und `pytest`), Qodely Studio als lokale **FastAPI + Vanilla HTML/CSS/JS Web-App** (minimalistische Abhängigkeiten, responsiv, im Browser nutzbar):

```text
qodely_cheap/
├── pyproject.toml                  # Projekt- & pytest-Konfiguration
├── README.md                       # Einstieg, Installation, Startanleitung
├── docs/                           # Projektwissensbasis & generierte/manuelle Doku
│   ├── PROJECT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── DEVELOPMENT_STATUS.md
│   ├── DECISIONS.md
│   ├── OPEN_QUESTIONS.md
│   ├── AGENT_GUIDELINES.md
│   ├── SYNTAX_SPEC.md              # Verbindliche Syntax (ab Phase 2)
│   ├── COMMAND_REFERENCE.md        # Vollständiges Befehlsverzeichnis (generiert aus Registry)
│   ├── commands_python.json        # Maschinenlesbares Register für AI Mode & Studio
│   ├── USER_GUIDE.md
│   ├── DEVELOPER_GUIDE.md
│   ├── AI_MODE_GUIDE.md
│   ├── ERRORS_AND_VALIDATION.md
│   └── CHANGELOG.md
├── src/
│   └── qodely_cheap/
│       ├── __init__.py
│       ├── cli.py                  # CLI für Übersetzen, Prüfen, Export, Studio-Start
│       ├── common/
│       │   ├── diagnostics.py      # Diagnostic (Zeile, Spalte, Code, Schweregrad, Hinweis)
│       │   ├── exporter.py         # Sicherer UTF-8 .py-Exporter (Überschreibschutz)
│       │   └── mode_interface.py   # Abstrakte Schnittstelle für zukünftige Sprachmodi
│       ├── modes/
│       │   └── python/
│       │       ├── registry.py     # Command Registry (Klassen N, A–M) + JSON/MD-Generator
│       │       ├── tokens.py       # Token-Typen & SourceSpan
│       │       ├── lexer.py        # Saubere Tokenisierung (kein Regex-Replace)
│       │       ├── ast_nodes.py    # Strukturierter Syntaxbaum
│       │       ├── parser.py       # Rekursiver Parser inkl. Verschachtelung & Blöcke
│       │       ├── validator.py    # Semantik-, Typ-, Parameter- & Block-Prüfung
│       │       ├── transpiler.py   # Deterministischer Python-Codegenerator
│       │       └── pipeline.py     # End-to-End Fassade (parse -> validate -> transpile)
│       ├── security/
│       │   ├── sandbox.py          # Isolierte Python-Ausführung (Subprozess, Limits, Restricted Env)
│       │   └── policy.py           # Pfad-, Import- und Sicherheitsprüfungen
│       ├── ai_mode/
│       │   ├── context_builder.py  # Baut KI-Prompt aus JSON-Registry, Syntaxregeln & Beispielen
│       │   ├── providers.py        # MockProvider, OllamaProvider, OpenAICompatibleAPIProvider
│       │   ├── service.py          # AI Mode Ablauf + strenge Validator-Schranke
│       │   └── config.py           # Sichere Konfiguration via Env/User-Config (keine Keys im Code)
│       └── studio/
│           ├── server.py           # FastAPI-Backend (Transpile, Validate, Export, Docs, AI Mode)
│           └── static/             # Vanilla HTML/CSS/JS Frontend (Editor, Highlighting, Autocomplete, Docs)
└── tests/                          # pytest Testsuite (Unit, AST, Compile, Sandbox, Export, AI, Studio)
```

---

## 4. Gemeinsame Schnittstellen & Datenstrukturen `[VORSCHLAG]`

- `Diagnostic(code: str, severity: Literal["error", "warning"], message: str, line: int, column: int, length: int = 1, hint: str | None = None)`
- `CommandDefinition(id: str, command_class: str, number: int, name: str, description: str, parameters: list[ParameterSpec], return_type: str, is_block: bool, error_conditions: list[str], examples: list[CommandExample], status: Literal["implemented", "planned"])`
- `PipelineResult(ok: bool, source: str, python_code: str | None, diagnostics: list[Diagnostic], ast_valid: bool)`
- `ExportResult(ok: bool, path: Path | None, error: str | None)`
- `AIGenerationResult(ok: bool, qodely_code: str | None, pipeline_result: PipelineResult | None, provider: str, diagnostics: list[Diagnostic])`

---

## 5. Dateizuständigkeiten (Kollisionsschutz für Subagents)

- `docs/PROJECT_SPEC.md`, `docs/DECISIONS.md`, `docs/DEVELOPMENT_STATUS.md`, `docs/OPEN_QUESTIONS.md`: Chief Orchestrator
- `src/qodely_cheap/modes/python/` & `src/qodely_cheap/common/`: `qc-compiler-engineer` (Review: `qc-python-specialist`)
- `src/qodely_cheap/security/`: `qc-security-engineer`
- `src/qodely_cheap/ai_mode/`: `qc-ai-engineer` (Security-Review: `qc-security-engineer`)
- `src/qodely_cheap/studio/`: `qc-ui-ux-engineer` (+ `web-app-development` Skill)
- `tests/`: `qc-qa-engineer`
- `README.md`, `docs/*GUIDE*.md`, `docs/SYNTAX_SPEC.md`, `docs/CHANGELOG.md`: `qc-doc-engineer`
