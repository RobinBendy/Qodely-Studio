# Qodely-Cheap — Fehler- und Validierungsreferenz (`ERRORS_AND_VALIDATION.md`)

> **Version:** `0.1.0`  
> **Aktiver Sprachmodus:** Python (`python`)

Jeder Fehler und jede Warnung in Qodely-Cheap wird als strukturiertes `Diagnostic`-Objekt (`src/qodely_cheap/common/diagnostics.py`) zurückgegeben — mit eindeutigem Code, Schweregrad (`error` oder `warning`), 1-basierter Zeilen- und Spaltenangabe, Länge und (wo sinnvoll) einem konkreten Lösungshinweis (`hint`).

Beispielausgabe im menschenlesbaren Format (`Diagnostic.format_human()`):

```text
[FEHLER LEX001] Zeile 1, Spalte 4: Rohstring ohne N-Präfix ist in Qodely-Cheap nicht erlaubt ("Hallo"). (Hinweis: Verwende N"..." für alle Namen- und Textliterale.)
```

---

## Überblick der Code-Bereiche

| Präfix | Stufe / Modul | Zuständigkeit |
|---|---|---|
| `LEX001`–`LEX010` | `modes/python/lexer.py`, `pipeline.py` | Tokenisierung, Literale (`N"..."`, Zahlen, Escapes), Befehlsmuster |
| `PAR001`–`PAR010` | `modes/python/parser.py` | Grammatik, Klammerung, Blöcke `{ ... }`, Argumentlisten, Kontrollketten |
| `VAL001`–`VAL008` | `modes/python/validator.py` | Semantik gegen `CommandRegistry` (Existenz, Rolle, Arity, Typen, Blöcke, Scopes, Kwargs) |
| `TRP001` | `modes/python/pipeline.py` | Abschließende Python-Syntaxprüfung (`ast.parse`) nach der Transpilierung |
| `SEC000`–`SEC043` | `security/policy.py` | Statischer AST-Sicherheitsaudit vor der Sandbox-Ausführung |
| `AI001`–`AI004` | `ai_mode/service.py` | AI-Mode-Eingabeprüfung, Sicherheits-Vorprüfung, Providerfehler, leere KI-Ausgabe |

---

## 1. Lexer-Diagnosen (`LEX001`–`LEX010`)

