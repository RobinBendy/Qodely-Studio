# Qodely-Cheap — Änderungsprotokoll (`CHANGELOG.md`)

Alle wesentlichen Änderungen an Qodely-Cheap werden in dieser Datei dokumentiert.  
Das Projekt orientiert sich an [Semantic Versioning](https://semver.org/).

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
