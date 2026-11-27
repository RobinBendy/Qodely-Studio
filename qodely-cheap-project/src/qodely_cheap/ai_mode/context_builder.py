"""System-Prompt-Generator, Repair-Prompt-Builder und deterministischer Code-Extraktor für den AI Mode.

Baut den KI-Systemkontext direkt aus der Single Source of Truth
(`CommandRegistry.to_json_dict()`, `JSCommandRegistry.to_json_dict()` bzw.
`JavaCommandRegistry.to_json_dict()`), lehrt gezielt die kompakte `v0.1.1`-Syntax
(Python-, JavaScript- und Java-Modus) und erzwingt die strenge Regel, dass
KI-Modelle ausschließlich gültigen Qodely-Cheap-Code ausgeben und niemals den
deterministischen Transpiler umgehen.
"""

from __future__ import annotations

from collections.abc import Sequence
import re
from typing import Any

from qodely_cheap.modes.java.registry import (
    DEFAULT_JAVA_REGISTRY,
    JavaCommandRegistry,
)
from qodely_cheap.modes.javascript.registry import (
    DEFAULT_JS_REGISTRY,
    JSCommandRegistry,
)
from qodely_cheap.modes.python.registry import CommandRegistry, DEFAULT_REGISTRY

STRICT_OUTPUT_INSTRUCTION = (
    "Gib AUSSCHLIESSLICH gültigen Qodely-Cheap-Code aus, niemals direkten Python-Code "
    "und keine Erklärtexte."
)

STRICT_JS_OUTPUT_INSTRUCTION = (
    "Gib AUSSCHLIESSLICH gültigen Qodely-Cheap-Code (JavaScript-Modus) aus, niemals direkten "
    "JavaScript- oder Python-Code und keine Erklärtexte."
)

STRICT_JAVA_OUTPUT_INSTRUCTION = (
    "Gib AUSSCHLIESSLICH gültigen Qodely-Cheap-Code (Java-Modus) aus, niemals direkten "
    "Java-, JavaScript- oder Python-Code und keine Erklärtexte."
)

CURRENT_CODE_START_MARKER = "<<<CURRENT_CODE>>>"
CURRENT_CODE_END_MARKER = "<<<END_CURRENT_CODE>>>"

_MAX_HISTORY_TURNS = 6
_MAX_CURRENT_CODE_CHARS = 8000
_MAX_HISTORY_SNIPPET_CHARS = 320

# Fenced Markdown Codeblock (```lang\n...\n```) mit optionalem Sprach-Tag
_FENCED_CODE_BLOCK_WITH_LANG_RE = re.compile(
    r"```([^\n`]*)\n(.*?)```",
    re.DOTALL,
)

# Erkennt Zeilen, die mit einem Qodely-Cheap-Befehl (A1..M99 / a1..m99) beginnen
_QODELY_COMMAND_LINE_RE = re.compile(r"^\s*[A-Ma-m][1-9][0-9]*(?:\s*[\(\{]|\s*;?\s*$)")
# Erkennt gültige v0.1.1-Direktaufrufe / Methodenzugriffe (z. B. k.einzahlen(50) oder berechne(3, 4))
_QODELY_DIRECT_CALL_LINE_RE = re.compile(
    r"^\s*[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\s*\([^)]*\)\s*;?\s*$"
)
# Erkennt Block-Ende / Fortsetzungsklauseln (z. B. } C2(...){, } c3{, } i2(...){, })
_QODELY_BLOCK_LINE_RE = re.compile(r"^\s*\}(?:\s*[A-Ma-m][1-9][0-9]*.*)?$")
# Erkennt typische LLM-Erklärzeilen am Ende/Anfang außerhalb von Codeblöcken
_PROSE_PREFIX_RE = re.compile(
    r"^\s*(?:"
    r"hier\s+ist|hier\s+findest|dieser\s+code|das\s+programm|erklärung|erklaerung|"
    r"hinweis|beachte|ausgabe|output|ergebnis|zusammenfassung|fertig|"
    r"sure[,!:]?|here\s+is|here's|this\s+code|explanation|note:|"
    r"qodely(?:-cheap)?(?:\s+code)?\s*:|code\s*:|lösung\s*:|loesung\s*:|"
    r"[-*]\s+[A-ZÄÖÜ]"
    r")",
    re.IGNORECASE,
)

_QODELY_FENCE_TAGS: frozenset[str] = frozenset(
    {"qodely", "qodely-cheap", "qodely_cheap", "qodelycheap", "qc"}
)

