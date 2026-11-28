# Qodely-Cheap — Entwicklerdokumentation (`DEVELOPER_GUIDE.md`)

> **Version:** `0.1.0`  
> **Aktiver Zielmodus:** Python (`python`, Registry `v1.0.0`, 131 Befehle in Klassen `A`–`M` + Literalklasse `N`)  
> **Voraussetzungen:** Python `>=3.11` (getestet mit Python 3.12), `pytest`

Diese Dokumentation beschreibt die Systemarchitektur von Qodely-Cheap, die Single-Source-of-Truth-Registry, das Hinzufügen neuer Befehle oder zukünftiger Sprachmodi (`csharp`, `cpp`, `javascript`) sowie die verbindlichen Test- und Sicherheitsrichtlinien.

---

## 1. Architekturprinzipien (ohne QIR)

Qodely-Cheap verzichtet bewusst auf eine universelle Zwischensprache (kein QIR). Jeder Sprachmodus bildet eine eigenständige, streng deterministische Übersetzungspipeline:

```text
Qodely-Cheap Quelltext (.qc)
  └─▶ Lexer (tokens.py / lexer.py)           # Zeichenbasierte Tokenisierung (LEX001–LEX010)
        └─▶ Parser (parser.py / ast_nodes.py)# Rekursiver Descent-Parser + Error-Recovery (PAR001–PAR010)
              └─▶ Validator (validator.py)   # Registry-gestützte Semantik- & Typprüfung (VAL001–VAL008)
                    └─▶ Transpiler (transpiler.py)  # Deterministischer Python-Generator + ast.parse (TRP001)
                          ├─▶ File Exporter (common/exporter.py)    # Sicherer UTF-8 .py-Export
                          └─▶ Sandbox (security/policy.py & sandbox.py)  # AST-Audit + isolierte Ausführung
```

### Zentrale Leitprinzipien

1. **100 % Determinismus:** Gleicher Qodely-Cheap-Quellcode erzeugt immer zeichenidentischen Python-Code. Die Übersetzungspipeline enthält keinerlei KI-Logik oder Heuristiken.
2. **Identische Pipeline für Human Mode und AI Mode:** Der AI Mode darf niemals direkten Python-Code am Transpiler vorbeischleusen. Rohe KI-Ausgaben werden stets bereinigt, auf Python-Bypässe geprüft (`validate_safe_ai_output`) und durch dieselbe Pipeline (`Lexer → Parser → Validator → Transpiler`) geleitet.
3. **Single Source of Truth (`CommandRegistry`):** Alle 131 Befehle des Python-Modus sind exakt einmal in `src/qodely_cheap/modes/python/registry.py` definiert. Validator, JSON-Register (`docs/commands_python.json`), Markdown-Referenz (`docs/COMMAND_REFERENCE.md`), AI-Kontext und Qodely Studio beziehen ihre Daten ausschließlich aus dieser Registry.
4. **Saubere Modultrennung:** Gemeinsame Bausteine liegen in `common/`, Sprachmodi isoliert unter `modes/<modus>/`, Sicherheit unter `security/`, KI-Anbindung unter `ai_mode/` und die lokale Web-IDE unter `studio/`.

---

## 2. Modulstruktur

```text
src/qodely_cheap/
├── __init__.py                   # Paketversion (__version__ = "0.1.0")
├── cli.py                        # CLI-Einstiegspunkt (qodely-cheap)
├── common/
│   ├── diagnostics.py            # SourceSpan & Diagnostic (code, severity, line, column, length, hint)
│   ├── exporter.py               # export_python_file() mit UTF-8, ast.parse-Check & Überschreibschutz
│   └── mode_interface.py         # LanguageMode-Protokoll, ModeInfo, SUPPORTED_MODES, PipelineResult
├── modes/
│   └── python/
│       ├── registry.py           # CommandRegistry, CommandSpec, ParamSpec, JSON/MD-Export (131 Befehle)
│       ├── tokens.py             # TokenType & Token
│       ├── lexer.py              # Zeichenbasierter Scanner (kein Regex-Replace)
│       ├── ast_nodes.py          # Program, CommandCall, ChainedCommand, Literale, IdentExpr, CommentNode
│       ├── parser.py             # Rekursiver Descent-Parser mit Kettenbildung (C1-C3, I1-I4)
│       ├── validator.py          # Semantischer Validator inkl. Scope-Stack & Kwarg-Prüfung
│       ├── transpiler.py         # Deterministischer Python-Codegenerator inkl. Auto-Imports
│       └── pipeline.py           # PythonMode, transpile_python(), validate_python()
├── security/
│   ├── policy.py                 # audit_python_code(), redact_secrets(), validate_safe_ai_output()
│   └── sandbox.py                # run_python_sandboxed() mit Subprozess, rlimits & Audit-Hook
├── ai_mode/                      # AI Mode (Config, ContextBuilder, Provider: mock/ollama/api, Service)
└── studio/                       # Qodely Studio (FastAPI-Backend + Vanilla HTML/CSS/JS Frontend)
```

