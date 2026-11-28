# Qodely-Cheap — Benutzerhandbuch (`USER_GUIDE.md`)

> **Version:** `0.1.0`  
> **Aktiver Sprachmodus:** Python (`python`, 131 Befehle in Klassen `A`–`M` + Literalklasse `N`)  
> **Offline-Garantie:** Der Human Mode (CLI, Transpiler, Exporter, Sandbox und Qodely Studio) arbeitet vollständig offline und benötigt keinerlei KI-Konfiguration oder API-Keys.

Dieses Handbuch führt durch die praktische Nutzung von Qodely-Cheap über die Kommandozeile (CLI), den Human Mode, den sicheren `.py`-Export, die Sandbox-Ausführung und **Qodely Studio**.

---

## 1. Installation & Einrichtung

Voraussetzung ist **Python 3.11 oder neuer** (empfohlen: Python 3.12).

### Editierbare Installation (empfohlen)

```bash
pip install -e .
```

Mit Entwicklerabhängigkeiten (`pytest`):

```bash
pip install -e ".[dev]"
```

Nach der Installation steht das Kommando `qodely-cheap` direkt zur Verfügung. Alternativ lässt sich die CLI jederzeit ohne Paketinstallation direkt aus dem Repository aufrufen:

```bash
PYTHONPATH=src python3 -m qodely_cheap.cli --version
```

---

## 2. Human Mode — Grundregeln der Sprache

Im **Human Mode** schreibst du Qodely-Cheap-Code direkt selbst (in `.qc`-Dateien, über `stdin` oder in Qodely Studio). Die wichtigsten Regeln im Überblick (vollständige Spezifikation: [SYNTAX_SPEC.md](SYNTAX_SPEC.md), alle 131 Befehle: [COMMAND_REFERENCE.md](COMMAND_REFERENCE.md)):

| Element | Schreibweise | Beispiel | Hinweis |
|---|---|---|---|
| Befehle | `<Klasse><Nummer>` (`A`–`M`, ab `1`) | `F1(...)`, `B1(...)`, `K1(2, 3)` | Großbuchstabe + positive Ganzzahl ohne führende Null |
| Namen & Text | `N"..."` | `N"summe"`, `N"Hallo Welt"` | **Niemals** für Zahlen; Rohstrings `"..."` sind verboten |
| Zahlen | Direkt numerisch | `0`, `42`, `-5`, `3.14` | Niemals in `N"..."` kapseln |
| Booleans & `None` | Direkt | `True`, `False`, `None` | Exakte Groß-/Kleinschreibung |
| Variablenlesen | Kleinbuchstaben / `_` | `x`, `summe`, `self` | In Ausdrucksposition ohne `N"..."` |
| Blöcke | `{ ... }` | `C1(L3(x, 0)) { F1(x) }` | Für `if`/`elif`/`else`, `for`/`while`, `def`, `class`, `try`, `with` |
| Kommentare | `# ...` | `# Berechnung` | Werden 1:1 in die Python-Ausgabe übernommen |

### Schnelles Beispiel

```text
B1(N"name", N"Ada")
B1(N"alter", 28)
C1(L4(alter, 18)) {
    F1(F3(N"{} ist volljaehrig.", name))
} C3 {
    F1(F3(N"{} ist minderjaehrig.", name))
}
```

Deterministisches Python-Ergebnis:

```python
name = "Ada"
alter = 28
if alter >= 18:
    print("{} ist volljaehrig.".format(name))
else:
    print("{} ist minderjaehrig.".format(name))
```

---

## 3. Bedienung per Kommandozeile (CLI)

Alle verfügbaren Unterbefehle von `qodely-cheap`:

### 3.1 Sprachmodi prüfen (`modes`)

```bash
qodely-cheap modes
```

Zeigt alle vorgesehenen Sprachmodi und deren Status (`python` ist **AKTIV**; `csharp`, `cpp` und `javascript` sind **GEPLANT** / nicht implementiert).

### 3.2 Code prüfen (`validate`)

Prüft eine `.qc`-Datei (oder `-` für `stdin`) durch Lexer, Parser und Validator, ohne Python-Code auszugeben:

```bash
qodely-cheap validate examples/01_hallo_welt.qc
```

Über `stdin`:

```bash
printf 'F1(N"Hallo Welt")\n' | qodely-cheap validate -
```