# Kompakte, geprüfte v0.1.1-Beispielprogramme für den Python-Modus
_PYTHON_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (kompakte v0.1.1-Syntax)",
        "B1(a, 12)\n"
        "B1(b, 8)\n"
        "B1(summe, a + b)\n"
        'F1(N"Summe: {summe}")',
    ),
    (
        "Bedingung mit Infix-Operatoren (gerade/ungerade)",
        "B1(zahl, 7)\n"
        "C1(zahl % 2 == 0){\n"
        '    F1(N"{zahl} ist gerade")\n'
        "} C3{\n"
        '    F1(N"{zahl} ist ungerade")\n'
        "}",
    ),
    (
        "Schleife (Summe 1 bis 5)",
        "B1(gesamt, 0)\n"
        "D1(i, D3(1, 6)){\n"
        "    B2(gesamt, i)\n"
        "}\n"
        'F1(N"Gesamt: {gesamt}")',
    ),
    (
        "Funktion definieren und direkt aufrufen",
        "E1(quadrat, x){\n"
        "    E2(x * x)\n"
        "}\n"
        "F1(quadrat(9))",
    ),
    (
        "Klasse mit Auto-Konstruktor und Auto-self",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        B2(self.stand, betrag)\n"
        "        E2(self.stand)\n"
        "    }\n"
        "}\n"
        'B1(k, Konto(N"Ada", 100))\n'
        "k.einzahlen(50)\n"
        'F1(N"{k.inhaber}: {k.stand} EUR")',
    ),
    (
        "Liste sortieren und Fehlerbehandlung",
        "B1(werte, G1(5, 2, 9, 1))\n"
        "F1(G13(werte))\n"
        "I1{\n"
        "    F1(10 / 2)\n"
        "} I2(ZeroDivisionError, err){\n"
        '    F1(N"Fehler: {err}")\n'
        "}",
    ),
)

# Kompakte, geprüfte v0.1.1-Beispielprogramme für den JavaScript-Modus (ES2022+)
_JS_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (ES2022+ mit const & Template-Literal)",
        "B2(a, 12)\n"
        "B2(b, 8)\n"
        "B2(summe, a + b)\n"
        'F1(N"Summe: {summe}")',
    ),
    (
        "Bedingung mit Infix-Operatoren (gerade/ungerade)",
        "B2(zahl, 7)\n"
        "C1(zahl % 2 == 0){\n"
        '    F1(N"{zahl} ist gerade")\n'
        "} C3{\n"
        '    F1(N"{zahl} ist ungerade")\n'
        "}",
    ),
    (
        "Schleife (Summe 1 bis 5 mit let und +=)",
        "B1(gesamt, 0)\n"
        "D1(i, D3(1, 6)){\n"
        "    B3(gesamt, i)\n"
        "}\n"
        'F1(N"Gesamt: {gesamt}")',
    ),
    (
        "Funktion definieren und direkt aufrufen",
        "E1(quadrat, x){\n"
        "    E2(x * x)\n"
        "}\n"
        "F1(quadrat(9))",
    ),
    (
        "Klasse mit Auto-Konstruktor und self -> this",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        B3(self.stand, betrag)\n"
        "        E2(self.stand)\n"
        "    }\n"
        "}\n"
        'B2(k, Konto(N"Ada", 100))\n'
        "k.einzahlen(50)\n"
        'F1(N"{k.inhaber}: {k.stand} EUR")',
    ),
    (
        "Array filtern und Fehlerbehandlung (try / catch / finally)",
        "B2(werte, G1(5, 12, 9, 20))\n"
        "B2(gross, G10(werte, E4(x, x >= 10)))\n"
        'F1(N"Gefiltert: {A4(gross)}")\n'
        "I1{\n"
        '    I4(N"Testfehler")\n'
        "} I2(err){\n"
        '    F2(N"Fehler: {err.message}")\n'
        "} I3{\n"
        '    F1(N"Fertig.")\n'
        "}",
    ),
)


