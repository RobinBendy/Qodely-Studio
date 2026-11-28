# Qodely-Cheap — Architekturentscheidungen (`DECISIONS.md`)

Hier werden alle verbindlichen Sprach- und Architekturentscheidungen chronologisch festgehalten.

---

## DEC-001: Vier getrennte Zielmodi — aktuell ausschließlich Python
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 1)
- **Entscheidung:** Python, C#, C++ und JavaScript erhalten perspektivisch getrennte Modi mit eigener Syntax/Registry/Doku. Aktuell wird ausschließlich der Python-Modus entwickelt.

## DEC-002: Keine universelle Zwischensprache (QIR)
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 1)
- **Entscheidung:** Keine universelle Zwischensprache QIR; direkte deterministische Pipeline im Python-Modus (`Lexer -> Parser -> AST -> Validator -> Python-Transpiler -> Exporter`).

## DEC-003: Verbindliche Syntax für `N"..."`, Zahlen und Befehle
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 2)
- **Entscheidung:** `N"..."` ausschließlich für Namen/Text (niemals Zahlen, Schreibweise unveränderlich); Zahlen als direkte numerische Werte; Befehle im Format `<Klasse><Nummer>` (`A`–`M` + positive Ganzzahl).

## DEC-004: Einheitliche deterministische Pipeline für Human Mode & AI Mode
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 4)
- **Entscheidung:** Human Mode und AI Mode nutzen exakt dieselbe Syntax und Pipeline. KI erzeugt ausschließlich Qodely-Cheap-Code. Human Mode funktioniert vollständig ohne KI.

## DEC-005: Single Source of Truth für Command Registry & Dokumentation
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 5.1 & 8)
- **Entscheidung:** Strukturierte Befehlsdefinitionen in einer zentralen Command Registry speisen Validator, menschliche Dokumentation und maschinenlesbare JSON-Dokumentation.

## DEC-006: Sicherheit & reale Testabdeckung
- **Status:** Bestätigt
- **Quelle:** Entwickler / Master-Prompt (Abschnitt 9 & 10)
- **Entscheidung:** Isolierte Sandbox für Codeausführung; keine API-Keys im Code; `pytest`-Tests inkl. `ast.parse`, `compile`, Sandbox-Ausführung und Fehlerfälle für jeden implementierten Befehl.

## DEC-007: Variablenreferenzen vs. Textliterale (Option 1C)
- **Status:** Bestätigt (Phase 1 -> Phase 2)
- **Quelle:** Entwicklerbestätigung („Alle Empfehlungen übernehmen“)
- **Entscheidung:**
  - `N"..."` ist in Ausdruckspositionen immer ein Textliteral (`"..."`) und in Deklarations-/Bezeichnerpositionen (z. B. Zielname in `B1`, Funktionsname in `E1`, Klassenname in `M1`, Attribut-/Modul-/Exception-Name) der deterministische Python-Bezeichner.
  - Variablenwerte in Ausdruckspositionen werden direkt als Kleinbuchstaben-Bezeichner `[a-z_][a-zA-Z0-9_]*` geschrieben (`F1(name)` → `print(name)`), komplett kollisionsfrei zu Befehlen `[A-M][0-9]+`.

## DEC-008: Blockstrukturen mit `{ ... }` (Option 2A)
- **Status:** Bestätigt (Phase 1 -> Phase 2)
- **Quelle:** Entwicklerbestätigung („Alle Empfehlungen übernehmen“)
- **Entscheidung:** Blöcke (`if`/`elif`/`else`, `for`/`while`, `def`, `class`, `try`/`except`/`finally`, `with`) verwenden geschweifte Klammern `{ ... }`. Parameterlose Blockköpfe (`C3`, `I1`, `I3` usw.) dürfen ohne leere Klammern `()` geschrieben werden (`C3{...}` und `C3(){...}` beide gültig). Anweisungen werden durch Zeilenumbruch oder `;` getrennt.

## DEC-009: Booleans, `None`, Kommentare & Escaping (Option 3A)
- **Status:** Bestätigt (Phase 1 -> Phase 2)
- **Quelle:** Entwicklerbestätigung („Alle Empfehlungen übernehmen“)
- **Entscheidung:**
  - `True`, `False`, `None` sind direkte Schlüssel-Literale.
  - `# ...` sind Zeilenkommentare und werden standardmäßig deterministisch in die Python-Ausgabe übernommen.
  - `N"..."` unterstützt Standard-Escapes (`\"`, `\\`, `\n`, `\t`, `\r`) ohne implizite f-String-Interpolation.