| Code | Schweregrad | Ursache | Beispiel (fehlerhaft) | Lösung |
|---|---|---|---|---|
| `LEX001` | `error` | Rohstring mit `"..."` oder `'...'` ohne `N`-Präfix | `F1("Hallo")` | Immer `N"..."` für Text und Bezeichner verwenden: `F1(N"Hallo")`. |
| `LEX002` | `error` | Ungültige Verwendung der Sonderklasse `N` (`N(...)`, `N1`, `Nfoo`) | `A1(N(10))`, `N1(5)` | `N` steht niemals für Zahlen und ist kein Befehl. Nutze `N"..."` für Namen/Text, direkte Zahlen (`10`, `3.14`), exakt `None` oder Befehle `A`–`M`. |
| `LEX003` | `error` | Ungeschlossenes `N"..."`-Literal (Zeilenende oder Dateiende vor schließendem `"`) | `F1(N"Hallo` | Jedes `N"..."`-Literal in derselben Zeile mit `"` schließen. Für Zeilenumbrüche `\n` verwenden. |
| `LEX004` | `error` | Unbekannte Escape-Sequenz in `N"..."` | `F1(N"Zeile\x")` | Nur die erlaubten Escapes `\"`, `\\`, `\n`, `\t` und `\r` verwenden. |
| `LEX005` | `error` | Unbekannte Befehlsklasse außerhalb `A`–`M` (z. B. `O`–`Z` mit Ziffern) | `Z1(10)`, `Q2()` | Ausschließlich Befehle der Klassen `A` bis `M` (siehe `COMMAND_REFERENCE.md`) verwenden. |
| `LEX006` | `error` | Ungültige Befehlsnummer mit führender Null (`0`, `01`, ...) | `A0()`, `B01(N"x", 1)` | Befehlsnummern beginnen bei `1` ohne führende Null (z. B. `A1`, `B1`). |
| `LEX007` | `error` | Ungültiges Großbuchstaben-Token (weder Befehl `[A-M][1-9][0-9]*` noch `True`/`False`/`None`) | `PRINT(1)`, `Foo` | Befehle als `<A-M><Zahl>` schreiben, Variablen klein oder mit `_` beginnen, Strings mit `N"..."` kennzeichnen. |
| `LEX008` | `error` | Ungültiges Zahlenliteral (einsames `-`, fehlende Nachkommastelle, doppelter Punkt, angehängte Buchstaben) | `- x`, `3.`, `1.2.3`, `10px` | Zahlen vollständig und sauber schreiben (`-5`, `3.0`, `3.14`); für Subtraktion/Negation `K2(a, b)` bzw. `K8(x)` nutzen. |
| `LEX009` | `error` | Unvollständige Escape-Sequenz (Backslash `\` unmittelbar vor Zeilen- oder Dateiende) in `N"..."` | `F1(N"text\` | Escape-Sequenz vervollständigen (z. B. `\\`) und Literal mit `"` abschließen. |
| `LEX010` | `error` | Unerwartetes Einzelzeichen im Quelltext (oder Nicht-String als Eingabe in `PythonMode`) | `B1(N"x", 1 + 2)` (`+`) | Nur gültige Qodely-Cheap-Syntax verwenden (z. B. `K1(1, 2)` statt `1 + 2`). |

---

## 2. Parser-Diagnosen (`PAR001`–`PAR010`)

| Code | Schweregrad | Ursache | Beispiel (fehlerhaft) | Lösung |
|---|---|---|---|---|
| `PAR001` | `error` | Unerwartetes Token auf Anweisungsebene (Top-Level oder im Block) | `42`, `x` als eigene Zeile | Jede Anweisung muss mit einer Befehls-ID (`A1`–`M10`) oder einem Kommentar (`# ...`) beginnen. |
| `PAR002` | `error` | Fehlende schließende Klammer `)` in einer Parameterliste | `F1(N"Hallo"` | Alle geöffneten `(` sauber mit `)` schließen. |
| `PAR003` | `error` | Fehlende schließende Blockklammer `}` vor Dateiende | `C1(True) { F1(1)` | Jeden mit `{` geöffneten Code-Block mit `}` schließen. |
| `PAR004` | `error` | Unerwartetes oder überzähliges Komma `,` in Parameterliste | `F1(, 1)`, `F1(1,)` | Führende, doppelte oder abschließende Kommas in Parameterlisten entfernen. |
| `PAR005` | `error` | Fehlendes Komma `,` oder fehlende `)` zwischen zwei Argumenten | `K1(2 3)` | Argumente innerhalb `(...)` stets mit `,` trennen: `K1(2, 3)`. |
| `PAR006` | `error` | Ungültiger Ausdruck / unerwartetes Token in Argumentposition | `F1({ F1(1) })`, `F1(#)` | Als Argument sind nur Befehle (`A`–`M`), `N"..."`, Zahlen, `True`/`False`, `None` oder Variablennamen erlaubt. |
| `PAR007` | `error` | Code-Block `{ ... }` an einem Befehl in Ausdrucksposition | `F1(C1(True){ F1(1) })` | Blöcke `{ ... }` dürfen ausschließlich an Anweisungen auf Statement-Ebene stehen. |
| `PAR008` | `error` | Überzählige schließende Blockklammer `}` ohne passende öffnende `{` | `F1(1) }` | Überflüssige `}` entfernen oder Blockstruktur prüfen. |
| `PAR009` | `error` | Unerwartete öffnende Klammer `(` ohne vorangehende Befehls-ID | `(1, 2)` | Klammern `(...)` dürfen nur direkt hinter einer Befehls-ID stehen (z. B. `G4(1, 2)`). |
| `PAR010` | `error` | Kettenklausel (`C2`, `C3`, `I2`, `I3`, `I4`) ohne eigenen Code-Block `{ ... }` | `C1(True){ F1(1) } C3` | Jede Kettenklausel benötigt direkt dahinter einen Block `{ ... }`: `C3 { F1(2) }`. |

---

## 3. Validator-Diagnosen (`VAL001`–`VAL008`)

| Code | Schweregrad | Ursache | Beispiel (fehlerhaft) | Lösung |
|---|---|---|---|---|
| `VAL001` | `error` | Unbekannte Befehls-ID (syntaktisch gültiges Muster `[A-M][1-9][0-9]*`, aber nicht in der `CommandRegistry`) | `A99()`, `C5(True)` | Gültige Befehls-ID aus [COMMAND_REFERENCE.md](COMMAND_REFERENCE.md) wählen. |
| `VAL002` | `error` | Falscher Statement-/Expression-Kontext (`expression` als Statement oder `statement` als Argument) | `K1(1, 2)` allein; `F1(B1(N"x", 1))` | Ausdrücke in Zuweisungen/Ausgaben nutzen (`B1`/`F1`); Statements auf Anweisungsebene schreiben. |
| `VAL003` | `error` | Falsche Parameteranzahl (zu wenige, zu viele oder ungerade Paaranzahl bei `even_args`, z. B. `G2`) | `B1(N"x")`, `G2(N"a", 1, N"b")` | Signatur des Befehls prüfen (z. B. `G2` erwartet Schlüssel-Wert-Paare in gerader Anzahl). |
| `VAL004` | `error` | Ungültiger Parametertyp oder ungültiger Bezeichner/Modulname (z. B. `N"10"` für `number`, Python-Keyword wie `N"class"` als `identifier`, doppelter Parametername in `E1`) | `A1(N"1")`, `B1(N"for", 5)`, `B1(x, 5)` | Erwarteten Typ exakt einhalten: Bezeichner als gültige `N"..."` ohne Keyword, Zahlen ohne `N`, Modulnamen als `N"modul.sub"`. |
| `VAL005` | `error` | Fehlender Pflicht-Block `{ ... }` oder unzulässiger Block an Nicht-Block-Befehl | `C1(True)`, `F1(1) { A2() }` | Block-Befehle (`C1`–`C3`, `D1`–`D2`, `E1`, `I1`–`I4`, `M1`, `A8`) stets mit `{ ... }` versehen; andere Befehle ohne `{ ... }`. |
| `VAL006` | `error` | Ungültige Kontrollketten-Reihenfolge oder isolierte Kettenklausel (`C2`/`C3` ohne `C1`; `I2`/`I3`/`I4` ohne `I1`; `I1` ohne `I2`/`I3`; `I2` nach allgemeinem `I2{}` ohne Ausnahmetyp) | `C3 { F1(1) }`, `I1 { F1(1) }` | Ketten korrekt aufbauen: `C1 → [C2*] → [C3]` bzw. `I1 → [I2*] → [I4] → [I3]` (mind. ein `I2` oder `I3`). |
| `VAL007` | `error` | Verletzung einer Scope-/Kontextregel (`require_inside`): `D4` (`break`)/`D5` (`continue`) außerhalb einer Schleife (`D1`/`D2`) oder `E2` (`return`)/`E4` (`yield`) außerhalb einer Funktion (`E1`) | `D4()` auf Top-Level; `E2(1)` direkt in `M1` | Schleifensteuerbefehle nur innerhalb `D1`/`D2` nutzen, `E2`/`E4` nur innerhalb `E1`. Hinweis: `E1` und `M1` starten einen neuen Schleifen-Scope. |
| `VAL008` | `error` | Falsche Verwendung von Keyword-Argumenten `E6`: `E6` außerhalb erlaubter Aufrufe (`E3`, `J5`, `M2`, `M5`, `M6`, `F1`, `F3`), Positionsargument nach `E6` oder doppelter Keyword-Name | `B1(N"x", E6(N"a", 1))`; `E3(N"f", E6(N"a", 1), 2)` | `E6(N"name", wert)` nur direkt in unterstützten Aufrufbefehlen, nach allen Positionsargumenten und mit eindeutigen Namen verwenden. |

---

## 4. Transpiler-Diagnose (`TRP001`)

| Code | Schweregrad | Ursache | Lösung |
|---|---|---|---|
| `TRP001` | `error` | Interner Transpiler-Fehler: Der generierte Python-Code hat die verpflichtende Endprüfung `ast.parse()` nicht bestanden. | Tritt bei korrektem Transpiler nicht auf. Falls doch: Minimalbeispiel sichern und als Bug im Transpiler melden (siehe `DEVELOPER_GUIDE.md`). |

---

## 5. Sicherheits- und Sandbox-Diagnosen (`SEC000`–`SEC043`)

Diese Befunde werden von `audit_python_code()` (`src/qodely_cheap/security/policy.py`) vor jeder Sandbox-Ausführung erzeugt. Tritt mindestens ein Befund mit Schweregrad `error` auf, blockiert `run_python_sandboxed()` die Ausführung vollständig (`blocked=True`, CLI-Exit-Code `2`).

| Code | Schweregrad | Ursache | Lösung |
|---|---|---|---|
| `SEC000` | `error` | Null-Byte (`\x00`) im Python-Code erkannt. | Binäre/korrupte Eingaben entfernen und nur gültigen UTF-8-Quelltext übergeben. |
| `SEC001` | `error` | Python-Code hat ungültige Syntax und kann nicht per AST sicherheitsgeprüft werden. | Syntaxfehler zuerst über den Qodely-Cheap-Validator/Transpiler beheben. |
| `SEC010` | `error` | Import eines strikt blockierten Moduls (z. B. `os`, `subprocess`, `socket`, `ctypes`, `shutil`, `importlib`, `pickle`, `urllib`, `http`, `threading`, `multiprocessing`, `tempfile`, `sqlite3` usw.). | Nur sichere Standardmodule (z. B. `math`, `json`, `datetime`, `collections`, `itertools`, `statistics`) in der Sandbox verwenden. |
| `SEC011` | `error` | Import von `sys` (z. B. über `A3` oder `F6`), während `allow_sys=False` aktiv ist. | In der Sandbox auf `sys`-abhängige Befehle (`A3`, `F6`, `J1(N"sys")`) verzichten oder Code außerhalb der Sandbox nach Prüfung ausführen. |
| `SEC012` | `warning` | Eingeschränkter Import von `sys` bei explizit gesetztem `allow_sys=True`. | Nur Warnung; sensible `sys`-Attribute bleiben weiterhin über `SEC014` blockiert. |
| `SEC013` | `error` | Relativer Import (`from .x import y`). | Nur absolute, sichere Modulnamen verwenden. |
| `SEC014` | `error` | Import oder Zugriff auf geschützte `sys`- oder Laufzeitattribute (`modules`, `_getframe`, `_current_frames`, `settrace`, `setprofile`, `addaudithook`, `meta_path`, `executable` usw.). | Auf Laufzeit-Introspektion und Audit-Hook-Manipulation verzichten. |
| `SEC020` | `error` | Aufruf oder Referenz eines blockierten Builtins (`eval`, `exec`, `compile`, `__import__`, `globals`, `locals`, `breakpoint`, `vars`, `getattr`, `setattr`, `delattr`, `memoryview`) oder `io.open_code`. | Direkte Attributzugriffe (`M3`/`M4`) statt dynamischer Reflexion (`M9`/`M10`) nutzen; keine dynamische Codeausführung verwenden. |
| `SEC021` | `error` | Dynamische Klassenerzeugung über 3-Argument-`type(name, bases, dict)`. | Reguläre Klassendefinitionen mit `M1` verwenden; `A9` (`type(val)`) mit 1 Argument bleibt erlaubt. |
| `SEC030` | `error` | Zugriff auf geschützte Dunder-Namen (`__builtins__`, `__loader__`, `__spec__`, `__file__`, `__import__`, `__package__`, `__cached__`). | Interne Python-Namensräume nicht direkt referenzieren. |
| `SEC031` | `error` | Zugriff auf gefährliche Dunder- oder Frame-Attribute (`__subclasses__`, `__builtins__`, `__globals__`, `__code__`, `__class__`, `__bases__`, `__mro__`, `__dict__`, `tb_frame`, `f_globals`, `f_builtins` usw.). | Keine Frame- oder Klassen-Introspektion verwenden. |
| `SEC040` | `error` | Dateizugriff über `open()`, `io.open()` oder `io.FileIO()` bei `allow_file_ops=False`. | Für reguläre Dateioperationen (Klasse `H`) explizit `--allow-file-ops` (CLI) bzw. `allow_file_ops=True` aktivieren — Zugriffe bleiben auf das temporäre Sandbox-Verzeichnis beschränkt. |
| `SEC041` | `error` | Statisches Dateipfad-Literal außerhalb des erlaubten Sandbox-Verzeichnisses (absoluter Pfad `/etc/...`, Home-Präfix `~`, Parent-Traversal `..`, Windows-Laufwerk `C:`) bei `allow_file_ops=True`. | Ausschließlich relative Pfade innerhalb des Arbeitsverzeichnisses nutzen (z. B. `N"daten.txt"` oder `N"unterordner/ausgabe.txt"`). |
| `SEC042` | `error` | Aufruf von `pathlib.Path`-Dateisystemmethoden (`.read_text()`, `.write_text()`, `.unlink()`, `.mkdir()`, `.open()`, `.rename()`, `.replace()`, `.glob()` usw.) bei `allow_file_ops=False`. | Entweder auf Dateioperationen verzichten oder `--allow-file-ops` für isolierte Sandbox-Dateizugriffe aktivieren. |
| `SEC043` | `error` | Aufruf von `.symlink_to()` oder `.hardlink_to()`. | Symlinks und Hardlinks sind in der Sandbox auch bei `allow_file_ops=True` aus Sicherheitsgründen strikt verboten. |

---

## 6. AI-Mode-Diagnosen (`AI001`–`AI004`)

Diese Codes stammen aus `AIModeService.generate()` (`src/qodely_cheap/ai_mode/service.py`). Schlägt im Anschluss die deterministische Übersetzung fehl, gibt `AIGenerationResult.diagnostics` direkt die zugrundeliegenden `LEX*`-, `PAR*`-, `VAL*`- oder `TRP001`-Codes zurück.

| Code | Schweregrad | Ursache | Lösung |
|---|---|---|---|
| `AI001` | `error` | Leere Aufgabenbeschreibung (Prompt ist leer oder besteht nur aus Leerzeichen). | Eine konkrete Aufgabenbeschreibung angeben, z. B. `qodely-cheap ai "Berechne die Summe von 1 bis 10"`. |
| `AI002` | `error` | Sicherheits-Vorprüfung (`validate_safe_ai_output`) hat rohe oder extrahierte KI-Ausgabe blockiert (`security_blocked=True`): z. B. direkter Python-Bypass (`import`, `def`, `class`, `eval()`, `os.system`, Dunder-Zugriff), Null-Byte, Steuerzeichen oder Ausgabe `> 20000` Zeichen. | Prompt klarer auf Qodely-Cheap-Aufgabe formulieren oder geeigneteres Modell wählen. Ein direkter Python-Bypass wird bewusst niemals akzeptiert. |
| `AI003` | `error` | KI-Provider- oder Konfigurationsfehler (`AIProviderError`): z. B. Ollama nicht erreichbar (`http://localhost:11434`), fehlender API-Key in `QODELY_AI_API_KEY`, HTTP 401/403, Netzwerk-Timeout oder ungültiges Antwort-JSON. | Provider-Einstellungen/Dienst prüfen (`ollama serve`, `QODELY_AI_API_KEY`, `--base-url`), alternativ `--provider mock` oder den offline-fähigen Human Mode verwenden. |
| `AI004` | `error` | KI hat nach Entfernung optionaler Markdown-Codeblöcke keinen Qodely-Cheap-Code zurückgegeben. | Aufgabenbeschreibung präzisieren oder anderes Modell testen. |

---

## 7. Weitere Laufzeit- & Exportmeldungen

- **Exportfehler (`ExportResult.error`):**
  - Datei existiert bereits und `overwrite=False` → `--overwrite` bzw. `overwrite=True` nur bewusst setzen.
  - Ungültiger Dateiname oder Path Traversal (`..`, `/`, `\`, Ausbruch aus `base_dir`) → sicheren Dateinamen mit Buchstaben, Ziffern, `_`, `-`, `.` wählen.
  - Python-Syntaxfehler im zu exportierenden Code → zuerst fehlerfrei transpilieren.
- **Sandbox-Timeout (`SandboxResult.timed_out = True`):**
  - Programm überschreitet `timeout_seconds` (Standard `2.0s`, CLI-Exit-Code `124`) → Endlosschleifen prüfen oder bei legitimer Laufzeit `--timeout` erhöhen.
- **Nicht implementierter Sprachmodus (Studio HTTP `400`):**
  - Auswahl von `csharp`, `cpp` oder `javascript` wird klar abgewiesen, da in `v0.1.0` ausschließlich `python` implementiert ist.