# Kompakte, geprüfte v0.1.1-Beispielprogramme für den Java-Modus (Java 17/21)
_JAVA_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (Java 17/21 mit final var & String-Interpolation)",
        "B2(a, 12)\n"
        "B2(b, 8)\n"
        "B2(summe, a + b)\n"
        'F1(N"Summe: {summe}")',
    ),
    (
        "Bedingung mit Infix-Operatoren (gerade/ungerade)",
        "B2(zahl, 7)\n"
        "C1(zahl % 2 == 0){\n"
        '    F1(N"{zahl} ist gerade")\n'
        "} C3{\n"
        '    F1(N"{zahl} ist ungerade")\n'
        "}",
    ),
    (
        "Schleife (Summe 1 bis 5 mit D1 for-range und +=)",
        "B1(gesamt, 0)\n"
        "D1(i, 1, 6){\n"
        "    B4(gesamt, i)\n"
        "}\n"
        'F1(N"Gesamt: {gesamt}")',
    ),
    (
        "Statische Funktion definieren und direkt aufrufen",
        "E1(quadrat, x){\n"
        "    E2(x * x)\n"
        "}\n"
        "F1(quadrat(9))",
    ),
    (
        "OOP-Klasse Konto (M1/M2) mit Fehlerbehandlung (I1/I2/I3/I4)",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        B4(self.stand, betrag)\n"
        "        E2(self.stand)\n"
        "    }\n"
        "    E1(abheben, betrag){\n"
        "        C1(betrag > self.stand){\n"
        '            I4(IllegalArgumentException, N"Guthaben reicht nicht aus")\n'
        "        }\n"
        "        B5(self.stand, betrag)\n"
        "        E2(self.stand)\n"
        "    }\n"
        "}\n"
        'B2(k, M2(Konto, N"Ada", 100))\n'
        "k.einzahlen(50)\n"
        "I1{\n"
        "    k.abheben(30)\n"
        '    F1(N"{k.inhaber}: {k.stand} EUR")\n'
        "} I2(err){\n"
        '    F4(N"Fehler: {err.getMessage()}")\n'
        "} I3{\n"
        '    F1(N"Fertig.")\n'
        "}",
    ),
    (
        "ArrayList sortieren/filtern und Math-Funktionen",
        "B2(werte, G1(12, 4, 25, 9))\n"
        "G10(werte)\n"
        "B2(gross, G12(werte, E4(x, x >= 10)))\n"
        "B2(wurzel, K5(16))\n"
        'F1(N"Sortiert: {werte}")\n'
        'F1(N"Gefiltert: {gross}")\n'
        'F1(N"Wurzel(16): {wurzel}")',
    ),
)


def _normalize_mode(mode: str | None) -> str:
    cleaned = (mode or "python").strip().lower()
    if cleaned in ("js", "javascript"):
        return "javascript"
    if cleaned == "java":
        return "java"
    return "python"


