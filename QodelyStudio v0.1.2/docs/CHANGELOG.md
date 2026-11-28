# Qodely-Cheap — Änderungsprotokoll (`CHANGELOG.md`)

Alle wesentlichen Änderungen an Qodely-Cheap werden in dieser Datei dokumentiert.  
Das Projekt orientiert sich an [Semantic Versioning](https://semver.org/).

---

## [0.1.2] — Ultra-Kompakt-Syntax (Python/JS/Java), JS- & Java-Sandboxen, MCP-Server, KI-Rückfragen & Strikte EN/DE-Trennung (`DEC-015`–`DEC-018`)

### Hinzugefügt / Verbessert

- **Ultra-Kompakt-Syntax (`DEC-015`, `DEC-017` — 25 % bis 68 % kürzer als Python/JS/Java bei 100 % Abwärtskompatibilität):**
  - Case-insensitive Befehlskürzel (`B3` == `b3`, `N"..."` == `n"..."`) sowie **1-Buchstaben-Kürzel** für Top-Befehle (`A`–`M` → `A1`–`M1`, `P`=`F1` print, `R`=`E2` return, `Q`=`C2` elif, `O`=`C3` else, `W`=`D2`/`D3` while).
  - Direkte Zuweisungen (`x=10`, `x+=5`, `self.stand-=betrag`, `xs[0]=99`, `xs[0]+=5`), klammerlose Befehlsaufrufe (`F N"Hi"`, `R a+b`, `C x>5{...}O{...}`, `D i,1..6{F i}`, `I4 N"err"`), Arrow-Funktionen (`E add,a,b=>a+b`), Listen-/Dict-Literale (`[1,2,3]`, `{N"a":1}`), Slicing (`xs[a:b:c]`), Range-Operator (`1..6`, `0..10..2`) und Ternär-Operator (`cond ? a : b`). `N"..."` bleibt verbindlich für Strings.
- **Isolierte JavaScript- & Java-Sandboxen (`DEC-016`):**
  - Statische Sicherheits-Audits (`audit_javascript_code`, `audit_java_code`) + isolierte Subprozess-Ausführung für Node.js (`run_javascript_sandboxed`) und JDK (`run_java_sandboxed`) sowie einheitlicher Dispatcher `run_code_sandboxed` in CLI (`qodely-cheap run --mode {python,javascript,java}`) und Qodely Studio (`POST /api/run`).
- **Model Context Protocol (MCP) Server (`DEC-016`):**
  - Reiner Python-3.12-Stdlib-JSON-RPC-2.0-MCP-Server (`src/qodely_cheap/mcp/`) mit 5 Tools (`qodely_transpile`, `qodely_validate`, `qodely_run_sandbox`, `qodely_lookup_commands`, `qodely_export_code`), 4 Doku-Ressourcen und 1 Prompt — nutzbar via CLI-Stdio (`qodely-cheap mcp`) und Qodely Studio HTTP (`GET /api/mcp/info`, `POST /api/mcp`) inkl. 1-Klick-Konfigurationspanel in den Einstellungen.
- **Interaktive KI-Rückfragen im AI Mode & Strikte EN/DE-Sprachtrennung (`DEC-018`):**
  - KI kann bei unterbestimmten Aufgaben gezielte Rückfragen mit klickbaren Options-Chips stellen (`<<<QUESTIONS>>> ... <<<END_QUESTIONS>>>`, interaktive Karten im Studio-Copilot).
  - 100 % strikte Sprachtrennung zwischen Englisch (`en`) und Deutsch (`de`) über alle Backend-Endpunkte, Studio-UI (477/477 I18N-Keys) und Standalone-Preview (101/101 I18N-Keys) sowie 18 behobene Compiler-/Transpiler-/UI-Bugs.

---

## [0.1.1] — Kompakt-Sprachupgrade & Windows-Desktop-`.exe` (`DEC-012`)

### Hinzugefügt / Verbessert

- **Kompaktere Qodely-Cheap-Syntax (abwärtskompatibel zu `v0.1.0`, ~29 % kürzer als Python im OOP-Benchmark):**
  - **Direkte Bezeichner & Punkt-Notation:** Variablen-, Funktions-, Klassen- und Modulnamen direkt ohne `N"..."` (`B1(x, 10)`, `E1(add, a, b)`, `J1(math)`), direkter Attribut- und Methodenaufruf (`self.stand`, `konto.abheben(35)`, `Konto(N"Ada", 100)`) sowie Attribut-Zuweisungen (`B3(self.stand, betrag)` → `self.stand -= betrag`). `N"..."` bleibt verbindlich für Text.
  - **Auto-Konstruktor & Auto-`self` in `M1`:** Kleingeschriebene Parameter in `M1(Konto, inhaber, stand){...}` erzeugen automatisch `def __init__(self, inhaber, stand): self.inhaber = inhaber; self.stand = stand` (großgeschriebene Parameter bleiben Basisklassen für Vererbung). Direkte Methoden `E1(...)` innerhalb von `M1` injizieren `self` automatisch.
  - **Kompakte Infix-Operatoren & Gruppierung:** `+`, `-`, `*`, `/`, `//`, `%`, `**`, `==`, `!=`, `>`, `>=`, `<`, `<=`, `and`, `or`, `not`, `in`, `not in`, `is`, `is not` und `(...)` optional neben `K*`/`L*`.
  - **Eingebaute `{expr}`-Interpolation in `N"..."`:** Nicht-leere `{...}`-Ausdrücke in `N"..."` werden vollständig geparst/validiert und deterministisch als Python f-Strings transpiliert (leere `{}` in `F3`-Templates bleiben voll kompatibel).
- **Windows-Desktop-`.exe` (`QodelyStudio.exe`):**
  - Nativer Desktop-Launcher (`src/qodely_cheap/desktop.py`) inkl. PyInstaller `console=False`-Fix (`log_config=None`, `_ensure_std_streams()`), Frozen-`sys._MEIPASS`-Asset-Auflösung und internem `--qodely-sandbox-worker`.
  - Kompakte v0.1.1-Beispielprogramme in Qodely Studio (`STUDIO_EXAMPLES`), `setup.py`-Kompatibilitäts-Shim und GitHub-Actions-Build-Workflow (`.github/workflows/build-windows-exe.yml`).
- **Eigenständiger JavaScript-Modus (`v0.1.1-js`, ES2022+, `DEC-013`):**
  - 87 ES2022+-Befehle (`src/qodely_cheap/modes/javascript/`), deterministische Übersetzung ohne QIR, `.js`-Export (`export_js_file`), eigene Dokumentation (`docs/commands_javascript.json`, `docs/COMMAND_REFERENCE_JS.md`) und volle Studio- & AI-Mode-Integration.
- **Eigenständiger Java-Modus (`v0.1.1-java`, Java 17/21, `DEC-014`):**
  - 103 Java-Befehle in `N` & `A`–`M` (`src/qodely_cheap/modes/java/`), deterministische Übersetzung ohne QIR mit Multi-Pass-Typinferenz (`var`, `final var`, Auto-Konstruktor `M1`, `self`→`this`, `N"...{expr}..."`-Interpolation, `try`/`catch`/`finally`, `ArrayList`/`LinkedHashMap`/Streams, Auto-Imports).
  - Mit JDK 21 (`javac`/`java`) über alle 108 Registry-Beispiele und komplette OOP-/Stream-Programme verifiziert; inkl. `.java`-Export (`export_java_file`), CLI (`--mode java`), AI Mode (inkl. Java-Security-Hardstop & Auto-Repair) und eigener Doku (`docs/commands_java.json`, `docs/COMMAND_REFERENCE_JAVA.md`).
- **Qodely Studio UX, Persistent Chat Sessions & exklusiver Frutiger-Aero-Glaslinsen-Effekt:**
  - **Englisch (`en`) als Standardsprache** mit Live-`EN`↔`DE`-Umschalter im Einstellungs-Drawer (`⚙️`).
  - **VS-Copilot-Dock im AI Mode:** `.QC`-Input und `.PY`/`.JS`/`.JAVA`-Output bleiben links sichtbar, während der KI-Chat rechts angedockt aufgleitet; 9 KI-Provider (`mock`, `ollama`, `groq`, `freellm`, `openrouter`, `gemini`, `deepseek`, `mistral`, `api`) inkl. lokalem `0o600`-API-Key-Tresor.
  - **Auto-Save-Chats im Verlauf (`HISTORY`):** Aktiver Chat wird deutlich mit gleitendem Highlight (`#history-active-indicator`) hervorgehoben, Änderungen & KI-Nachrichten werden automatisch gespeichert, `+ Save` wurde durch **`+ New`** ersetzt und jeder Chat besitzt eine direkte **Lösch-Funktion** mit automatischer Auswahl des nächsten Chats.
  - **Exklusives Frutiger Aero Light & Dark (5× Logo-Secret & optischer Glaslinsen-Effekt):** Liquid Glass (`backdrop-filter`) und der dreischichtige optische **Glaslinsen-Effekt** (prozedurale `384×144` / aspektangepasste 2D-Kapsel-, Zeilen- & Ring-SDF-Normalmaps in `<canvas>`, `userSpaceOnUse` 3-Kanal-Cauchy-RGB-Dispersion mit exakter Alpha-Wiederherstellung in `#aero-glass-lens-filter`, `#aero-glass-lens-row-filter` & `#aero-glass-lens-ring-filter`, glasklare `0px`-Ruhelinse über den Tabs, aufgeblähte refraktive Lupe mit Überhang & Fresnel-Kaustik, 3-Phasen-Tap-Choreografie, Aero-exklusives Press-Hold-Drag-Scrubbing mit geschwindigkeitsabhängigem Squash-and-Stretch sowie kreisförmige 5×-Logo-Unlock-Druckwelle; synchronisiert mit der eigenständigen Preview ohne externe GSAP-Erwähnungen) sind strikt auf die beiden versteckten Aero-Themes beschränkt; Standard-Themes bleiben sauber und solide.

---

## [0.1.0] — Erstveröffentlichung (Python-Modus MVP & Studio)

### Hinzugefügt

- **Sprachspezifikation & Single-Source-of-Truth Registry (`v1.0.0`):**
  - Verbindliche Syntaxspezifikation (`docs/SYNTAX_SPEC.md`) für den Python-Modus mit Sonderklasse `N` (`N"..."` ausschließlich für Namen und Text, niemals für Zahlen) und Befehlsklassen `A`–`M`.
  - Zentrale `CommandRegistry` (`src/qodely_cheap/modes/python/registry.py`) mit **131 implementierten Befehlen** in den Klassen `A`–`M`.
  - Deterministischer Export in maschinenlesbares JSON (`docs/commands_python.json`) und menschliche Markdown-Referenz (`docs/COMMAND_REFERENCE.md`).
- **Deterministischer Übersetzerkern (ohne QIR):**
  - Zeichenbasierter `Lexer` mit exakten 1-basierten Zeilen-/Spaltenangaben (`LEX001`–`LEX010`).
  - Rekursiver Descent-`Parser` mit Error-Recovery, Blockstrukturen (`{ ... }`) und Kontrollketten (`C1`/`C2`/`C3` sowie `I1`/`I2`/`I4`/`I3`) (`PAR001`–`PAR010`).
  - Semantischer `Validator` gegen die `CommandRegistry` inkl. Typ-, Arity-, Kontext-, Scope- und Keyword-Argument-Prüfung (`VAL001`–`VAL008`).
  - Deterministischer `PythonTranspiler` inkl. korrekter Operator-Klammerung, deduplizierter Auto-Imports (`math`, `time`, `sys`, `pathlib`) und abschließender `ast.parse`-Verifikation (`TRP001`).
- **Sicherer `.py`-Dateiexport & Sicherheits-Sandbox:**
  - `export_python_file()` mit UTF-8-Ausgabe, erzwungener `.py`-Endung, Path-Traversal-Schutz, `ast.parse`-Prüfung und Überschreibschutz (`overwrite=False`).
  - Statischer AST-Sicherheitsaudit (`audit_python_code()`, `SEC000`–`SEC043`), Secret-Redaktion (`redact_secrets()`) und KI-Bypass-Vorprüfung (`validate_safe_ai_output()`).
  - Isolierte Python-Sandbox (`run_python_sandboxed()`) mit Subprozess (`python -I -S`, `shell=False`), bereinigter Umgebung, temporärem Arbeitsverzeichnis, POSIX-Ressourcenlimits, Timeout und CPython-Audit-Hook.
- **Human Mode, AI Mode & CLI (`qodely-cheap`):**
  - Vollständig offline nutzbarer Human Mode über CLI (`validate`, `transpile`, `export`, `run`, `docs`, `modes`, `studio`) und Python-API.
  - AI Mode (`qodely-cheap ai`) mit strikter Pipeline `Aufgabe → KI → Qodely-Cheap → Parser → Validator → Transpiler → .py`, Providern `mock`, `ollama` und `api` sowie sicherer Konfiguration über Umgebungsvariablen (`QODELY_AI_API_KEY` usw.).
- **Qodely Studio (lokale Web-IDE):**
  - FastAPI-Backend + Vanilla HTML/CSS/JS Frontend mit Code-Editor, Syntax-Highlighting, Autocomplete, Live-Validierung, Python-Vorschau, Sandbox-Ausführung, sicherem `.py`-Export, durchsuchbarer Befehlsdokumentation, AI-Mode-Integration und Modusauswahl (Python aktiv; C#, C++ und JavaScript klar als geplant/nicht implementiert markiert).
- **Dokumentation & getestete Beispielprogramme:**
  - `README.md`, `docs/USER_GUIDE.md`, `docs/DEVELOPER_GUIDE.md`, `docs/AI_MODE_GUIDE.md`, `docs/ERRORS_AND_VALIDATION.md`.
  - Vier lauffähige, per Transpiler und Sandbox verifizierte Beispielprogramme unter `examples/01_hallo_welt.qc` bis `examples/04_klassen_fehlerbehandlung.qc`.

### Architekturhinweis

- **Zukünftige Sprachmodi (`csharp`, `cpp`, `javascript`):** Über `LanguageMode` und `SUPPORTED_MODES` in `src/qodely_cheap/common/mode_interface.py` architektonisch vorbereitet, in `v0.1.0` jedoch bewusst noch nicht implementiert.
