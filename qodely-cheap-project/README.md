# Qodely-Cheap

> **Kompaktes, streng deterministisches Code-Übersetzungssystem (Python-, JavaScript- & Java-Modus)** — mit **Human Mode**, **AI Mode**, isolierter **Python-Sicherheits-Sandbox** und **Qodely Studio**.

**Version:** `0.1.1` · **Lizenz:** **Closed-Source / Proprietary (`All Rights Reserved`)** · **Python:** `>= 3.11`

---

## Projektüberblick & Sprachmodi

**Qodely-Cheap** übersetzt kompakten, klar strukturierten Qodely-Cheap-Quellcode (`.qc`) **ohne universelle Zwischensprache (kein QIR)** und **zu 100 % deterministisch** über `Lexer → Parser → AST → Validator → Transpiler` in regulären, lesbaren Zielcode (`.py`, `.js`, `.java`).

| Sprachmodus | Dateiendung | Status | Hinweis |
|---|---|---|---|
| **Python** (`python`) | `.py` | **Aktiv (`v0.1.1`)** | Vollständig implementiert (131 Befehle, Klassen `N` und `A`–`M`) + isolierte Sandbox |
| **JavaScript** (`javascript`) | `.js` | **Aktiv (`v0.1.1-js`)** | Eigenständiger ES2022+-Modus (87 Befehle, Klassen `N` und `A`–`M`) |
| **Java** (`java`) | `.java` | **Aktiv (`v0.1.1-java`)** | Eigenständiger Java-17/21-Modus (103 Befehle, Klassen `N` und `A`–`M`) |
| **C#** (`csharp`) | `.cs` | Geplant (nicht implementiert) | Architektonisch über `LanguageMode` vorbereitet |
| **C++** (`cpp`) | `.cpp` | Geplant (nicht implementiert) | Architektonisch über `LanguageMode` vorbereitet |

---

## Kernfunktionen

- **Human Mode (100 % offline):** Direkte Eingabe von Qodely-Cheap-Code über `.qc`-Dateien, `stdin` oder Qodely Studio — funktioniert vollständig ohne KI, Internet oder API-Keys.
- **Deterministischer Python-Transpiler:** Kein Regex-Ersetzen, keine KI in der Übersetzung. Gleicher Qodely-Cheap-Code liefert immer zeichenidentischen, `ast.parse`-geprüften Python-Code inkl. automatischer, deduplizierter Imports (`math`, `time`, `sys`, `pathlib`).
- **Single Source of Truth (`CommandRegistry`):** Alle 131 Befehle der Klassen `A`–`M` (plus Sonderklasse `N` für Namen und Text `N"..."`, niemals für Zahlen) speisen zentral Validator, JSON-Register (`docs/commands_python.json`), Markdown-Referenz (`docs/COMMAND_REFERENCE.md`), AI Mode und Qodely Studio.
- **AI Mode (`mock` / `ollama` / `api`):** Übersetzt natürliche Aufgabenbeschreibungen nach der verbindlichen Kette `Aufgabe → KI → Qodely-Cheap → Sicherheitsprüfung → Parser → Validator → Transpiler → .py`. Ein direkter Python-Bypass ist ausgeschlossen; API-Keys werden ausschließlich sicher über Umgebungsvariablen (`QODELY_AI_API_KEY`) geladen.
- **Sicherer `.py`-Export & isolierte Sandbox:** UTF-8-Dateiexport mit Überschreib- und Path-Traversal-Schutz; isolierte Ausführung per AST-Sicherheitsaudit (`SEC000`–`SEC043`), Subprozess (`python -I -S`, `shell=False`), bereinigter Umgebung, Ressourcenlimits, Timeout und CPython-Audit-Hook.
- **Qodely Studio:** Lokale Web-IDE (FastAPI + Vanilla HTML/CSS/JS) mit Syntax-Highlighting, Autocomplete, Live-Validierung, Python-Vorschau, Sandbox-Ausführung, `.py`-Export, durchsuchbarer Befehlsreferenz und AI-Mode-Integration.

---

## Kurzbeispiel

**Qodely-Cheap (`examples/01_hallo_welt.qc`):**

```text
# Beispiel 01: Hallo Welt, Variablen und Textformatierung
B1(N"name", N"Qodely-Cheap")
B1(N"version", N"0.1.0")
B1(N"begruessung", F3(N"Hallo Welt aus {} (Version {})!", name, version))

F1(begruessung)
F1(N"Grossgeschrieben:", B10(name))
```