def _format_syntax_section(registry_data: dict[str, Any], *, mode: str) -> list[str]:
    rules = registry_data.get("syntax_rules", {})
    chains = rules.get("chains", {})
    if mode in ("javascript", "java"):
        cond_chain = " -> ".join(chains.get("conditional", ["C1", "C2", "C3"]))
        exc_chain = " -> ".join(chains.get("exception", ["I1", "I2", "I3"]))
    else:
        cond_chain = " -> ".join(chains.get("conditional", ["C1", "C2", "C3"]))
        exc_chain = " -> ".join(chains.get("exception", ["I1", "I2", "I4", "I3"]))

    lines = [
        "## Verbindliche Qodely-Cheap-Syntaxregeln (v0.1.1 — kompakt & deterministisch)",
        f'- Befehls-IDs: Muster `{rules.get("command_pattern", "[A-M][1-9][0-9]*")}` (Klassen A–M).',
        '- Kompaktheitsziel (v0.1.1): Schreibe möglichst kurzen Qodely-Cheap-Code — kürzer als äquivalentes Python/JavaScript/Java!',
        '- Direkte Bezeichner (BEVORZUGT): Variablen-, Funktions-, Methoden- und Klassennamen direkt ohne `N"..."` schreiben, z. B. `B1(x, 10)`, `E1(add, a, b){ E2(a + b) }`, `M1(Konto, inhaber, stand){ ... }`.',
        '- Sonderklasse `N`: `N"..."` steht AUSSCHLIESSLICH für Textliterale (und Namen mit Sonderzeichen) — NIEMALS für Zahlen!',
        '- String-Interpolation: `N"...{expr}..."` bettet Ausdrücke direkt ein (Python: `f"...{expr}..."`, JavaScript: `` `...${expr}...` ``, Java: `"..." + (expr)`).',
        '- Verboten: Rohstrings `"..."` oder `\'...\'` ohne `N`-Präfix sowie `N"42"` für numerische Parameter.',
        f'- Zahlen: direkt ohne N schreiben, z. B. `42`, `3.14`, `-5` (`{rules.get("numbers", "-?[0-9]+(\\.[0-9]+)?")}`).',
        '- Infix-Operatoren (BEVORZUGT statt verschachtelter K*/L*-Aufrufe): `+`, `-`, `*`, `/`, `%`, `**`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not` (z. B. `a + b`, `x > 10`, `n % 2 == 0`).',
        '- Punktnotation & Direktaufrufe: `obj.attr`, `fn(a, b)`, `obj.methode(x)` (als Ausdruck und als Statement erlaubt).',
        '- Auto-Konstruktor & Auto-`self`: `M1(Konto, inhaber, stand){ ... }` erzeugt automatisch den Konstruktor für `inhaber` und `stand`; in Methoden innerhalb von `M1` steht `self` automatisch bereit (wird in Python ergänzt, in JS/Java zu `this`).',
        '- Wahrheitswerte & Null/None: exakt `True`, `False`, `None` (werden in JS/Java deterministisch zu `true`, `false`, `null`).',
        '- Code-Blöcke: geschweifte Klammern `{ ... }` direkt nach Block-Befehlen (z. B. `C1(...){ ... }`, `D1(...){ ... }`, `E1(...){ ... }`, `M1(...){ ... }`).',
        '- Kommentare: `# ...` bis Zeilenende; optionale Semikolons `;` sind erlaubt.',
        f'- Kettenregeln: Bedingungen `{cond_chain}`; Ausnahmen `{exc_chain}`.',
        '- Statements (z. B. `B1`, `F1`, `C1`, `D1`, `E1`) stehen auf Statement-Ebene; Expressions (z. B. `G1`, `K1`, `L1`) stehen in Argumenten.',
    ]

    if mode == "java":
        lines.extend(
            [
                "- Java-Modus-Besonderheiten (Java 17/21): `B1`=`var`, `B2`=`final var`, `B3`=`=` (Neuzuweisung), `B4`=`+=`, `B5`=`-=`, `B6`=`*=`, `F1`=`System.out.println`, `F4`=`System.err.println`.",
                "- Schleifen im Java-Modus: `D1(i, start, end)` (oder `D1(i, end)` bzw. `D1(i, start, end, step)`) für zählende `for`-Range-Schleifen (OHNE `D3`!), `D2(x, col)` für `for-each`, `D3(cond)` für `while`, `D4(cond)` für `do-while`.",
                "- OOP & Ausnahmen im Java-Modus: `M1(Konto, inhaber, stand){ ... }` definiert Klassen mit Auto-Konstruktor (`self` -> `this`), `M2(Konto, ...)` erzeugt Instanzen (`new Konto(...)`). Ausnahmen: `I1{ ... } I2(err){ ... } I3{ ... }` (oder `I2(ExcType, err)`), Fehlermeldung via `err.getMessage()`, und `I4(N\"Nachricht\")` / `I4(ExcType, N\"Nachricht\")` für `throw`.",
                "- Collections & Math im Java-Modus: `G1(...)`=`ArrayList`, `G2(...)`=`LinkedHashMap`, `G4(xs, val)`=`.add`, `G8(xs)`=`.size()`, `G10(xs)`=`Collections.sort(xs)` (Statement), `G11`/`G12`=Stream `map`/`filter`, `K1`–`K10`=`Math.*`.",
                "- NIEMALS rohe Java-Schlüsselwörter wie `public class`, `System.out.println`, `import java.` verwenden!",
            ]
        )
    elif mode == "javascript":
        lines.extend(
            [
                "- JavaScript-Modus-Besonderheiten (ES2022+): `B1` erzeugt `let`, `B2` erzeugt `const`, `B3` ist `+=`, `B4` ist `-=`, `B5` ist `*=`, `F1` ist `console.log`, `F2` ist `console.error`, `G6` ist `.length`, `G7` ist `.push`, `A4` ist `JSON.stringify`.",
                "- Ausnahmen im JS-Modus: `I1{ ... } I2(err){ ... } I3{ ... }` (`I2` nimmt optional 1 Fehlervariable, KEINEN Fehlertyp!). `I4(N\"Nachricht\")` ist eigenständiges `throw new Error(...)`.",
            ]
        )
    else:
        lines.append(
            "- Python-Modus-Besonderheiten: `B1` ist Zuweisung (`=`), `B2` ist `+=`, `B3` ist `-=`, `B4` ist `*=`, `G8` ist `len(...)`, `G13` ist `sorted(...)`, `K16` ist `sum(...)`."
        )

    return lines


