# Qodely-Cheap — AI-Mode-Dokumentation (`AI_MODE_GUIDE.md`)

> **Version:** `0.1.0`  
> **Aktiver Sprachmodus:** Python (`python`, 131 Befehle)  
> **Architekturregel:** Die KI erzeugt **ausschließlich Qodely-Cheap-Code**. Sie darf niemals direkten Python-Code am deterministischen Transpiler vorbeiliefern.

Dieses Dokument erklärt Funktionsweise, Provider (`mock`, `ollama`, `api`), sichere Konfiguration über Umgebungsvariablen, Offline-Unabhängigkeit des Human Mode und alle Sicherheitsgrenzen des AI Mode.

---

## 1. Verbindliche AI-Mode-Pipeline

Im AI Mode wird eine natürliche Aufgabenbeschreibung (Deutsch oder Englisch) über genau dieselbe deterministische Übersetzungskette verarbeitet wie im Human Mode:

```text
Natürliche Aufgabenbeschreibung (Prompt)
  └─▶ 1. Kontextaufbau (context_builder.py)
         System-Prompt direkt aus CommandRegistry.to_json_dict()
         (alle 131 Befehle, verbindliche Syntaxregeln, Few-Shot-Beispiele)
        └─▶ 2. KI-Provider (providers.py: mock | ollama | api)
               liefert rohe Qodely-Cheap-Ausgabe
              └─▶ 3. Code-Extraktion & Sicherheits-Vorprüfung
                     extract_qodely_code() + validate_safe_ai_output()
                     (Größenlimit, Null-Bytes, Steuerzeichen, Python-Bypass-Erkennung)
                    └─▶ 4. Deterministische Übersetzungspipeline (pipeline.py)
                           Lexer → Parser → AST → Validator → Python-Transpiler → ast.parse
                          └─▶ 5. Validierter Python-Code (optional sicherer .py-Export)
```

### Garantien dieser Pipeline

- **Kein Python-Bypass:** Gibt ein KI-Modell direkten Python-Code (z. B. `import ...`, `def ...`, `class ...`, `eval(...)`) zurück, wird dieser noch vor dem Lexer mit Fehlercode `AI002` (`security_blocked=True`) abgewiesen.
- **Kein ungeprüfter Code:** Selbst syntaktisch scheinbar korrekter Qodely-Cheap-Code muss vollständig durch Lexer, Parser, Validator und Transpiler inkl. `ast.parse` bestehen. Schlägt eine Stufe fehl, wird kein Python-Code freigegeben und alle Diagnosen werden transparent zurückgeliefert.
- **Keine automatische Ausführung:** Der AI Mode erzeugt und übersetzt Code, führt ihn aber niemals stillschweigend aus. Eine Ausführung erfolgt nur explizit durch den Benutzer über die isolierte Sandbox.

---

## 2. Unterstützte KI-Provider

Alle HTTP-Provider nutzen ausschließlich die Python-Standardbibliothek (`urllib.request`) ohne zusätzliche SDK-Abhängigkeiten.

### 2.1 `mock` — Deterministischer Offline-Mock-Provider (Standard)

- **Klasse:** `MockAIProvider`
- **Zweck:** Sofort nutzbarer Offline-Betrieb für Tests, Demos und CI ohne Ollama oder API-Key.
- **Funktion:** Erkennt typische deutsche und englische Aufgaben (z. B. Begrüßung/Hallo Welt, Addition, Bedingungen gerade/ungerade, Schleifen/Summe `1..n`, Funktionen, Fakultät, Listen/Sortieren/Durchschnitt, Klassen/Rechner, Fehlerbehandlung `try`/`except`) und erzeugt deterministisch gültigen, sandbox-lauffähigen Qodely-Cheap-Code.

```bash
qodely-cheap ai "Schreibe eine Funktion fuer die Fakultaet von 6" --provider mock
```

### 2.2 `ollama` — Lokales LLM via Ollama