---

## 3. Single Source of Truth: `CommandRegistry`

Jeder Befehl im Python-Modus wird als unveränderliche `CommandSpec`-Instanz in `src/qodely_cheap/modes/python/registry.py` registriert:

- **Identität:** `id` (z. B. `"B1"`), `command_class` (`"A"`–`"M"`), `number` (`>= 1`), `name`
- **Semantik:** `role` (`"statement"`, `"expression"`, `"both"`), `params: list[ParamSpec]`
- **Parametertypen (`ParamType`):** `"identifier"`, `"module_name"`, `"text"`, `"number"`, `"bool"`, `"expr"`
- **Strukturregeln:** `requires_block`, `allows_block`, `chain_after`, `require_inside`, `even_args`
- **Codegenerierung & Doku:** `auto_imports`, `python_template`, `error_conditions`, `examples`, `status`

### Doku-Synchronisierung

Nach jeder Änderung an `registry.py` müssen beide abgeleiteten Artefakte sofort über die CLI neu erzeugt werden:

```bash
qodely-cheap docs
# oder explizit:
qodely-cheap docs --json-out docs/commands_python.json --md-out docs/COMMAND_REFERENCE.md
```

Direkte manuelle Änderungen an `docs/commands_python.json` oder `docs/COMMAND_REFERENCE.md` werden beim nächsten Lauf überschrieben — die Registry ist immer die führende Quelle.

---

## 4. Neuen Befehl im Python-Modus ergänzen

Gehe stets schrittweise nach diesem Ablauf vor:

1. **Syntax & Klasse prüfen:** Passt der Befehl klar in eine Klasse `A`–`M`? Klasse `N` bleibt ausnahmslos für `N"..."` reserviert (keine `N1`-Befehle).
2. **`CommandSpec` in `registry.py` eintragen:**
   - Eindeutige fortlaufende Nummer in der Zielklasse wählen.
   - `role`, alle `ParamSpec`-Einträge (`required`, `variadic`, `param_type`), `requires_block`/`allows_block`, `auto_imports`, `error_conditions` und lauffähige `examples` pflegen.
3. **Validator prüfen (`validator.py`):**
   - Standardregeln (Arity, Parametertypen, Blöcke, Ketten, `require_inside`) greifen automatisch über die `CommandSpec`.
   - Spezialregeln (z. B. neue Keyword-Argument-Positionen oder besondere Kontexteinschränkungen) bei Bedarf ergänzen.
4. **Transpiler implementieren (`transpiler.py`):**
   - Deterministische Python-Erzeugung implementieren; bei Operatoren korrekte Klammerung sicherstellen (`_OPERATOR_COMMANDS`).
   - Falls ein Standardmodul benötigt wird, in `auto_imports` eintragen — der Transpiler sammelt und dedupliziert Imports automatisch am Dateianfang.
5. **Dokumentation synchronisieren:** `qodely-cheap docs` ausführen.
6. **Reale Tests ergänzen (`tests/`):**
   - Positivtest (Transpilierung + `ast.parse` + `compile` + Sandbox-Ausführung mit erwartetem Ergebnis).
   - Negativtests (falsche Argumentanzahl, falscher Typ, falscher Statement-/Expression-Kontext, Blockfehler).
7. **Sicherheits-Check:** Prüfen, ob der erzeugte Python-Code die AST-Policy in `security/policy.py` respektiert (z. B. Dateizugriffe nur mit `allow_file_ops=True`).

---

## 5. Zukünftige Sprachmodi (`csharp`, `cpp`, `javascript`) ergänzen

Die Architektur bereitet vier getrennte Modi in `src/qodely_cheap/common/mode_interface.py` über `SUPPORTED_MODES` und das `LanguageMode`-Protokoll vor. Aktuell ist **ausschließlich `python` implementiert**; `csharp`, `cpp` und `javascript` sind explizit als `implemented=False` markiert.

So wird ein neuer Modus (z. B. `javascript`) später sauber ergänzt, ohne den Python-Modus zu verändern:

1. **Eigenes Paket anlegen:** `src/qodely_cheap/modes/javascript/` mit eigener `registry.py`, `tokens.py`, `lexer.py`, `ast_nodes.py`, `parser.py`, `validator.py`, `transpiler.py` und `pipeline.py`.
2. **`LanguageMode`-Protokoll implementieren:**
   ```python
   class JavaScriptMode:
       info: ModeInfo
       def transpile(self, source: str) -> PipelineResult: ...
       def validate(self, source: str) -> PipelineResult: ...
       def export_registry_json(self) -> dict[str, Any]: ...
   ```