## DEC-010: Klassenabgrenzung `N` und `A`–`M`
- **Status:** Bestätigt (Phase 1 -> Phase 2)
- **Quelle:** Entwicklerbestätigung („Alle Empfehlungen übernehmen“)
- **Entscheidung:**
  - `N` bleibt exklusiv für `N"..."` reserviert (keine `N1`/`N2`-Befehle).
  - `A`: Programm-/Laufzeit-Basisbefehle (`sleep`, `pass`, `exit`, `assert`, `del`, `global`, `nonlocal`, `with`, `type`, `id`, `help`/Docstring).
  - `B`: Variablen, Zuweisungen, Typkonvertierungen und String-Operationen.
  - `C`: Verzweigungen (`if`, `elif`, `else`, ternärer Ausdruck).
  - `D`: Schleifen & Iteration (`for`, `while`, `range`, `enumerate`, `zip`, `break`, `continue`, `reversed`).
  - `E`: Funktionen (`def`, `return`, Aufruf, `lambda`, `yield`, Keyword-Argumente, Default-Parameter).
  - `F`: Ein- und Ausgabe (`print`, `input`, Formatierung, `repr`, `format`).
  - `G`: Listen & Sammlungen (`list`, `dict`, `set`, `tuple`, Index, Slice, Methoden, Comprehensions, `len`, `sorted`).
  - `H`: Dateien & Pfade (kontextbasiertes Lesen/Schreiben/Anhängen, Existenz-/Pfadprüfung).
  - `I`: Fehlerbehandlung (`try`, `except`, `else`, `finally`, `raise`).
  - `J`: Module & Importe (`import`, `import as`, `from import`, `from import as`, Modulzugriff/-aufruf).
  - `K`: Mathematik & Arithmetik (`+`, `-`, `*`, `/`, `//`, `%`, `**`, Negation, `abs`, `round`, `min`, `max`, `sum`, `math.*`).
  - `L`: Logik & Vergleiche (`==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not`, `in`, `not in`, `is`, `is not`, `all`, `any`).
  - `M`: Klassen & Objekte (`class`, Vererbung, Instanziierung, Attribut lesen/schreiben, Methodenaufruf, `super`, `isinstance`, `hasattr`, `getattr`, `setattr`).

## DEC-011: Implementierungs-Stack (Python 3.12 + FastAPI/Vanilla JS)
- **Status:** Bestätigt (Phase 1 -> Phase 2)
- **Quelle:** Entwicklerbestätigung („Alle Empfehlungen übernehmen“)
- **Entscheidung:** Übersetzerkern, Sandbox, CLI und AI Mode in Python 3.12 (Standardbibliothek + `pytest`); Qodely Studio als lokale Web-App mit FastAPI + Vanilla HTML/CSS/JS; AI Mode mit `MockProvider`, `OllamaProvider` (`urllib.request`) und `OpenAICompatibleAPIProvider` (Keys nur via Env/Konfig).

## DEC-012: Kompakt-Sprachupgrade v0.1.1 (Weniger schreiben als Python, abwärtskompatibel)
- **Status:** Bestätigt (v0.1.1)
- **Quelle:** Entwickler-Feedback („das ziel ist weniger zu schreiben, nicht mehr — verbesser die sprache, dass hier wird erstmal v0.1.1“)
- **Entscheidung:** Abwärtskompatible Erweiterung der Python-Modus-Syntax um 4 Kompressionshebel bei unveränderter `N"..."`-Textregel:
  1. **Direkte Bezeichner & Punkt-Notation:** `IDENT` (inkl. Großbuchstaben wie `Konto`, `ValueError`, kollisionsfrei zu `[A-M][1-9][0-9]*`), Attributzugriff (`self.stand`), direkte Methoden-/Funktions-/Konstruktoraufrufe (`konto.abheben(35)`, `Konto(N"Ada", 100)`) sowie Attribut-Zuweisungen (`B1`–`B5` auf `self.stand`).
  2. **Auto-Konstruktor & Auto-`self` in `M1`:** Kleingeschriebene Parameter in `M1(Konto, inhaber, stand){...}` erzeugen automatisch `def __init__(self, inhaber, stand): self.inhaber = inhaber; self.stand = stand` (großgeschriebene bleiben Basisklassen für Vererbung). Methoden `E1(abheben, betrag){...}` direkt in `M1` injizieren `self` automatisch, sofern `self`/`cls` nicht bereits angegeben ist.
  3. **Kompakte Infix-Operatoren & Gruppierung:** `+`, `-`, `*`, `/`, `//`, `%`, `**`, `==`, `!=`, `>`, `>=`, `<`, `<=`, `and`, `or`, `not`, `in`, `not in`, `is`, `is not` sowie `(...)` optional neben `K*`/`L*`.
  4. **Eingebaute `{expr}`-Interpolation in `N"..."`:** Nicht-leere `{...}`-Ausdrücke in `N"..."` (außerhalb von `F3`-Templates) werden deterministisch als geparste/validierte Python f-Strings transpiliert; leere `{}` bleiben normale Strings für `F3`.