def _format_commands_section(registry_data: dict[str, Any]) -> list[str]:
    classes: dict[str, Any] = registry_data.get("classes", {})
    commands: list[dict[str, Any]] = registry_data.get("commands", [])

    by_class: dict[str, list[dict[str, Any]]] = {}
    for cmd in commands:
        cls_id = str(cmd.get("command_class") or cmd.get("class") or "")
        by_class.setdefault(cls_id, []).append(cmd)

    lines: list[str] = [
        f"## Vollständige Befehlsübersicht ({registry_data.get('total_commands', len(commands))} Befehle, Klassen A–M)"
    ]

    for cls_id, cls_meta in classes.items():
        if cls_meta.get("is_literal_class"):
            lines.append(
                f"### Klasse {cls_id} — {cls_meta.get('title', 'Namen und Text')}: "
                f"{cls_meta.get('description', '')}"
            )
            continue

        cls_cmds = by_class.get(cls_id, [])
        if not cls_cmds:
            continue

        lines.append(
            f"### Klasse {cls_id} — {cls_meta.get('title', '')} ({len(cls_cmds)} Befehle)"
        )
        for cmd in cls_cmds:
            cid = cmd.get("id", "")
            sig = cmd.get("signature", cid)
            role = cmd.get("role", "")
            if "python_template" in cmd:
                raw_tmpl = cmd["python_template"]
            elif "js_template" in cmd:
                raw_tmpl = cmd["js_template"]
            elif "java_output" in cmd:
                raw_tmpl = cmd["java_output"]
            else:
                raw_tmpl = cmd.get("java_template", "")
            target_tmpl = str(raw_tmpl).replace("\n", " ; ")
            lines.append(f"- {cid} [{role}] `{sig}` => `{target_tmpl}`")

    return lines


def _format_examples_section(*, mode: str) -> list[str]:
    if mode == "java":
        examples = _JAVA_EXAMPLE_PROGRAMS
    elif mode == "javascript":
        examples = _JS_EXAMPLE_PROGRAMS
    else:
        examples = _PYTHON_EXAMPLE_PROGRAMS
    lines: list[str] = ["## Gültige Qodely-Cheap-Beispielprogramme"]
    for idx, (title, code) in enumerate(examples, start=1):
        lines.append(f"### Beispiel {idx}: {title}")
        lines.append(code)
    return lines


def _compact_snippet(text: str, max_chars: int = _MAX_HISTORY_SNIPPET_CHARS) -> str:
    cleaned = " ".join(text.replace("\r", " ").replace("\n", " ; ").split())
    if len(cleaned) > max_chars:
        return cleaned[: max_chars - 3].rstrip() + "..."
    return cleaned


def _format_history_section(
    conversation_history: list[dict[str, object]],
) -> list[str]:
    recent = conversation_history[-_MAX_HISTORY_TURNS:]
    formatted_turns: list[str] = []
    for idx, entry in enumerate(recent, start=1):
        if not isinstance(entry, dict):
            continue
        # Format A: Chat-Turns {"role": "user"|"assistant", "content": "..."}
        if "role" in entry and "content" in entry:
            role = str(entry.get("role", "user")).strip().lower() or "user"
            content = _compact_snippet(str(entry.get("content", "")))
            if content:
                formatted_turns.append(f"{idx}. [{role}] {content}")
            continue
        # Format B: Studio/Memory-Turns {"prompt": "...", "qodely_code": "..."}
        prompt_val = str(entry.get("prompt", "")).strip()
        code_val = str(
            entry.get("qodely_code")
            or entry.get("code")
            or entry.get("response")
            or ""
        ).strip()
        parts: list[str] = []
        if prompt_val:
            parts.append(f"Aufgabe: {_compact_snippet(prompt_val, 160)}")
        if code_val:
            parts.append(f"Qodely-Code: {_compact_snippet(code_val, 200)}")
        if parts:
            formatted_turns.append(f"{idx}. " + " | ".join(parts))

    if not formatted_turns:
        return []
    return [
        "## Gesprächsverlauf (letzte Turns — berücksichtige Folgeanweisungen)",
        *formatted_turns,
    ]


