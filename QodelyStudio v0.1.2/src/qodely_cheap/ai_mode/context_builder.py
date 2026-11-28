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
QUESTIONS_START_MARKER = "<<<QUESTIONS>>>"
QUESTIONS_END_MARKER = "<<<END_QUESTIONS>>>"
ALLOW_QUESTIONS_MARKER = "<<<ALLOW_QUESTIONS>>>"

_MAX_HISTORY_TURNS = 6
_MAX_CURRENT_CODE_CHARS = 8000
_MAX_HISTORY_SNIPPET_CHARS = 320
_MAX_CLARIFYING_QUESTIONS = 5
_QUESTION_PREFIX_RE = re.compile(r"^\s*(?:(?:[Qq]?\d+\s*[.):\-]\s*)|(?:[-*•]\s+))")

# Fenced Markdown Codeblock (```lang\n...\n```) mit optionalem Sprach-Tag
_FENCED_CODE_BLOCK_WITH_LANG_RE = re.compile(
    r"```([^\n`]*)\n(.*?)```",
    re.DOTALL,
)

# Erkennt Zeilen, die mit einem Qodely-Cheap-Befehl (A1..M99 / a1..m99 oder 1-Buchstaben-Kürzel A-M/P/R/Q/O/W) beginnen
_QODELY_COMMAND_LINE_RE = re.compile(
    r"^\s*(?:[A-Ma-m][1-9][0-9]*|[A-MPRQOW])(?:\s*[\(\{]|\s+\S|\s*;?\s*$)"
)
# Erkennt gültige v0.1.1-Direktaufrufe / Methodenzugriffe (z. B. k.einzahlen(50) oder berechne(3, 4))
_QODELY_DIRECT_CALL_LINE_RE = re.compile(
    r"^\s*[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\s*\([^)]*\)\s*;?\s*$"
)
# Erkennt direkte kompakte Zuweisungen (x = 10, self.stand -= b, xs[0] = 99)
_QODELY_ASSIGN_LINE_RE = re.compile(
    r"^\s*[a-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*|\[[^\]]+\])*\s*(?:[+\-*/]?=)\s*\S+"
)
# Erkennt Block-Ende / Fortsetzungsklauseln (z. B. } C2(...){, } c3{, } O{, } Q ...{, } i2(...){, })
_QODELY_BLOCK_LINE_RE = re.compile(r"^\s*\}(?:\s*(?:[A-Ma-m][1-9][0-9]*|[A-MPRQOW]).*)?$")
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

# Kompakte, geprüfte Beispielprogramme für den Python-Modus (inkl. ultrakompakter Shortcuts)
_PYTHON_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (ultrakompakte Zuweisung & F N\"...\")",
        "a=12\n"
        "b=8\n"
        "summe=a+b\n"
        'F N"Summe: {summe}"',
    ),
    (
        "Bedingung mit C/Q/O und Ternär-Ausdruck (? :)",
        "zahl=7\n"
        "C zahl % 2 == 0{\n"
        '    F N"{zahl} ist gerade"\n'
        "} Q zahl < 0{\n"
        '    F N"{zahl} ist negativ"\n'
        "} O{\n"
        '    F N"{zahl} ist ungerade"\n'
        "}\n"
        'F (zahl > 5 ? N"gross" : N"klein")',
    ),
    (
        "Schleife mit Range-Shortcut D i,1..6 (Summe 1 bis 5)",
        "gesamt=0\n"
        "D i,1..6{\n"
        "    gesamt+=i\n"
        "}\n"
        'F N"Gesamt: {gesamt}"',
    ),
    (
        "Einzeilige Arrow-Funktion (E f,a,b=>...) definieren und aufrufen",
        "E quadrat,x=>x*x\n"
        "E add,a,b=>a+b\n"
        "F quadrat(9)\n"
        "F add(3, 4)",
    ),
    (
        "Klasse mit Auto-Konstruktor und Auto-self",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        self.stand+=betrag\n"
        "        R self.stand\n"
        "    }\n"
        "}\n"
        'k=Konto(N"Ada", 100)\n'
        "k.einzahlen(50)\n"
        'F N"{k.inhaber}: {k.stand} EUR"',
    ),
    (
        "Liste [...], Dict {...} und Fehlerbehandlung",
        "werte=[5, 2, 9, 1]\n"
        'meta={N"count": G8(werte)}\n'
        "F G13(werte)\n"
        "F meta\n"
        "I1{\n"
        "    F 10 / 2\n"
        "} I2(ZeroDivisionError, err){\n"
        '    F N"Fehler: {err}"\n'
        "}",
    ),
)