## DEC-013: Start des JavaScript-Modus (MVP in v0.1.1, getrennt vom Python-Modus, kein QIR)
- **Status:** Bestätigt (v0.1.1)
- **Quelle:** Entwicklerauftrag („fang auch an JS hinzu zufügen“)
- **Entscheidung:** Eigenständiger Sprachmodus `javascript` unter `src/qodely_cheap/modes/javascript/` (eigene Command Registry, eigene Validierung, eigener deterministischer ES2022+-Transpiler, eigene JSON-/Markdown-Dokumentation, kein QIR). `N"..."` bleibt verbindlich für Namen/Text (mit `${expr}`-Template-Literal-Interpolation bei `{expr}`). C# und C++ bleiben als geplant markiert.

## DEC-014: Erweiterung um den Java-Modus (v0.1.1-java, getrennt ohne QIR)
- **Status:** Bestätigt (v0.1.1)
- **Quelle:** Entwicklerauftrag („NEUE PROGRAMMIERSPRACHE: Java“)
- **Entscheidung:** Eigenständiger Sprachmodus `java` unter `src/qodely_cheap/modes/java/` (eigene `JavaCommandRegistry`, eigener `JavaValidator`, eigener deterministischer Java-17+-Transpiler mit `javac`-Verifikation, eigene `.java`-Exportfunktion und eigene JSON-/Markdown-Befehlsdokumentation — kein QIR). C# und C++ bleiben als geplant markiert.

## DEC-015: Groß-/Kleinschreibung bei Befehls-Kürzeln und `N"`/`n"` egal (`B3` == `b3`)
- **Status:** Bestätigt (v0.1.1)
- **Quelle:** Entwicklerauftrag („Es sollte auch egal sein ob ein kürzel (z.B. B3) großgeschrieben wird oder klein (z.B. b3).“)
- **Entscheidung:**
  - Befehls-Kürzel der Klassen `A`–`M` akzeptieren im gemeinsamen Lexer sowohl Groß- als auch Kleinschreibung (`[A-Ma-m][1-9][0-9]*`, z. B. `B3` und `b3`, `F1` und `f1`, `C1` und `c1`, `A2` und `a2`) und werden deterministisch auf ihre kanonische Großschreibform (`B3`, `F1`, ...) normalisiert, sodass Python-, JavaScript- und Java-Transpiler sowie Security-Prüfungen identische Ausgaben erzeugen.
  - Attributzugriffe unmittelbar nach `.` (z. B. `obj.b3`) bleiben reguläre Bezeichner (`IDENT`).
  - Text-/Namen-Literale akzeptieren sowohl `N"..."` als auch `n"..."` (niemals für Zahlen); alleinstehendes kleingeschriebenes `n` ohne `"` bleibt als Variablenname (`B1(n, 5)`) nutzbar.
  - Registries (`get`/`__contains__`), AI Mode, Qodely Studio (Syntax-Highlighting, Live-Signaturhilfe, Autocomplete, Quick-Fixes) und die Standalone-Preview spiegeln diese Regel konsistent wider.

