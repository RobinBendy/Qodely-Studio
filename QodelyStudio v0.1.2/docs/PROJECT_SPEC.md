# Qodely-Cheap — Projektspezifikation (`PROJECT_SPEC.md`)

> **Version:** 0.1.0-phase1  
> **Status:** Phase 1 — Projektanalyse und Planung (offene Syntaxentscheidungen warten auf Entwicklerbestätigung)  
> **Verantwortlich:** Chief Orchestrator & Language Architect  
> **Entscheidungspriorität:** Bestätigte Entwicklerentscheidungen > Offizielle Spezifikation (Master-Prompt) > Architekturentscheidungen > Orchestrator-Vorschläge > Subagent-Vorschläge

---

## 1. Grundkonzept (Bestätigt)

**Qodely-Cheap** ist ein kompaktes, deterministisches Code-Übersetzungssystem.

- **Langfristige Zielmodi (4 getrennte Modi):**
  1. Python (**einziger aktueller Entwicklungsfokus**)
  2. C# *(architektonisch vorbereitet, nicht implementiert)*
  3. C++ *(architektonisch vorbereitet, nicht implementiert)*
  4. JavaScript *(architektonisch vorbereitet, nicht implementiert)*
- Jeder Sprachmodus besitzt langfristig eigene Abkürzungen, Befehlsklassen, Syntaxregeln, Parameterdefinitionen, Übersetzungsregeln und eine eigene Dokumentation.
- **Determinismus:** Identischer Qodely-Cheap-Quellcode erzeugt immer exakt denselben Python-Code. Keine KI in der Übersetzungspipeline.
- **Export:** Erzeugter Python-Code wird als normale `.py`-Datei (UTF-8, Schutz vor unbeabsichtigtem Überschreiben) exportiert.
- **Kein QIR:** Eine universelle Zwischensprache (QIR) ist nicht erforderlich.
- **Schematisches Beispiel (aus Master-Prompt):**
  - Qodely-Cheap: `F1(N"Hallo Welt")`
  - Python: `print("Hallo Welt")`

---

## 2. Verbindliche Syntaxregeln (Bestätigt — dürfen nicht geändert werden)

### 2.1 Namen und Text (`N"..."`)
- `N"Robin"` steht für einen Namen beziehungsweise Text.
- `N` ist ausschließlich für Namen und Text vorgesehen.
- Zahlen dürfen **nicht** mit `N` dargestellt werden.
- Die Schreibweise `N"..."` muss exakt erhalten bleiben (keine Umwandlung in `N(Robin)`, `N1` o. Ä.).
- **Offener Klärungspunkt (`OQ-001`):** Eindeutige Unterscheidung zwischen Textliteral (`"Robin"`) und Variablen-/Bezeichnerreferenz (`robin`) bei `N"..."`.

### 2.2 Zahlen
- Zahlen werden direkt als numerische Werte angegeben.
- Benötigt ein Befehl einen Zahlenwert, steht dieser in Klammern, z. B. `A1(10)`.

### 2.3 Befehlsstruktur
- Befehle bestehen aus Buchstabenklassen (`N` sowie `A`–`M`) und Nummern, z. B. `A1`, `B3`, `C12`, `F1`.
- Jeder Befehl benötigt eine eindeutige Bedeutung, feste Parametersignatur, erlaubte Datentypen, Fehlerbedingungen, Doku-Beispiel und Tests.
- **Verbot:** Keine endgültigen Parameterstrukturen oder Block-Syntaxen ohne Entwicklerbestätigung festlegen.

---

## 3. Befehlsklassen (Arbeitsentwurf aus Master-Prompt)

| Klasse | Aufgabenbereich | Status |
|---|---|---|
| `N` | Namen und Text | Grundregel `N"..."` bestätigt; Text vs. Bezeichner offen (`OQ-001`) |
| `A` | Allgemeine Befehle | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `B` | Variablen und Datentypen | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `C` | Bedingungen (`if` / `elif` / `else`) | Arbeitsentwurf — Blocksyntax offen (`OQ-002`) |
| `D` | Schleifen (`for` / `while`) | Arbeitsentwurf — Blocksyntax offen (`OQ-002`) |
| `E` | Funktionen (`def` / `return` / Aufrufe) | Arbeitsentwurf — Blocksyntax offen (`OQ-002`) |
| `F` | Ein- und Ausgabe (`print`, `input`, Formatierung) | Arbeitsentwurf — `F1(N"...")` schematisch genannt |
| `G` | Listen und Sammlungen (`list`, `dict`, `set`, `tuple`) | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `H` | Dateien (Lesen/Schreiben mit Sandbox-Schutz) | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `I` | Fehlerbehandlung (`try` / `except` / `finally` / `raise`) | Arbeitsentwurf — Blocksyntax offen (`OQ-002`) |
| `J` | Module und Importe (`import`, `from ... import`) | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `K` | Mathematik (Arithmetik, `math`-Funktionen) | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `L` | Logik (Vergleiche, Boolesche Operatoren) | Arbeitsentwurf — Detailbefehle in Phase 2 |
| `M` | Klassen und Objekte (`class`, Attribute, Methoden) | Arbeitsentwurf — Blocksyntax offen (`OQ-002`) |

---

## 4. Eingabemodi & Verbindliche Pipeline (Bestätigt)

- **Human Mode:** Direkte Eingabe von Qodely-Cheap-Code (Editor, Syntax-Highlighting, Autocomplete, Fehlererkennung, Doku-Zugriff, Python-Vorschau, `.py`-Export). Muss vollständig ohne KI-Konfiguration funktionieren.
- **AI Mode:** Natürliche Aufgabenbeschreibung → KI (mit Zugriff auf Doku, Befehlsregister, Syntaxregeln, Beispiele) → **Qodely-Cheap-Code** → Parser → Validator → Python-Transpiler → `.py`-Datei.
  - Die KI darf niemals direkten Python-Code am Transpiler vorbei liefern.
  - Unterstützt langfristig API-Anbindung und lokales Ollama; API-Keys niemals im Quellcode.
  - KI-Ausgaben werden stets als nicht vertrauenswürdig behandelt.

---

## 5. Sicherheits- & Qualitätsanforderungen (Bestätigt)

- Generierter Python-Code wird niemals ungeprüft ausgeführt; Ausführung nur in isolierter Sandbox mit Dateisystem-/Netzwerk- und Laufzeitbegrenzung.
- Keine unsicheren Shell-Aufrufe; ungültige Eingaben dürfen Parser/Validator/App nicht zum Absturz bringen.
- Tests mit `pytest`: neben String-Prüfung auch `ast.parse`, `compile`, isolierte Ausführungstests und Fehlerfalltests für jeden einzelnen Befehl.
- **Definition of Done:** Vollständiger, getesteter End-to-End-Betrieb (Einlesen, Validieren, Transpilieren, Fehlerdiagnose, gültiger Python-Code, `.py`-Export, Human Mode, AI Mode über denselben Übersetzungsweg, synchrone Doku + JSON-Register, grüne Testsuite).