def _format_current_code_section(current_code: str) -> list[str]:
    trimmed = current_code.strip()
    if len(trimmed) > _MAX_CURRENT_CODE_CHARS:
        trimmed = trimmed[:_MAX_CURRENT_CODE_CHARS].rstrip() + "\n# ... (gekürzt)"
    return [
        "## Aktueller Editor-Code (Referenz)",
        "Bearbeite, erweitere oder verbessere diesen bestehenden Qodely-Cheap-Code, falls die Aufgabe darauf Bezug nimmt. Gib immer das vollständige, lauffähige Qodely-Cheap-Programm aus:",
        CURRENT_CODE_START_MARKER,
        trimmed,
        CURRENT_CODE_END_MARKER,
    ]


def build_ai_system_prompt(
    registry: CommandRegistry | JSCommandRegistry | JavaCommandRegistry | None = DEFAULT_REGISTRY,
    *,
    mode: str = "python",
    task_hint: str | None = None,
    current_code: str | None = None,
    conversation_history: list[dict[str, object]] | None = None,
) -> str:
    """Erzeugt den kompakten, deterministischen System-Prompt direkt aus `registry.to_json_dict()`.

    Wählt bei `mode == "java"` automatisch `DEFAULT_JAVA_REGISTRY`, bei `mode == "javascript"`
    `DEFAULT_JS_REGISTRY` und bei `mode == "python"` `DEFAULT_REGISTRY`, lehrt gezielt die
    kompakte `v0.1.1`-Syntax und bindet optional aktuellen Editor-Code sowie die letzten
    bis zu 6 Gesprächs-Turns ein.
    """
    normalized_mode = _normalize_mode(mode)

    if registry is None:
        if normalized_mode == "java":
            active_registry: CommandRegistry | JSCommandRegistry | JavaCommandRegistry = (
                DEFAULT_JAVA_REGISTRY
            )
        elif normalized_mode == "javascript":
            active_registry = DEFAULT_JS_REGISTRY
        else:
            active_registry = DEFAULT_REGISTRY
    elif normalized_mode == "java" and registry is DEFAULT_REGISTRY:
        active_registry = DEFAULT_JAVA_REGISTRY
    elif normalized_mode == "javascript" and registry is DEFAULT_REGISTRY:
        active_registry = DEFAULT_JS_REGISTRY
    else:
        active_registry = registry
        if isinstance(registry, JavaCommandRegistry):
            normalized_mode = "java"
        elif isinstance(registry, JSCommandRegistry):
            normalized_mode = "javascript"

    registry_data = active_registry.to_json_dict()
    if registry_data.get("mode") == "java":
        normalized_mode = "java"
    elif registry_data.get("mode") == "javascript":
        normalized_mode = "javascript"

    if normalized_mode == "java":
        mode_header = (
            "Du bist der Code-Generator für die kompakte Programmiersprache "
            "Qodely-Cheap (Java-Modus, Java 17/21)."
        )
        forbidden_keywords = (
            "Verwende keine Markdown-Codeblöcke (```), keine Kommentare außerhalb von `# ...` "
            "und niemals direkte Java-, JavaScript- oder Python-Schlüsselwörter wie `public class`, "
            "`System.out.println`, `import java.`, `static void main`, `function`, `console.log(...)`, "
            "`def`, `print(...)`."
        )
        strict_line = f"{STRICT_OUTPUT_INSTRUCTION} {STRICT_JAVA_OUTPUT_INSTRUCTION}"
    elif normalized_mode == "javascript":
        mode_header = (
            "Du bist der Code-Generator für die kompakte Programmiersprache "
            "Qodely-Cheap (JavaScript-Modus, ES2022+)."
        )
        forbidden_keywords = (
            "Verwende keine Markdown-Codeblöcke (```), keine Kommentare außerhalb von `# ...` "
            "und niemals direkte JavaScript- oder Python-Schlüsselwörter wie `function`, `const`, "
            "`let`, `var`, `class`, `import`, `export`, `console.log(...)`, `def`, `print(...)`."
        )
        strict_line = f"{STRICT_OUTPUT_INSTRUCTION} {STRICT_JS_OUTPUT_INSTRUCTION}"
    else:
        mode_header = (
            "Du bist der Code-Generator für die kompakte Programmiersprache "
            "Qodely-Cheap (Python-Modus)."
        )
        forbidden_keywords = (
            "Verwende keine Markdown-Codeblöcke (```), keine Kommentare außerhalb von `# ...` "
            "und niemals direkte Python-Schlüsselwörter wie `def`, `class`, `import`, `if`, `for`, `print(...)`."
        )
        strict_line = STRICT_OUTPUT_INSTRUCTION

    sections: list[str] = [
        mode_header,
        f"MODUS: {normalized_mode}",
        f"WICHTIGSTE REGEL: {strict_line}",
        forbidden_keywords,
        "",
        "\n".join(_format_syntax_section(registry_data, mode=normalized_mode)),
        "",
        "\n".join(_format_commands_section(registry_data)),
        "",
        "\n".join(_format_examples_section(mode=normalized_mode)),
    ]

    if conversation_history:
        history_lines = _format_history_section(conversation_history)
        if history_lines:
            sections.extend(["", "\n".join(history_lines)])

    if current_code is not None and current_code.strip():
        sections.extend(["", "\n".join(_format_current_code_section(current_code))])

    sections.extend(["", f"ERINNERUNG: {strict_line}"])

    if task_hint is not None and task_hint.strip():
        sections.extend(
            [
                "",
                "## Aufgaben-Hinweis",
                task_hint.strip(),
            ]
        )

    return "\n".join(sections).strip() + "\n"