## DEC-016: Isolierte JavaScript- & Java-Sandboxen, MCP-Server-Unterstützung & Debugging-Fixes
- **Status:** Bestätigt (v0.1.1)
- **Quelle:** Entwicklerauftrag („Starte das debugging, füg MCP unterstüzung hinzu und die Java und JS Sandboxen auch“)
- **Entscheidung:**
  1. **Debugging-Fixes:**
     - Java-Transpiler (`modes/java/transpiler.py`): `None` in `F1`/`F2`/`F4`/`J2`/`L6` wird sicher als `(Object) null` bzw. `String.valueOf((Object) null)` erzeugt (verhindert `javac` „reference to println is ambiguous“ und Laufzeit-`NullPointerException` bei `String.valueOf(char[])`).
     - AI-Bypass-Prüfung (`security/policy.py`): `validate_safe_ai_output` blockiert nun neben Python- auch rohe JavaScript- und Java-Bypässe (`console.log`, `function`, `const/let/var =`, `require(`, `public class`, `System.out.println`, `Runtime.getRuntime`, `ProcessBuilder`).
     - Standalone-Preview (`qodely_studio_preview.html`): JS- (`B3`=`+=`, `B4`=`-=`, `B5`=`*=`) und Java- (`B3`=`=`, `B4`=`+=`, `B5`=`-=`) Zuweisungen auf die verbindlichen Registries korrigiert.
  2. **Isolierte JavaScript- & Java-Sandboxen (`security/policy.py`, `security/sandbox.py`, CLI, Studio):**
     - Statische Sicherheits-Audits `audit_javascript_code` & `audit_java_code` (zeilenerhaltendes Kommentar-/String-Scrubbing, Java-`\uXXXX`-Schutz, strikte Pfad-Validierung bei `allow_file_ops=True`) laufen zwingend vor jeder Ausführung.
     - `run_javascript_sandboxed`: Node.js-Subprozess mit `--max-old-space-size=128 --disallow-code-generation-from-strings`, gehärtetem Preload (`process.env` geleert, `fetch`/`WebSocket`/`XMLHttpRequest`/`EventSource`/`Worker` & `process.dlopen/kill/chdir/umask/abort/binding` blockiert), sauberem Env, frischem `TemporaryDirectory`, Timeout & Secret-Redaktion.
     - `run_java_sandboxed`: Isolierte `javac`-Kompilierung + JVM-Ausführung (`-Xmx128m -XX:+ExitOnOutOfMemoryError`, UTF-8-Streams, `-Duser.dir=<work_dir>`, sauberes Env ohne `JAVA_TOOL_OPTIONS`, Timeout & Secret-Redaktion).
     - Einheitlich in `run_code_sandboxed`, CLI (`qodely-cheap run --mode {python,javascript,java}`), Studio API (`POST /api/run`) und Studio UI (`sandboxSupported: true` für Python, JS & Java) integriert.
  3. **Model Context Protocol (MCP) Unterstützung (`src/qodely_cheap/mcp/`):**
     - Reiner Python-3.12-Stdlib-JSON-RPC-2.0-Server (`protocolVersion: "2024-11-05"`, null Zusatzabhängigkeiten für PyInstaller-.exe).
     - 5 Tools (`qodely_transpile`, `qodely_validate`, `qodely_run_sandbox`, `qodely_lookup_commands`, `qodely_export_code`), 4 Dokumentationsressourcen (`qodely://spec/syntax`, `qodely://docs/{python,javascript,java}`) und 1 Prompt (`qodely_write_program`).
     - Sowohl per CLI-Stdio (`qodely-cheap mcp [--export-dir ...] [--print-config]`) als auch über Qodely Studio HTTP (`GET /api/mcp/info`, `POST /api/mcp`) und Settings-Konfigurationspanel nutzbar.

## DEC-017: Ultra-Kompakt-Upgrade (25–55% kürzer als Python bei unverbindlichem Erhalt von `N"..."`)
- **Status:** Bestätigt (v0.1.2, 100% abwärtskompatibel)
- **Quelle:** Entwickler-Feedback („und qc ist bei Python immer noch länger“ + Wahl: „Maximal kurz (Code-Golf)“ + „`N"..."` bleibt verbindlich“)
- **Entscheidung:** Deterministisches Parser-Desugaring in bestehende kanonische AST-Knoten (funktioniert in Python, JavaScript & Java):
  1. **1-Buchstaben-Kürzel (Großbuchstaben, kollisionsfrei zu Variablen `a..z`, `N"..."` und `X`/`LEX007`):** `A`–`M` → `A1`–`M1`, sowie `P` → `F1` (`print`), `R` → `E2` (`return`), `Q` → `C2` (`elif`), `O` → `C3` (`else`), `W` → `D2` (`while`; in Java `D3`).
  2. **Direkte Zuweisungen:** `x=10`, `x+=5`, `x-=2`, `x*=3`, `x/=2`, `self.stand-=betrag`, `xs[0]=99`.
  3. **Klammerlose Befehlsaufrufe (Statement-Ebene):** `F N"Hi"`, `F x`, `R a+b`, `C x>5{...}O{...}`, `D i,1..6{F i}`, `W x<5{x+=1}`, `M Konto,inhaber,stand{...}`, `J math`, `I5 ValueError,N"..."`.
  4. **Arrow-Funktionen:** `E name,a,b=>expr` / `E1(name,a,b)=>expr` → `def name(a, b): return expr`.
  5. **Listen- & Dict-Literale + Indexing/Slicing:** `[1,2,3]` → `G1`, `{N"a":1}` → `G2`, `xs[i]` → `G5`/`G4`, `xs[a:b:c]` → `G7`, `xs[i]=v` → `G6`/`G5`.
  6. **Range-Operator & Ternär:** `a..b` / `a..b..step` → `D3`, `cond ? t : f` → `C4`.
  7. **`N"..."`/`n"..."` bleibt verbindlicher Markenkern** — dennoch sind sämtliche Python-Studio-Beispiele und alltägliche Programme jetzt gemessen **25% bis 55% kürzer als Python**.