# Kompakte, geprüfte Beispielprogramme für den JavaScript-Modus (ES2022+, ultrakompakte Shortcuts)
_JS_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (ultrakompakte Zuweisung & F N\"...\")",
        "a=12\n"
        "b=8\n"
        "summe=a+b\n"
        'F N"Summe: {summe}"',
    ),
    (
        "Bedingung mit C/Q/O und Ternär-Ausdruck (? :)",
        "zahl=7\n"
        "C zahl % 2 == 0{\n"
        '    F N"{zahl} ist gerade"\n'
        "} Q zahl < 0{\n"
        '    F N"{zahl} ist negativ"\n'
        "} O{\n"
        '    F N"{zahl} ist ungerade"\n'
        "}\n"
        'F (zahl > 5 ? N"gross" : N"klein")',
    ),
    (
        "Schleife mit Range-Shortcut D i,1..6 (Summe 1 bis 5)",
        "gesamt=0\n"
        "D i,1..6{\n"
        "    gesamt+=i\n"
        "}\n"
        'F N"Gesamt: {gesamt}"',
    ),
    (
        "Einzeilige Arrow-Funktion (E f,a,b=>...) definieren und aufrufen",
        "E quadrat,x=>x*x\n"
        "E add,a,b=>a+b\n"
        "F quadrat(9)\n"
        "F add(3, 4)",
    ),
    (
        "Klasse mit Auto-Konstruktor und self -> this",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        self.stand+=betrag\n"
        "        R self.stand\n"
        "    }\n"
        "}\n"
        'k=Konto(N"Ada", 100)\n'
        "k.einzahlen(50)\n"
        'F N"{k.inhaber}: {k.stand} EUR"',
    ),
    (
        "Array [...], Objekt {...} und Fehlerbehandlung (try / catch / finally)",
        "werte=[5, 12, 9, 20]\n"
        'info={N"count": G6(werte)}\n'
        "gross=G10(werte, E4(x, x >= 10))\n"
        'F N"Gefiltert: {A4(gross)} | Info: {A4(info)}"\n'
        "I1{\n"
        '    I4(N"Testfehler")\n'
        "} I2(err){\n"
        '    F2(N"Fehler: {err.message}")\n'
        "} I3{\n"
        '    F N"Fertig."\n'
        "}",
    ),
)


# Kompakte, geprüfte Beispielprogramme für den Java-Modus (Java 17/21, ultrakompakte Shortcuts)
_JAVA_EXAMPLE_PROGRAMS: tuple[tuple[str, str], ...] = (
    (
        "Zwei Zahlen addieren (ultrakompakte Zuweisung & F N\"...\")",
        "a=12\n"
        "b=8\n"
        "summe=a+b\n"
        'F N"Summe: {summe}"',
    ),
    (
        "Bedingung mit C/Q/O und Ternär-Ausdruck (? :)",
        "zahl=7\n"
        "C zahl % 2 == 0{\n"
        '    F N"{zahl} ist gerade"\n'
        "} Q zahl < 0{\n"
        '    F N"{zahl} ist negativ"\n'
        "} O{\n"
        '    F N"{zahl} ist ungerade"\n'
        "}\n"
        'F (zahl > 5 ? N"gross" : N"klein")',
    ),
    (
        "Schleife (Summe 1 bis 5 mit D i,1,6 und +=)",
        "gesamt=0\n"
        "D i,1,6{\n"
        "    gesamt+=i\n"
        "}\n"
        'F N"Gesamt: {gesamt}"',
    ),
    (
        "Statische Arrow-Funktion (E f,a,b=>...) definieren und direkt aufrufen",
        "E quadrat,x=>x*x\n"
        "E add,a,b=>a+b\n"
        "F quadrat(9)\n"
        "F add(3, 4)",
    ),
    (
        "OOP-Klasse Konto (M1/M2) mit Fehlerbehandlung (I1/I2/I3/I4)",
        "M1(Konto, inhaber, stand){\n"
        "    E1(einzahlen, betrag){\n"
        "        self.stand+=betrag\n"
        "        R self.stand\n"
        "    }\n"
        "    E1(abheben, betrag){\n"
        "        C betrag > self.stand{\n"
        '            I4(IllegalArgumentException, N"Guthaben reicht nicht aus")\n'
        "        }\n"
        "        self.stand-=betrag\n"
        "        R self.stand\n"
        "    }\n"
        "}\n"
        'B2(k, M2(Konto, N"Ada", 100))\n'
        "k.einzahlen(50)\n"
        "I1{\n"
        "    k.abheben(30)\n"
        '    F N"{k.inhaber}: {k.stand} EUR"\n'
        "} I2(err){\n"
        '    F4(N"Fehler: {err.getMessage()}")\n'
        "} I3{\n"
        '    F N"Fertig."\n'
        "}",
    ),
    (
        "ArrayList [...], Map {...}, Sortieren/Filtern und Math-Funktionen",
        "werte=[12, 4, 25, 9]\n"
        'meta={N"count": G8(werte)}\n'
        "G10(werte)\n"
        "gross=G12(werte, E4(x, x >= 10))\n"
        "wurzel=K5(16)\n"
        'F N"Sortiert: {werte} | Meta: {meta}"\n'
        'F N"Gefiltert: {gross}"\n'
        'F N"Wurzel(16): {wurzel}"',
    ),
)