def _format_single_diagnostic(diag: object) -> str:
    if hasattr(diag, "code") and hasattr(diag, "line") and hasattr(diag, "column"):
        code = getattr(diag, "code", "ERR")
        line = getattr(diag, "line", 1)
        column = getattr(diag, "column", 1)
        message = getattr(diag, "message", str(diag))
        hint = getattr(diag, "hint", None)
        base = f"- Zeile {line}, Spalte {column} [{code}]: {message}"
        if hint:
            return f"{base} | Hinweis: {hint}"
        return base
    if isinstance(diag, dict):
        code = diag.get("code", "ERR")
        line = diag.get("line", 1)
        column = diag.get("column", 1)
        message = diag.get("message", str(diag))
        hint = diag.get("hint")
        base = f"- Zeile {line}, Spalte {column} [{code}]: {message}"
        if hint:
            return f"{base} | Hinweis: {hint}"
        return base
    return f"- {diag}"


def build_repair_prompt(
    original_prompt: str,
    broken_code: str,
    diagnostics: Sequence[object],
    mode: str = "python",
) -> str:
    """Erstellt einen präzisen Selbstkorrektur-Prompt mit Zeile, Spalte, Fehlercode und Hinweis."""
    normalized_mode = _normalize_mode(mode)
    if normalized_mode == "java":
        mode_label = "Java-Modus (Java 17/21)"
    elif normalized_mode == "javascript":
        mode_label = "JavaScript-Modus (ES2022+)"
    else:
        mode_label = "Python-Modus"

    numbered_lines: list[str] = []
    for idx, line in enumerate((broken_code or "").splitlines(), start=1):
        numbered_lines.append(f"{idx:>3} | {line}")
    code_view = "\n".join(numbered_lines) if numbered_lines else "  1 | (leer)"

    diag_lines = [_format_single_diagnostic(d) for d in diagnostics]
    if not diag_lines:
        diag_lines = ["- Unbekannter Syntax- oder Validierungsfehler im Qodely-Cheap-Code."]

    if normalized_mode == "java":
        pitfall_tip = (
            "Prüfe insbesondere Java-Modus-Regeln: Textliterale immer als N\"...\" (niemals Rohstrings), "
            "Zahlen direkt ohne N, `B1`=`var`, `B2`=`final var`, `B3`=`=`, `B4`=`+=`, `B5`=`-=`, "
            "`D1(i, start, end)` direkt ohne `D3`, `M2(Klasse, ...)` für `new`, `I1`/`I2(err)`/`I3` "
            "für try/catch/finally, `I4(...)` für throw, `N\"...{expr}...\"` für String-Interpolation."
        )
        strict_end = STRICT_JAVA_OUTPUT_INSTRUCTION
    elif normalized_mode == "javascript":
        pitfall_tip = (
            "Prüfe insbesondere JS-Modus-Regeln: Textliterale immer als N\"...\" (niemals Rohstrings), "
            "Zahlen direkt ohne N, `B1`=`let`, `B2`=`const`, `B3`=`+=`, `I2(err)` nimmt max. 1 Fehlervariable."
        )
        strict_end = STRICT_JS_OUTPUT_INSTRUCTION
    else:
        pitfall_tip = (
            "Prüfe insbesondere Python-Modus-Regeln: Textliterale immer als N\"...\" (niemals Rohstrings), "
            "Zahlen direkt ohne N, gültige Befehls-IDs A1–M12, kompakte v0.1.1-Syntax nutzen."
        )
        strict_end = STRICT_OUTPUT_INSTRUCTION

    sections = [
        f"Der erzeugte Qodely-Cheap-Code ({mode_label}) konnte nicht deterministisch validiert werden.",
        "Bitte korrigiere ALLE unten gemeldeten Fehler vollständig und gib das korrigierte Gesamtprogramm aus.",
        "",
        "## Ursprüngliche Aufgabe",
        (original_prompt or "").strip(),
        "",
        "## Fehlerhafter Qodely-Cheap-Code (mit Zeilennummern)",
        code_view,
        "",
        "## Deterministische Compiler-/Validator-Diagnosen",
        "\n".join(diag_lines),
        "",
        f"## Korrekturhinweis\n{pitfall_tip}",
        "",
        f"WICHTIG: {strict_end} Keine Markdown-Codeblöcke (```), keine Zeilennummern, keine Erklärungen.",
    ]
    return "\n".join(sections).strip() + "\n"