## DEC-018: KI-Rückfragen im AI Mode, JS/Java Ultra-Kompakt-Ausbau, Debugging & Strikte EN/DE-Trennung
- **Status:** Bestätigt (v0.1.2)
- **Quelle:** Entwicklerauftrag („füg auch beim ai mode die funktion hinzu dass die ki fragen stellen kann um genauer programme zu schreiben, versuch auch bei den anderen sprachen ecken zu schneiden, fang dann an, zu debuggen, nutz subagents als hilfe und stell sicher dass in englisch NICHTS in deutsch steht und vise versa“)
- **Entscheidung:**
  1. **Interaktive KI-Rückfragen im AI Mode (`ai_mode/`, `studio/`):**
     - Strukturiertes Rückfragen-Protokoll `<<<QUESTIONS>>> ... <<<END_QUESTIONS>>>` mit optionalen `| Option`-Chips, gesteuert über `allow_questions` und `ui_language` (`en`/`de`).
     - `AIModeService.generate(...)` prüft stets zuerst den unantastbaren Security-Hardstop (`validate_safe_ai_output` + JS/Java-Bypass-Checks, auch auf einzelnen Fragen/Optionen) und liefert bei Klärungsbedarf `needs_clarification=True, questions=[...]`.
     - Studio-Copilot rendert klickbare Rückfragen-Karten mit Options-Chips, Freitextfeldern, **Antworten senden & generieren** und **Überspringen & direkt generieren**.
  2. **JS- & Java-Kompakt-Ausbau & 17 behobene Bugs:**
     - `SliceExpr` (`xs[a:b]`, `xs[::2]`, negative Indizes) und `RangeExpr` (`1..6`, `1..10..2`) sauber in JavaScript (`.slice`/Step-IIFE, clean `for (let i = ...)`) und Java (`subList`/`substring`, `for (int i = ...)`, `IntStream.range`) implementiert.
     - Java `D x, xs { ... }` erkennt automatisch Collections/Strings (`for-each`), klammerloses `I4`/`F3`/`F4` in JS & Java, zusammengesetzte Index-Zuweisungen `xs[0] += 5` in allen 3 Modi.
     - Behoben: JS-Range-Variable-Shadowing (`_idx`), JS `in`/`not in` auf Dicts & Sets, JS `const` (`B2`) & Java `final` (`B2`) Reassignment-Validierung (`VAL007`), JS `/=` ohne TDZ, Java Type-Widening (`int`→`double`/`Object`) in Methoden & Blöcken, Java Loop-Shadowing, sowie Python `I3`/`I4`-Vertauschung im Studio Coding Assist und Multi-Mode-Sandbox-Texte.
  3. **Strikte EN ↔ DE Sprachtrennung:**
     - Sämtliche Backend-Endpunkte (`/api/modes`, `/api/examples`, `/api/docs/commands`, `/api/legal/documents`, `/api/ai/generate`), Frontend-I18N-Tabellen (`app.js`: 477/477 Keys, `index.html`) und die Standalone-Preview (`qodely_studio_preview.html`: 101/101 Keys) sind strikt getrennt (0 deutsche Wörter in EN, 0 unübersetzte englische UI-Begriffe in DE), automatisiert per Pytest & Playwright-DOM-Audit verifiziert.