def _normalize_mode(mode: str | None) -> str:
    cleaned = (mode or "python").strip().lower()
    if cleaned in ("js", "javascript"):
        return "javascript"
    if cleaned == "java":
        return "java"
    return "python"


def _normalize_ui_language(ui_language: str | None) -> str:
    cleaned = (ui_language or "en").strip().lower()
    if cleaned.startswith("de"):
        return "de"
    return "en"


def parse_ai_questions(raw_text: str) -> list[dict[str, object]] | None:
    """Parst strukturierte Klärungsfragen zwischen `<<<QUESTIONS>>>` und `<<<END_QUESTIONS>>>`.

    Jede gültige Zeile (z. B. `1. Which output format? | Console | JSON | CSV`) wird als
    `{"id": "q1", "question": "Which output format?", "options": ["Console", "JSON", "CSV"]}`
    zurückgegeben. Leere oder fehlerhafte Blöcke liefern `None`; maximal 5 Fragen werden akzeptiert.
    """
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None

    start_idx = raw_text.find(QUESTIONS_START_MARKER)
    if start_idx < 0:
        return None
    after_start = start_idx + len(QUESTIONS_START_MARKER)
    end_idx = raw_text.find(QUESTIONS_END_MARKER, after_start)
    if end_idx < 0:
        return None

    block = raw_text[after_start:end_idx]
    if not block.strip():
        return None

    questions: list[dict[str, object]] = []
    for raw_line in block.splitlines():
        cleaned_line = raw_line.strip()
        if not cleaned_line:
            continue
        cleaned_line = _QUESTION_PREFIX_RE.sub("", cleaned_line).strip()
        if not cleaned_line:
            continue

        parts = cleaned_line.split("|")
        question_text = " ".join(parts[0].split())
        if not question_text or not any(ch.isalnum() for ch in question_text):
            continue

        options: list[str] = []
        seen_opts: set[str] = set()
        for raw_opt in parts[1:]:
            opt = " ".join(raw_opt.split())
            if not opt or not any(ch.isalnum() for ch in opt):
                continue
            opt_key = opt.lower()
            if opt_key not in seen_opts:
                seen_opts.add(opt_key)
                options.append(opt)

        questions.append(
            {
                "id": f"q{len(questions) + 1}",
                "question": question_text,
                "options": options,
            }
        )
        if len(questions) >= _MAX_CLARIFYING_QUESTIONS:
            break

    return questions if questions else None