**Deterministisch erzeugter Python-Code:**

```python
# Beispiel 01: Hallo Welt, Variablen und Textformatierung
name = "Qodely-Cheap"
version = "0.1.0"
begruessung = "Hallo Welt aus {} (Version {})!".format(name, version)
print(begruessung)
print("Grossgeschrieben:", name.upper())
```

**Ausgabe in der Sandbox:**

```text
Hallo Welt aus Qodely-Cheap (Version 0.1.0)!
Grossgeschrieben: QODELY-CHEAP
```

> **Wichtige Sprachregel:** `N"..."` steht ausschließlich für Namen (Bezeichner) und Text — niemals für Zahlen (`10`, `3.14` werden direkt geschrieben; Rohstrings `"..."` ohne `N` sind verboten).

---

## Installation

Voraussetzung: **Python 3.11+**

```bash
# Editierbare Installation (stellt das CLI-Kommando `qodely-cheap` bereit)
pip install -e .

# Optional inkl. Test-Abhängigkeiten (pytest)
pip install -e ".[dev]"
```

Ohne Installation direkt aus dem Repository ausführbar:

```bash
PYTHONPATH=src python3 -m qodely_cheap.cli --version
```

---

## Schnellstart: CLI & Qodely Studio

### CLI-Kommandos (`qodely-cheap`)

```bash
# 1. Qodely-Cheap-Datei syntaktisch & semantisch prüfen
qodely-cheap validate examples/01_hallo_welt.qc

# 2. Deterministisch in Python übersetzen (Ausgabe auf stdout)
qodely-cheap transpile examples/02_rechner_bedingungen.qc

# 3. Sicher als UTF-8 .py-Datei exportieren (mit Überschreibschutz)
qodely-cheap export examples/03_listen_schleifen_funktionen.qc -o out/statistik.py

# 4. Übersetzen und isoliert in der Sandbox ausführen
qodely-cheap run examples/04_klassen_fehlerbehandlung.qc

# 5. AI Mode (Offline-Mock standardmäßig; alternativ --provider ollama oder api)
qodely-cheap ai "Schreibe eine Funktion fuer die Fakultaet von 6" --provider mock

# 6. Befehlsreferenz (JSON & Markdown) aus der Registry synchronisieren
qodely-cheap docs

# 7. Verfügbare Sprachmodi und deren Status anzeigen
qodely-cheap modes
```

### Qodely Studio starten (Browser oder Desktop-Fenster)

```bash
# Als lokaler Server (Browser)
qodely-cheap studio --host 127.0.0.1 --port 8000 --export-dir exports

# Oder direkt als Desktop-Fenster (nutzt pywebview falls installiert, sonst Edge/Chrome App-Modus)
pip install -e ".[desktop]"
qodely-studio
```

### Windows `.exe` bauen (`QodelyStudio.exe`)

Die Desktop-Anwendung bündelt Backend, das komplette Qodely-Studio-Frontend (`HTML/CSS/JS`), die Command Registry und den isolierten Sandbox-Worker in eine einzelne `QodelyStudio.exe` ohne Konsolenfenster:

- **1-Klick-Build auf Windows (CMD):** Doppelklick auf `packaging\build_exe.bat` (erzeugt `dist\QodelyStudio.exe`)
- **PowerShell-Build auf Windows:** `.\packaging\build_exe.ps1`
- **Automatischer Cloud-Build über GitHub Actions:** Der Workflow [`.github/workflows/build-windows-exe.yml`](.github/workflows/build-windows-exe.yml) baut `QodelyStudio.exe` automatisch auf `windows-latest` und stellt die fertige `.exe` als herunterladbares Artifact bereit.

### Tests ausführen

```bash
pytest
```

---

## Beispielprogramme (`examples/`)

Alle vier Beispielprogramme sind per `transpile_python` und `run_python_sandboxed` verifiziert:

| Datei | Demonstrierte Konzepte |
|---|---|
| [examples/01_hallo_welt.qc](examples/01_hallo_welt.qc) | `N"..."`-Literale, Variablen (`B1`), String-Methoden (`B10`), Formatierung & Ausgabe (`F1`, `F3`) |
| [examples/02_rechner_bedingungen.qc](examples/02_rechner_bedingungen.qc) | Arithmetik (`K1`–`K11` inkl. Auto-Import `math`), Vergleiche/Logik (`L1`–`L7`), `if`/`elif`/`else`/`ternary` (`C1`–`C4`) |
| [examples/03_listen_schleifen_funktionen.qc](examples/03_listen_schleifen_funktionen.qc) | Funktionen & Lambdas (`E1`–`E3`, `E5`, `E8`), Listen/Dicts/Comprehensions (`G1`–`G18`), `for`/`while`/`break`/`continue` (`D1`–`D5`) |
| [examples/04_klassen_fehlerbehandlung.qc](examples/04_klassen_fehlerbehandlung.qc) | Klassen, Vererbung & `super()` (`M1`–`M7`), strukturiertes `try`/`except`/`else`/`finally`/`raise` (`I1`–`I5`) |

---

## Dokumentationsübersicht

| Dokument | Inhalt |
|---|---|
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Benutzerhandbuch für Human Mode, CLI, `.py`-Export, Sandbox und Qodely Studio |
| [docs/SYNTAX_SPEC.md](docs/SYNTAX_SPEC.md) | Verbindliche lexikalische Regeln, EBNF-Grammatik und Sprachsemantik |
| [docs/COMMAND_REFERENCE.md](docs/COMMAND_REFERENCE.md) | Vollständige Befehlsreferenz aller 131 Befehle (Klassen `N` und `A`–`M`, generiert aus Registry) |
| [docs/commands_python.json](docs/commands_python.json) | Maschinenlesbares JSON-Befehlsregister für AI Mode und Qodely Studio |
| [docs/AI_MODE_GUIDE.md](docs/AI_MODE_GUIDE.md) | AI-Mode-Pipeline, Provider (`mock`/`ollama`/`api`), sichere Env-Konfiguration und Sicherheitsgrenzen |
| [docs/ERRORS_AND_VALIDATION.md](docs/ERRORS_AND_VALIDATION.md) | Vollständige Referenz aller Diagnosecodes (`LEX001`–`LEX010`, `PAR001`–`PAR010`, `VAL001`–`VAL008`, `TRP001`, `SEC*`, `AI*`) |
| [docs/DEVELOPER_GUIDE.md](docs/DEVELOPER_GUIDE.md) | Architektur (ohne QIR), `CommandRegistry`, Erweiterung um Befehle/Modi (`csharp`, `cpp`), Test- & Sicherheitsrichtlinien |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | Versionshistorie (`v0.1.0` – `v0.1.1`) |

---

## Lizenz & Richtlinien (Closed-Source / Proprietary)

**Qodely-Cheap** und **Qodely Studio (`QodelyStudio.exe`)** sind **Closed-Source / proprietäre Software (`All Rights Reserved`)** — keine Open-Source-Software. Benutzereigener `.qc`-Quellcode und deterministisch exportierter Zielcode (`.py`, `.js`, `.java`) verbleiben im Eigentum des Nutzers.

| Dokument | Inhalt |
|---|---|
| [LICENSE](LICENSE) | Proprietäre Closed-Source-Lizenz (`All Rights Reserved`) |
| [docs/policies/EULA.md](docs/policies/EULA.md) | Endbenutzer-Lizenzvertrag (UrhG § 69e, BGB §§ 305–310/521/599, UCC § 2-316, EU AI Act) |
| [docs/policies/PRIVACY_POLICY.md](docs/policies/PRIVACY_POLICY.md) | Datenschutzerklärung (DSGVO/GDPR, TDDDG/DDG, CCPA/CPRA, lokaler `0o600`-Tresor & AI-Provider) |
| [docs/policies/AI_AND_SECURITY_POLICY.md](docs/policies/AI_AND_SECURITY_POLICY.md) | AI-Mode-Governance (EU AI Act Art. 5/50), Sandbox-Grenzen (`DEC-004`/Regel 10), AUP & EU CRA |
| [docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md](docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md) | Geheimhaltung (`GeschGehG`, `DTSA 18 U.S.C. § 1833(b)`) & Urheberrechts-Einräumung (`UrhG §§ 29/31a/69b`) |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Geprüfte Drittanbieter- & OSS-Attributionsliste für `QodelyStudio.exe` (0 GPL/AGPL-Laufzeitabhängigkeiten) |