- **Klasse:** `OllamaProvider`
- **Endpunkte:** `POST {base_url}/api/chat` (Codegenerierung), `GET {base_url}/api/tags` (Verbindungstest)
- **Standard-URL:** `http://localhost:11434`
- **Standard-Modell:** `qwen2.5-coder:7b`
- **Vorteil:** Vollständig lokal, keine Datenübertragung an externe Cloud-APIs, kein API-Key erforderlich.

Voraussetzung: Lokaler Ollama-Dienst läuft (`ollama serve`) und das gewünschte Modell ist geladen (z. B. `ollama pull qwen2.5-coder:7b`).

```bash
qodely-cheap ai "Sortiere eine Liste und berechne den Durchschnitt" \
  --provider ollama \
  --model qwen2.5-coder:7b \
  --base-url http://localhost:11434
```

### 2.3 `api` — OpenAI-kompatible HTTP-API

- **Klasse:** `OpenAICompatibleAPIProvider`
- **Endpunkte:** `POST {base_url}/chat/completions` (Codegenerierung), `GET {base_url}/models` (Verbindungstest)
- **Standard-URL:** `https://api.openai.com/v1`
- **Standard-Modell:** `gpt-4o-mini`
- **Authentifizierung:** `Authorization: Bearer <API_KEY>` (gelesen aus Umgebungsvariable `QODELY_AI_API_KEY` oder aus einer per `QODELY_AI_API_KEY_ENV` benannten Variable).

```bash
export QODELY_AI_API_KEY="dein-geheimer-api-schluessel"
qodely-cheap ai "Erstelle eine Klasse Konto mit Einzahlen und Abheben" \
  --provider api \
  --model gpt-4o-mini
```

Andere OpenAI-kompatible Endpunkte (z. B. lokale Gateways oder Drittanbieter) lassen sich über `--base-url` bzw. `QODELY_AI_BASE_URL` anbinden.

---

## 3. Sichere Konfiguration über Umgebungsvariablen

**Sicherheitsregel:** API-Keys werden **niemals** im Quellcode, in Konfigurationsdateien des Repositories oder in `AIConfig.to_public_dict()` gespeichert bzw. ausgegeben.

| Umgebungsvariable | Standardwert | Beschreibung |
|---|---|---|
| `QODELY_AI_PROVIDER` | `mock` | Aktiver Provider: `mock`, `ollama` oder `api` |
| `QODELY_AI_MODEL` | `qwen2.5-coder:7b` (`ollama`/`mock`) bzw. `gpt-4o-mini` (`api`) | Zielmodell des Providers |
| `QODELY_AI_BASE_URL` | `http://localhost:11434` (`ollama`) bzw. `https://api.openai.com/v1` (`api`) | Basis-URL des HTTP-Endpunkts |
| `QODELY_AI_API_KEY` | *(nicht gesetzt)* | Standard-Umgebungsvariable für den API-Schlüssel |
| `QODELY_AI_API_KEY_ENV` | `QODELY_AI_API_KEY` | Optionaler alternativer Name der Env-Variable, aus der der Key gelesen wird |
| `QODELY_AI_TIMEOUT_SECONDS` | `30.0` | Netzwerk-Timeout in Sekunden (`> 0`) |
| `QODELY_AI_TEMPERATURE` | `0.0` | Sampling-Temperatur (`0.0` bis `2.0`; `0.0` empfohlen für reproduzierbare Ergebnisse) |

### Beispiel-Konfiguration (Linux/macOS)

```bash
export QODELY_AI_PROVIDER="api"
export QODELY_AI_BASE_URL="https://api.openai.com/v1"
export QODELY_AI_MODEL="gpt-4o-mini"
export QODELY_AI_API_KEY="sk-..."

qodely-cheap ai "Addiere 15 und 27 und gib das Ergebnis aus" -o out/summe.py
```

In **Qodely Studio** kann für den `api`-Provider optional auch ein temporärer Sitzungs-API-Key (`api_key_override`) pro Anfrage übergeben werden; dieser wird weder auf Platte gespeichert noch über `GET /api/ai/config` im Klartext zurückgegeben (stattdessen liefert `to_public_dict()` lediglich `"api_key_configured": true/false`).