def _format_syntax_section(registry_data: dict[str, Any], *, mode: str) -> list[str]:
    rules = registry_data.get("syntax_rules", {})
    chains = rules.get("chains", {})
    if mode in ("javascript", "java"):
        cond_chain = " -> ".join(chains.get("conditional", ["C1", "C2", "C3"]))
        exc_chain = " -> ".join(chains.get("exception", ["I1", "I2", "I3"]))
    else:
        cond_chain = " -> ".join(chains.get("conditional", ["C1", "C2", "C3"]))
        exc_chain = " -> ".join(chains.get("exception", ["I1", "I2", "I4", "I3"]))

    loop_shortcut_hint = (
        "`D i,1,6{ ... }` für zählende Schleifen im Java-Modus"
        if mode == "java"
        else "`D i,1..6{ ... }` für kompakte Range-Schleifen"
    )

    lines = [
        "## Verbindliche Qodely-Cheap-Syntaxregeln (v0.1.1 — ultrakompakt & deterministisch)",
        f'- Befehls-IDs: Muster `{rules.get("command_pattern", "[A-M][1-9][0-9]*")}` (Klassen A–M) sowie 1-Buchstaben-Kürzel (`C`=if, `Q`=elif, `O`=else, `D`=for, `W`=while, `E`=def/function, `R`=return, `F`/`P`=print, `M`=class, `I`=try).',
        '- Kompaktheitsziel: Schreibe ultrakompakten Qodely-Cheap-Code — kürzer als äquivalentes Python/JavaScript/Java!',
        '- Ultrakompakte Shortcuts (BEVORZUGT): '
        f'direkte Zuweisungen (`x=10`, `x+=1`, `x-=2`, `x*=3`), klammerfreies Print (`F N"..."`), '
        f'Einzeiler-Funktionen (`E f,a,b=>a+b`), kompakte Bedingungen (`C cond{{...}} Q cond2{{...}} O{{...}}`), '
        f'{loop_shortcut_hint}, Literale (`[1, 2, 3]`, `{{N"k": v}}`) und Ternär-Ausdrücke (`(cond ? a : b)`).',
        '- Direkte Bezeichner (BEVORZUGT): Variablen-, Funktions-, Methoden- und Klassennamen direkt ohne `N"..."` schreiben, z. B. `x=10`, `E add,a,b=>a+b`, `M1(Konto, inhaber, stand){ ... }`.',
        '- Sonderklasse `N` (PFLICHT für Text!): `N"..."` (oder `n"..."`) ist ZWINGEND für ALLE Textliterale — NIEMALS für Zahlen!',
        '- String-Interpolation: `N"...{expr}..."` bettet Ausdrücke direkt ein (Python: `f"...{expr}..."`, JavaScript: `` `...${expr}...` ``, Java: `"..." + (expr)`).',
        '- Verboten: Rohstrings `"..."` oder `\'...\'` ohne `N`-Präfix sowie `N"42"` für numerische Parameter.',
        f'- Zahlen: direkt ohne N schreiben, z. B. `42`, `3.14`, `-5` (`{rules.get("numbers", "-?[0-9]+(\\.[0-9]+)?")}`).',
        '- Infix-Operatoren (BEVORZUGT statt verschachtelter K*/L*-Aufrufe): `+`, `-`, `*`, `/`, `%`, `**`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not` (z. B. `a + b`, `x > 10`, `n % 2 == 0`).',
        '- Punktnotation & Direktaufrufe: `obj.attr`, `fn(a, b)`, `obj.methode(x)` (als Ausdruck und als Statement erlaubt).',
        '- Auto-Konstruktor & Auto-`self`: `M1(Konto, inhaber, stand){ ... }` erzeugt automatisch den Konstruktor für `inhaber` und `stand`; in Methoden innerhalb von `M1` steht `self` automatisch bereit (wird in Python ergänzt, in JS/Java zu `this`).',
        '- Wahrheitswerte & Null/None: exakt `True`, `False`, `None` (werden in JS/Java deterministisch zu `true`, `false`, `null`).',
        '- Code-Blöcke: geschweifte Klammern `{ ... }` direkt nach Block-Befehlen (z. B. `C ...{ ... }`, `D ...{ ... }`, `E ...{ ... }`, `M1(...){ ... }`).',
        '- Kommentare: `# ...` bis Zeilenende; optionale Semikolons `;` sind erlaubt.',
        f'- Kettenregeln: Bedingungen `{cond_chain}` (bzw. `C -> Q -> O`); Ausnahmen `{exc_chain}`.',
        '- Statements (z. B. `x=1`, `B1`, `F`, `C`, `D`, `E`) stehen auf Statement-Ebene; Expressions (z. B. `[...]`, `{...}`, `G1`, `K1`, `L1`, `cond ? a : b`) stehen in Argumenten.',
    ]

    if mode == "java":
        lines.extend(
            [
                "- Java-Modus-Besonderheiten (Java 17/21): `x=10` / `B1`=`var`, `B2`=`final var`, `B3`=`=` (Neuzuweisung), `+=`/`B4`, `-=`/`B5`, `*=`/`B6`, `F`/`F1`=`System.out.println`, `F4`=`System.err.println`.",
                "- Schleifen im Java-Modus: `D i,1,6{...}` bzw. `D1(i, start, end)` (OHNE `1..6` oder `D3`!) für zählende `for`-Range-Schleifen, `D2(x, col)` für `for-each`, `W cond{...}`/`D3(cond)` für `while`, `D4(cond)` für `do-while`.",
                "- OOP & Ausnahmen im Java-Modus: `M1(Konto, inhaber, stand){ ... }` definiert Klassen mit Auto-Konstruktor (`self` -> `this`), `M2(Konto, ...)` erzeugt Instanzen (`new Konto(...)`). Ausnahmen: `I1{ ... } I2(err){ ... } I3{ ... }` (oder `I2(ExcType, err)`), Fehlermeldung via `err.getMessage()`, und `I4(N\"Nachricht\")` / `I4(ExcType, N\"Nachricht\")` für `throw`.",
                "- Collections & Math im Java-Modus: `[...]`/`G1(...)`=`ArrayList`, `{N\"k\": v}`/`G2(...)`=`LinkedHashMap`, `G4(xs, val)`=`.add`, `G8(xs)`=`.size()`, `G10(xs)`=`Collections.sort(xs)` (Statement), `G11`/`G12`=Stream `map`/`filter`, `K1`–`K10`=`Math.*`.",
                "- NIEMALS rohe Java-Schlüsselwörter wie `public class`, `System.out.println`, `import java.` verwenden!",
            ]
        )
    elif mode == "javascript":
        lines.extend(
            [
                "- JavaScript-Modus-Besonderheiten (ES2022+): `x=10` / `B1` erzeugt `let`, `B2` erzeugt `const`, `+=`/`B3`, `-=`/`B4`, `*=`/`B5`, `F`/`F1` ist `console.log`, `F2` ist `console.error`, `D i,1..6{...}` für Range-Schleifen, `[...]`/`G1` für Arrays, `{N\"k\": v}`/`G2` für Objekte, `G6` ist `.length`, `G7` ist `.push`, `A4` ist `JSON.stringify`.",
                "- Ausnahmen im JS-Modus: `I1{ ... } I2(err){ ... } I3{ ... }` (`I2` nimmt optional 1 Fehlervariable, KEINEN Fehlertyp!). `I4(N\"Nachricht\")` ist eigenständiges `throw new Error(...)`.",
            ]
        )
    else:
        lines.append(
            "- Python-Modus-Besonderheiten: `x=10`/`B1` ist Zuweisung (`=`), `+=`/`B2`, `-=`/`B3`, `*=`/`B4`, `D i,1..6{...}` für `range(1, 6)`, `[...]`/`G1` für Listen, `{N\"k\": v}`/`G2` für Dicts, `G8` ist `len(...)`, `G13` ist `sorted(...)`, `K16` ist `sum(...)`."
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


def _format_clarifying_questions_section(*, ui_language: str) -> list[str]:
    if ui_language == "de":
        return [
            ALLOW_QUESTIONS_MARKER,
            "## Klärungsfragen (Optional)",
            "Wenn die Aufgabe mehrdeutig, zu allgemein oder unvollständig ist (z. B. fehlendes Ein-/Ausgabeformat, fehlende Regeln oder Randfälle), stelle 2 bis 3 kurze, konkrete Rückfragen, um ein genaueres Programm schreiben zu können.",
            "Verwende exakt dieses Format ohne zusätzlichen Text außerhalb der Marker:",
            QUESTIONS_START_MARKER,
            "1. Welches Ausgabeformat soll verwendet werden? | Konsole | JSON | CSV",
            "2. Sollen ungültige Eingaben abgefangen werden? | Ja | Nein",
            QUESTIONS_END_MARKER,
            "Regeln für Klärungsfragen:",
            "- Formuliere ALLE Rückfragen und Auswahlmöglichkeiten strikt NUR auf Deutsch — niemals auf Englisch.",
            "- Gib optionale Auswahlmöglichkeiten mit `|` getrennt an (Auswahlmöglichkeiten sind optional).",
            "- Stelle höchstens 3 bis 5 kurze Fragen.",
            "- Wenn die Aufgabe bereits klar und konkret ist ODER der Nutzer Rückfragen im Gesprächsverlauf bereits beantwortet hat, stelle KEINE Fragen, sondern gib direkt AUSSCHLIESSLICH gültigen, ultrakompakten Qodely-Cheap-Code (.QC) aus.",
        ]
    return [
        ALLOW_QUESTIONS_MARKER,
        "## Clarifying Questions (Optional)",
        "If the user's request is ambiguous, underspecified, or missing key details (such as input/output format, rules, or edge cases), ask 2 to 3 short, concrete clarifying questions to write a more accurate program.",
        "Use this exact format with no extra text outside the markers:",
        QUESTIONS_START_MARKER,
        "1. Which output format do you prefer? | Console | JSON | CSV",
        "2. Should invalid inputs be handled with an error message? | Yes | No",
        QUESTIONS_END_MARKER,
        "Rules for clarifying questions:",
        "- Write ALL questions and options strictly in English ONLY — never include German words.",
        "- Provide clickable choices separated by `|` whenever helpful (options are optional).",
        "- Ask at most 3 to 5 concise questions.",
        "- If the user's request is already clear and specific OR the user has already answered clarifying questions in the conversation history, do NOT ask questions; output ONLY valid ultra-compact Qodely-Cheap (.QC) code directly.",
    ]


def build_ai_system_prompt(
    registry: CommandRegistry | JSCommandRegistry | JavaCommandRegistry | None = DEFAULT_REGISTRY,
    *,
    mode: str = "python",
    task_hint: str | None = None,
    current_code: str | None = None,
    conversation_history: list[dict[str, object]] | None = None,
    allow_questions: bool = False,
    ui_language: str = "en",
) -> str:
    """Erzeugt den kompakten, deterministischen System-Prompt direkt aus `registry.to_json_dict()`.

    Wählt bei `mode == "java"` automatisch `DEFAULT_JAVA_REGISTRY`, bei `mode == "javascript"`
    `DEFAULT_JS_REGISTRY` und bei `mode == "python"` `DEFAULT_REGISTRY`, lehrt gezielt die
    ultrakompakte Qodely-Cheap-Syntax, bindet optional aktuellen Editor-Code, Gesprächsverlauf
    sowie optional sprachreine Klärungsfragen (`allow_questions`, `ui_language`) ein.
    """
    normalized_mode = _normalize_mode(mode)
    normalized_lang = _normalize_ui_language(ui_language)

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
        f"<<<UI_LANG:{normalized_lang}>>>",
        f"WICHTIGSTE REGEL: {strict_line}",
        forbidden_keywords,
        "",
        "\n".join(_format_syntax_section(registry_data, mode=normalized_mode)),
        "",
        "\n".join(_format_commands_section(registry_data)),
        "",
        "\n".join(_format_examples_section(mode=normalized_mode)),
    ]

    if allow_questions:
        sections.extend(
            ["", "\n".join(_format_clarifying_questions_section(ui_language=normalized_lang))]
        )

    if conversation_history:
        history_lines = _format_history_section(conversation_history)
        if history_lines:
            sections.extend(["", "\n".join(history_lines)])

    if current_code is not None and current_code.strip():
        sections.extend(["", "\n".join(_format_current_code_section(current_code))])

    if allow_questions:
        reminder_extra = (
            " (Only exception: a <<<QUESTIONS>>> ... <<<END_QUESTIONS>>> block strictly in English when clarification is needed.)"
            if normalized_lang == "en"
            else " (Einzige Ausnahme: ein <<<QUESTIONS>>> ... <<<END_QUESTIONS>>> Block strikt auf Deutsch bei unklarer Aufgabe.)"
        )
        sections.extend(["", f"ERINNERUNG: {strict_line}{reminder_extra}"])
    else:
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
    if _QODELY_ASSIGN_LINE_RE.match(line):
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