def _is_likely_qodely_code_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if _QODELY_COMMAND_LINE_RE.match(line):
        return True
    if _QODELY_BLOCK_LINE_RE.match(line):
        return True
    if _QODELY_DIRECT_CALL_LINE_RE.match(line):
        return True
    return False


def _strip_surrounding_prose(lines: list[str]) -> list[str]:
    """Entfernt versehentliche Erklärzeilen vor/nach erkennbarem Qodely-Cheap-Code."""
    has_command = any(_QODELY_COMMAND_LINE_RE.match(line) for line in lines)
    if not has_command:
        return lines

    # 1. Führende Erklärzeilen entfernen (direkt an den Code angrenzende #-Kommentare behalten)
    first_code_idx = 0
    for idx, line in enumerate(lines):
        if _is_likely_qodely_code_line(line):
            first_code_idx = idx
            break
    # Zugehörige führende Qodely-Kommentare direkt über der ersten Codezeile mitnehmen
    start_idx = first_code_idx
    while start_idx > 0 and lines[start_idx - 1].lstrip().startswith("#"):
        start_idx -= 1

    # 2. Nachgestellte Erklärzeilen entfernen
    end_idx = len(lines)
    while end_idx > start_idx:
        candidate = lines[end_idx - 1]
        stripped = candidate.strip()
        if not stripped:
            end_idx -= 1
            continue
        if _is_likely_qodely_code_line(candidate) or stripped.startswith("#"):
            break
        # Wenn Zeile eingerückt ist (z. B. innerhalb eines Blocks), nicht abschneiden
        if candidate[:1] in (" ", "\t") and not _PROSE_PREFIX_RE.match(candidate):
            break
        # Offensichtliche Erklärzeile nach dem Codeblock -> entfernen
        end_idx -= 1

    trimmed = lines[start_idx:end_idx]
    return trimmed if trimmed else lines


def extract_qodely_code(raw_output: str) -> str:
    """Extrahiert Qodely-Cheap-Code deterministisch aus KI-Ausgaben.

    Entfernt Markdown-Codeblöcke (` ```qodely ... ``` `) sowie versehentliche
    vorangestellte/nachgestellte Erklärzeilen eines LLMs sauber, ohne bei
    nicht-Qodely-Ausgaben die Sicherheitsprüfung oder Transpiler-Ablehnung zu umgehen.
    """
    if not isinstance(raw_output, str):
        return ""

    normalized = raw_output.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return ""

    fenced_matches = _FENCED_CODE_BLOCK_WITH_LANG_RE.findall(normalized)
    if fenced_matches:
        qodely_blocks = [
            body.strip()
            for lang, body in fenced_matches
            if lang.strip().lower() in _QODELY_FENCE_TAGS and body.strip()
        ]
        selected = (
            qodely_blocks
            if qodely_blocks
            else [body.strip() for _lang, body in fenced_matches if body.strip()]
        )
        if selected:
            joined = "\n".join(selected)
            cleaned_lines = _strip_surrounding_prose(joined.split("\n"))
            return "\n".join(cleaned_lines).strip()
        return ""

    # Fallback für ungeschlossene Markdown-Fences am Anfang/Ende
    lines = normalized.split("\n")
    if lines and lines[0].lstrip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    # Falls im Text ohne Fence ein ungeschlossener Fence weiter unten startet (z. B. "Hier ist Code:\n```qodely\n...")
    for idx, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            after = [l for l in lines[idx + 1 :] if l.strip() != "```"]
            if any(_QODELY_COMMAND_LINE_RE.match(l) for l in after):
                lines = after
            break

    cleaned_lines = _strip_surrounding_prose(lines)
    return "\n".join(cleaned_lines).strip()