---

## 4. Offline-Unabhängigkeit des Human Mode

Der **Human Mode** ist architektonisch und zur Laufzeit vollständig vom AI Mode entkoppelt:

- `qodely-cheap validate`, `transpile`, `export`, `run`, `docs`, `modes` sowie alle Human-Mode-Endpunkte in Qodely Studio (`/api/transpile`, `/api/validate`, `/api/run`, `/api/export`, `/api/docs/commands`, `/api/examples`) funktionieren komplett ohne Internetverbindung, ohne laufendes Ollama und ohne gesetzte `QODELY_AI_*`-Variablen.
- Ist ein externer KI-Provider nicht erreichbar (`ollama` gestoppt, Netzwerk offline, fehlender `QODELY_AI_API_KEY`), meldet der AI Mode einen klaren, redaktierten Fehler (`AI003`) ohne Absturz — der Human Mode bleibt unbeeinträchtigt nutzbar.

---

## 5. Sicherheitsgrenzen & Schutzmaßnahmen

Jede KI-Ausgabe wird grundsätzlich als **nicht vertrauenswürdig** behandelt:

1. **System-Prompt aus der Registry (`build_ai_system_prompt`):**
   - Übergibt der KI die exakten 131 Befehle, Syntaxregeln (`N"..."` niemals für Zahlen, keine Rohstrings, gültige Block- und Kettenregeln) und geprüfte Few-Shot-Beispiele direkt aus `CommandRegistry.to_json_dict()`.
2. **Strikte Vorprüfung (`validate_safe_ai_output`):**
   - Begrenzt KI-Ausgaben auf maximal `20000` Zeichen.
   - Weist Null-Bytes (`\x00`) und unerlaubte Steuerzeichen ab.
   - Erkennt und blockiert direkte Python-Bypässe außerhalb von `N"..."`-Literalen und `#`-Kommentaren: `import ...`, `from ... import`, `def ...`, `class ...`, `eval/exec/compile/__import__/globals/locals/breakpoint(...)`, `os.system`/`os.popen`/`subprocess.*` sowie Dunder-Escape-Attribute (`__subclasses__`, `__builtins__`, `__globals__`, `__code__`, `__mro__`, `__bases__`).
   - Läuft sowohl auf der rohen KI-Antwort als auch auf dem aus Markdown-Fences extrahierten Code (`extract_qodely_code`).
3. **Obligatorische Transpiler-Schranke:**
   - Nach bestandener Vorprüfung muss die Ausgabe den vollständigen `Lexer → Parser → Validator → Transpiler → ast.parse`-Durchlauf bestehen.
4. **Secret-Redaktion (`redact_secrets`):**
   - Fehlermeldungen von HTTP-Providern und Verbindungstests maskieren automatisch API-Keys (`sk-...`, `Bearer ...`, `Basic ...`, `api_key=...`, usw.) sowie explizite `api_key_override`-Werte.
5. **Isolierte Ausführung:**
   - Soll der generierte Code anschließend ausgeführt werden, geschieht dies ausschließlich explizit über `run_python_sandboxed()` mit statischem AST-Audit, Subprozess-Isolation, Ressourcenlimits und CPython-Audit-Hook.

---

## 6. Programmier-API (Python)

```python
from qodely_cheap.ai_mode import AIConfig, AIModeService

service = AIModeService(config=AIConfig(provider="mock"))
result = service.generate("Pruefe ob 14 gerade oder ungerade ist")

if result.ok and result.pipeline_result:
    print(result.qodely_code)
    print(result.pipeline_result.python_code)
else:
    print("Fehler:", result.error)
    for diag in result.diagnostics:
        print(diag.format_human())
```

Die zugehörigen Fehlercodes (`AI001`–`AI004` sowie `LEX*`, `PAR*`, `VAL*`, `TRP001`, `SEC*`) sind vollständig in [ERRORS_AND_VALIDATION.md](ERRORS_AND_VALIDATION.md) dokumentiert.