3. **Eigene Spezifikation & Doku erzeugen:**
   - `docs/commands_javascript.json`
   - `docs/COMMAND_REFERENCE_JAVASCRIPT.md`
   - Modusspezifische Syntax-Spezifikation (da jeder Zielmodus eigene Klassen, Parameter und Idiome besitzt).
4. **In `SUPPORTED_MODES` aktivieren:** `implemented=True` erst setzen, wenn Lexer, Parser, Validator, Transpiler, Doku und vollständige Testsuite grün sind.
5. **CLI, AI Mode & Studio anschließen:** Modusauswahl über die gemeinsame `LanguageMode`-Schnittstelle verdrahten.

---

## 6. Sicherheitsrichtlinien für Entwickler

Eine erfolgreiche Python-Syntaxprüfung (`ast.parse`) ist **niemals** eine Sicherheitsgarantie. Qodely-Cheap setzt auf Defense in Depth:

- **Statischer AST-Audit (`audit_python_code`):** Blockiert gefährliche Module (`os`, `subprocess`, `socket`, `ctypes`, `pickle`, `importlib` u. a.), gefährliche Builtins (`eval`, `exec`, `compile`, `__import__`, `getattr`, `setattr`, `delattr`, `globals`, `locals`), Dunder-/Frame-Zugriffe (`__subclasses__`, `__globals__`, `f_builtins` usw.) sowie Dateizugriffe bei `allow_file_ops=False`.
- **Isolierte Sandbox (`run_python_sandboxed`):**
  - Führt Code ausschließlich nach bestandenem AST-Audit aus.
  - Startet einen isolierten Subprozess mit `python -I -S` und `shell=False`.
  - Entfernt alle geerbten Umgebungsvariablen (keine API-Keys/Secrets im Kindprozess).
  - Nutzt ein frisches `TemporaryDirectory` als isoliertes Arbeitsverzeichnis.
  - Erzwingt POSIX-Ressourcenlimits (`RLIMIT_CPU`, `RLIMIT_AS` 512 MiB, `RLIMIT_FSIZE` 1 MiB, `RLIMIT_NOFILE` 64, `RLIMIT_CORE` 0), ein Timeout (Standard `2.0s`) sowie Ausgabebegrenzung (`32768` Bytes).
  - Aktiviert im Subprozess zusätzlich einen CPython-Audit-Hook (`sys.addaudithook`) und gehärtete Builtins.
- **Sicherer Datei-Export (`export_python_file`):**
  - Erzwingt `.py`-Endung und UTF-8-Kodierung.
  - Verhindert Path Traversal (`..`, Pfadtrenner im Dateinamen, Ausbruch aus `base_dir`).
  - Überschreibt bestehende Dateien nur bei explizitem `overwrite=True`.
  - Prüft generierten Code vor dem Schreiben per `ast.parse`.
- **Secret-Schutz (`redact_secrets`):** API-Keys, Bearer-/Basic-Tokens und Passwörter werden niemals im Quellcode gespeichert und in Fehlermeldungen/Ausgaben automatisch maskiert.
- **Ungültige Eingaben:** Weder Lexer noch Parser, Validator, Exporter, AI Mode oder Studio-Endpunkte dürfen bei fehlerhafter oder böswilliger Eingabe mit unbehandelten Exceptions abstürzen.

---

## 7. Test- & Qualitätsrichtlinien

Ausführung der vollständigen Testsuite:

```bash
pytest
```

Oder mit explizitem `PYTHONPATH`:

```bash
PYTHONPATH=src pytest -v
```

### Verbindliche Testkriterien

- **Echte Code-Verifikation:** Neben String-Vergleichen müssen Transpiler-Tests immer `ast.parse`, `compile` und (wo sinnvoll) `run_python_sandboxed` prüfen.
- **Vollständige Befehlsabdeckung:** Jeder implementierte Befehl in der `CommandRegistry` braucht sowohl Positiv- als auch Negativtests.
- **Fehler- und Grenzfälle:** Ungültige Syntax (`N(10)`, `N1`, Rohstrings `"text"`, ungeschlossene Blöcke, fehlende Klammern, falsche Typen, verbotene Kontexte wie `D4` außerhalb einer Schleife) müssen strukturierte `Diagnostic`-Objekte mit exaktem Code, Zeile und Spalte liefern.
- **Sicherheits- & Sandbox-Tests:** Angriffsvektoren (gefährliche Imports, Dunder-Escapes, Path Traversal, Timeouts, Python-Bypass im AI Mode, Secret-Redaktion) müssen automatisiert als blockiert verifiziert werden.
- **Offline-Unabhängigkeit:** Tests für Human Mode, Transpiler, Export und Mock-AI-Mode dürfen niemals eine aktive Internetverbindung oder echte API-Keys voraussetzen.