Bei Fehlern werden Diagnosecodes mit Zeile, Spalte und Lösungshinweis auf `stderr` ausgegeben (Exit-Code `1`).

### 3.3 Deterministisch übersetzen (`transpile`)

Übersetzt Qodely-Cheap-Code in gültigen, `ast.parse`-geprüften Python-Code und gibt ihn auf `stdout` aus:

```bash
qodely-cheap transpile examples/02_rechner_bedingungen.qc
```

Mit optionalem direktem Export in eine `.py`-Datei:

```bash
qodely-cheap transpile examples/02_rechner_bedingungen.qc -o out/rechner.py
```

Bestehende Zieldatei bewusst überschreiben:

```bash
qodely-cheap transpile examples/02_rechner_bedingungen.qc -o out/rechner.py --overwrite
```

### 3.4 Sicher als `.py`-Datei exportieren (`export`)

Übersetzt eine `.qc`-Datei und speichert den validierten Python-Code als UTF-8 `.py`-Datei:

```bash
qodely-cheap export examples/03_listen_schleifen_funktionen.qc -o out/statistik.py
```

**Schutzmechanismen beim Export:**
- **Überschreibschutz:** Existiert die Zieldatei bereits, bricht der Export ohne `--overwrite` sicher ab.
- **UTF-8 & `.py`-Endung:** Endungen werden bei Bedarf automatisch auf `.py` normalisiert; Dateien werden immer sauber UTF-8-kodiert gespeichert.
- **Syntaxgarantie:** Vor dem Schreiben prüft `export_python_file()` den Code noch einmal per `ast.parse`.
- **Path-Traversal-Schutz:** Bei aktiviertem Zielverzeichnis (`base_dir`, z. B. in Qodely Studio) werden Ausbrüche über `..` oder Pfadtrenner strikt abgewiesen.

### 3.5 Isoliert in der Sandbox ausführen (`run`)

Übersetzt eine `.qc`-Datei und führt den erzeugten Python-Code anschließend in der **Qodely-Cheap-Sandbox** aus:

```bash
qodely-cheap run examples/04_klassen_fehlerbehandlung.qc
```

Optionen:
- `--timeout <SEKUNDEN>` — Zeitlimit für die Ausführung (Standard: `2.0`).
- `--allow-file-ops` — Erlaubt Dateioperationen (z. B. Klasse `H`) **ausschließlich innerhalb des temporären Sandbox-Arbeitsverzeichnisses**. Standardmäßig (`False`) sind Dateioperationen komplett blockiert.

**Exit-Codes von `qodely-cheap run`:**

| Exit-Code | Bedeutung |
|---|---|
| `0` | Erfolgreich transpiliert und ohne Fehler in der Sandbox ausgeführt |
| `1` | Syntax-/Validierungsfehler oder Python-Laufzeitfehler |
| `2` | Ausführung vorab durch die Sicherheitsrichtlinie (AST-Audit) blockiert |
| `124` | Ausführung wegen Zeitüberschreitung (`--timeout`) abgebrochen |

### 3.6 AI Mode über die CLI (`ai`)

Erzeugt aus einer natürlichen Aufgabenbeschreibung Qodely-Cheap-Code und übersetzt ihn über dieselbe deterministische Pipeline in Python:

```bash
qodely-cheap ai "Gib Hallo Welt aus" --provider mock
```

Mit direktem `.py`-Export:

```bash
qodely-cheap ai "Berechne Summe" --provider mock -o out/ai_ergebnis.py
```

Alle Details zu Providern (`mock`, `ollama`, `api`), Umgebungsvariablen und Sicherheitsgrenzen findest du im [AI_MODE_GUIDE.md](AI_MODE_GUIDE.md).

### 3.7 Befehlsdokumentation aus Registry generieren (`docs`)

Erzeugt die menschliche Markdown-Referenz und das maschinenlesbare JSON-Register neu aus der `CommandRegistry`:

```bash
qodely-cheap docs
# oder mit eigenen Pfaden:
qodely-cheap docs --json-out docs/commands_python.json --md-out docs/COMMAND_REFERENCE.md
```

---

## 4. Sandbox-Ausführung verstehen

Generierter Python-Code wird von Qodely-Cheap **niemals ungeprüft** ausgeführt. `qodely-cheap run` (und die Ausführungsvorschau in Qodely Studio) durchläuft immer sieben Schutzstufen:

1. **Statischer AST-Sicherheitsaudit (`audit_python_code`):** Blockiert gefährliche Module (`os`, `subprocess`, `socket`, `ctypes`, `pickle`, `importlib` usw.), Builtins (`eval`, `exec`, `compile`, `__import__`, `getattr`, `setattr`, `delattr`, `globals`, `locals`), Dunder-/Frame-Zugriffe (`__subclasses__`, `__globals__`, `f_builtins` usw.) und standardmäßig Dateioperationen.
2. **Isolierter Subprozess:** Startet Python mit `-I -S` und `shell=False`.
3. **Bereinigte Prozessumgebung:** Übergibt nur minimale Standardvariablen (`LANG`, `PYTHONUTF8`, temporäres `HOME`/`TMPDIR`) — keinerlei API-Keys oder Host-Secrets.
4. **Temporäres Arbeitsverzeichnis:** Jeder Lauf erhält ein frisches `TemporaryDirectory`, das danach automatisch gelöscht wird.
5. **Ressourcenlimits (Linux/POSIX):** Begrenzung von CPU-Zeit, virtuellem Speicher (`512 MiB`), maximaler Dateigröße (`1 MiB`), offenen Dateien (`64`) und Core-Dumps (`0`).
6. **CPython-Audit-Hook & gehärtete Builtins:** Zusätzliche Laufzeitkontrolle im Kindprozess gegen Ausbruchsversuche.
7. **Timeout & Ausgabebegrenzung:** Abbruch nach `--timeout`, Begrenzung von `stdout`/`stderr` auf `32768` Bytes sowie automatische Secret-Redaktion.

---

## 5. Qodely Studio (lokale Web-IDE)

**Qodely Studio** ist die lokale Browser-IDE für Qodely-Cheap auf Basis von FastAPI und Vanilla HTML/CSS/JS.

### Starten

```bash
qodely-cheap studio
```

Mit angepasstem Host, Port oder Export-Ordner:

```bash
qodely-cheap studio --host 127.0.0.1 --port 8000 --export-dir exports
```

Öffne anschließend im Browser: `http://127.0.0.1:8000`

### Funktionsumfang von Qodely Studio

- **Human Mode (Standard, 100 % offline):**
  - Code-Editor mit Zeilennummern, Syntax-Highlighting für Qodely-Cheap (`A`–`M`, `N"..."`, Zahlen, Kommentare, Blöcke) und Autocomplete aus der Live-Command-Registry.
  - Live-Validierung mit exakter Anzeige von Diagnosecode, Zeile, Spalte und Lösungshinweis.
  - Deterministische Python-Live-Vorschau direkt neben dem Qodely-Cheap-Quelltext.
  - Sichere Sandbox-Ausführungsvorschau mit Anzeige von `stdout`, `stderr`, Laufzeit und eventuellen Sicherheitsbefunden.
  - Direkter `.py`-Dateiexport in den konfigurierten `--export-dir`-Ordner (mit Path-Traversal- und Überschreibschutz).
- **Durchsuchbare Befehlsdokumentation:** Zugriff auf alle 131 Befehle (Klassen `N` und `A`–`M`) direkt aus der `CommandRegistry`.
- **Modusauswahl:** Zeigt alle vier Sprachmodi transparent an — **Python** ist aktiv nutzbar; **C#**, **C++** und **JavaScript** sind klar als „Geplant (nicht implementiert)“ gekennzeichnet.
- **AI Mode Integration:** Aufgabenbeschreibung eingeben, Provider wählen (`mock`, `ollama`, `api`), generierten Qodely-Cheap-Code prüfen und über exakt dieselbe deterministische Pipeline in Python übersetzen.

---

## 6. Mitgelieferte Beispielprogramme testen

Im Ordner `examples/` liegen vier geprüfte Beispielprogramme:

```bash
qodely-cheap run examples/01_hallo_welt.qc
qodely-cheap run examples/02_rechner_bedingungen.qc
qodely-cheap run examples/03_listen_schleifen_funktionen.qc
qodely-cheap run examples/04_klassen_fehlerbehandlung.qc
```

Um den erzeugten Python-Code eines Beispiels anzusehen:

```bash
qodely-cheap transpile examples/04_klassen_fehlerbehandlung.qc
```
