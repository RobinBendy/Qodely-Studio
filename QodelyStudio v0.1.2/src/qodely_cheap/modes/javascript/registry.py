"""Zentrale Befehls-Registry (Single Source of Truth) für Qodely-Cheap (JavaScript-Modus).

Definiert alle eigenständigen JavaScript-Befehle (ES2022+) der Klassen A–M sowie
die Klassenmetadaten inklusive N (Namen und Text) und bietet deterministische
JSON- und Markdown-Exporte.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

ParamType = Literal["identifier", "module_name", "text", "number", "bool", "expr"]
CommandRole = Literal["statement", "expression", "both"]

REGISTRY_VERSION = "0.1.2-js"

CLASS_ORDER: tuple[str, ...] = (
    "N",
    "A",
    "B",
    "C",
    "D",
    "E",
    "F",
    "G",
    "H",
    "I",
    "J",
    "K",
    "L",
    "M",
)

CLASS_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "N": {
        "title": "Namen und Text",
        "description": (
            'Sonderklasse für Bezeichner- und Textliterale in der Form N"...". '
            "N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen. "
            "Mit {expr}-Interpolation wird deterministisch ein JS-Template-Literal (`...${expr}...`) erzeugt."
        ),
    },
    "A": {
        "title": "Allgemein & Laufzeit",
        "description": "Asynchrone Verzögerung, Platzhalter, Typprüfung (typeof) sowie JSON-Serialisierung/-Deserialisierung.",
    },
    "B": {
        "title": "Variablen, Typkonvertierung & String-Operationen",
        "description": "let/const-Bindungen, Verbundzuweisungen, Typkonvertierungen und ES2022-String-Methoden.",
    },
    "C": {
        "title": "Bedingungen & Verzweigungen",
        "description": "if / else if / else-Blöcke sowie bedingter Ternär-Ausdruck (cond ? t : f).",
    },
    "D": {
        "title": "Schleifen & Iteration",
        "description": "for..of- und while-Schleifen, kompakter Array-Range-Ausdruck sowie break/continue.",
    },
    "E": {
        "title": "Funktionen & Async/Await",
        "description": "Funktions- und Methodendefinitionen, return, Aufrufe, Arrow-Functions sowie async/await.",
    },
    "F": {
        "title": "Ein-/Ausgabe (Console)",
        "description": "Standard-, Fehler- und Warnungsausgabe über console.log, console.error und console.warn.",
    },
    "G": {
        "title": "Arrays, Objekte & Sets",
        "description": "Array-/Objekt-/Set-Literale, Indexzugriff, Länge, Array-Transformationen sowie Object.keys/values.",
    },
    "H": {
        "title": "Dateien (Node.js fs)",
        "description": "Synchrones Lesen, Schreiben und Existenzprüfung von Dateien über node:fs.",
    },
    "I": {
        "title": "Fehlerbehandlung (try/catch/finally/throw)",
        "description": "Strukturierte try/catch/finally-Ketten sowie Auslösen von Error-Instanzen mit throw.",
    },
    "J": {
        "title": "ES-Module (import/export)",
        "description": "Standard-Imports, benannte Imports und benannte Exports nach ES-Modul-Standard.",
    },
    "K": {
        "title": "Mathematik & Arithmetik",
        "description": "Grundrechenarten, Modulo, Potenz sowie Math-Funktionen (abs, round, floor, ceil, sqrt, min, max).",
    },
    "L": {
        "title": "Logik & Vergleiche",
        "description": "Strikte Gleichheit (=== / !==), Ordnungsvergleiche sowie logisches Und, Oder und Nicht.",
    },
    "M": {
        "title": "Klassen & Objektorientierung",
        "description": "ES2022-Klassen mit optionalem Auto-Konstruktor, new-Instanziierung, Attribut-/Methodenzugriff und instanceof.",
    },
}

SYNTAX_RULES_SUMMARY: dict[str, Any] = {
    "version": REGISTRY_VERSION,
    "mode": "javascript",
    "target": "ES2022+ JavaScript (Node.js / Browser)",
    "command_pattern": "[A-Ma-m][1-9][0-9]*",
    "name_and_text_literal": 'N"..." / n"..." (ausschließlich Namen/Text, niemals für Zahlen; {expr} -> Template Literal `...${expr}...`)',
    "numbers": "-?[0-9]+(\\.[0-9]+)?",
    "booleans": {"True": "true", "False": "false"},
    "null_literal": {"None": "null"},
    "self_reference": {"self": "this"},
    "direct_identifiers": 'Bezeichner direkt (z. B. B1(x, 10), M1(Konto, ...)) oder als N"..."',
    "dot_notation_and_calls": "obj.attr, fn(args), obj.methode(args) (auch als Statement)",
    "infix_operators": {
        "+": "+",
        "-": "-",
        "*": "*",
        "/": "/",
        "%": "%",
        "**": "**",
        "==": "===",
        "!=": "!==",
        "<": "<",
        "<=": "<=",
        ">": ">",
        ">=": ">=",
        "and": "&&",
        "or": "||",
        "not": "!",
    },
    "blocks": "{ ... }",
    "comments": "# ... -> // ...",
    "forbidden": [
        "N(123) oder N\"123\" in numerischen Parametern",
        "0er-Befehle (z. B. A0, B0)",
        "Rohstrings ohne N-Präfix",
    ],
}


@dataclass(frozen=True, slots=True)
class JSParamSpec:
    """Spezifikation eines einzelnen Befehlsparameters im JavaScript-Modus."""

    name: str
    param_type: ParamType
    required: bool = True
    variadic: bool = False
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialisiert die Parameterspezifikation als Dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class JSCommandSpec:
    """Vollständige, deterministische Spezifikation eines Qodely-Cheap-JS-Befehls."""

    id: str
    command_class: str
    number: int
    name: str
    description: str
    role: CommandRole
    params: tuple[JSParamSpec, ...] = ()
    has_block: bool = False
    chain_after: tuple[str, ...] = ()
    require_inside: tuple[str, ...] = ()
    auto_imports: tuple[str, ...] = ()
    js_template: str = ""
    examples: tuple[dict[str, str], ...] = ()
    error_conditions: tuple[str, ...] = ()

    @property
    def min_args(self) -> int:
        """Minimale Anzahl erforderlicher Argumente."""
        return sum(1 for p in self.params if p.required and not p.variadic)

    @property
    def max_args(self) -> int | None:
        """Maximale Anzahl Argumente oder None bei variadischen Parametern."""
        if any(p.variadic for p in self.params):
            return None
        return len(self.params)

    def signature_qodely(self) -> str:
        """Formatiert die kompakte Qodely-Cheap-Signatur dieses Befehls."""
        parts: list[str] = []
        for param in self.params:
            if param.variadic:
                parts.append(f"*{param.name}")
            elif not param.required:
                parts.append(f"{param.name}?")
            else:
                parts.append(param.name)
        block_suffix = " { ... }" if self.has_block else ""
        return f"{self.id}({', '.join(parts)}){block_suffix}"

    def to_dict(self) -> dict[str, Any]:
        """Serialisiert die Befehlsspezifikation deterministisch für JSON-Exporte."""
        return {
            "id": self.id,
            "class": self.command_class,
            "number": self.number,
            "name": self.name,
            "description": self.description,
            "role": self.role,
            "signature": self.signature_qodely(),
            "params": [p.to_dict() for p in self.params],
            "min_args": self.min_args,
            "max_args": self.max_args,
            "has_block": self.has_block,
            "chain_after": list(self.chain_after),
            "require_inside": list(self.require_inside),
            "auto_imports": list(self.auto_imports),
            "js_template": self.js_template,
            "examples": list(self.examples),
            "error_conditions": list(self.error_conditions),
        }


def _p(
    name: str,
    param_type: ParamType,
    *,
    required: bool = True,
    variadic: bool = False,
    description: str = "",
) -> JSParamSpec:
    return JSParamSpec(
        name=name,
        param_type=param_type,
        required=required,
        variadic=variadic,
        description=description,
    )


def _cmd(
    cmd_id: str,
    name: str,
    description: str,
    role: CommandRole,
    params: list[JSParamSpec],
    js_template: str,
    qodely_example: str,
    js_example: str,
    *,
    has_block: bool = False,
    chain_after: tuple[str, ...] = (),
    require_inside: tuple[str, ...] = (),
    auto_imports: tuple[str, ...] = (),
    error_conditions: list[str] | None = None,
) -> JSCommandSpec:
    command_class = cmd_id[0]
    number = int(cmd_id[1:])
    return JSCommandSpec(
        id=cmd_id,
        command_class=command_class,
        number=number,
        name=name,
        description=description,
        role=role,
        params=tuple(params),
        has_block=has_block,
        chain_after=chain_after,
        require_inside=require_inside,
        auto_imports=auto_imports,
        js_template=js_template,
        examples=({"qodely": qodely_example, "javascript": js_example},),
        error_conditions=tuple(error_conditions or ()),
    )


def _build_default_js_commands() -> list[JSCommandSpec]:
    """Erstellt alle eigenständigen JavaScript-Befehle (87 Befehle, Klassen A–M)."""
    return [
        # =====================================================================
        # Klasse A — Allgemein & Laufzeit (5 Befehle)
        # =====================================================================
        _cmd(
            "A1",
            "sleep_ms",
            "Pausiert asynchron für die angegebene Dauer in Millisekunden.",
            "both",
            [_p("ms", "number", description="Wartezeit in Millisekunden.")],
            "await new Promise(r => setTimeout(r, {ms}))",
            "E5(warten) { A1(100) }",
            "async function warten() {\n  await new Promise(r => setTimeout(r, 100));\n}",
            error_conditions=['N"..." als Millisekunden-Argument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "A2",
            "pass",
            "No-Op-Platzhalteranweisung (/* pass */).",
            "statement",
            [],
            "/* pass */",
            "C1(True) { A2() }",
            "if (true) {\n  /* pass */\n}",
        ),
        _cmd(
            "A3",
            "typeof",
            "Liefert den JavaScript-Typnamen eines Werts als String (typeof).",
            "expression",
            [_p("val", "expr", description="Zu prüfender Wert.")],
            "(typeof {val})",
            'B2(t, A3(42))',
            "const t = (typeof 42);",
        ),
        _cmd(
            "A4",
            "json_stringify",
            "Serialisiert einen Wert deterministisch als JSON-String.",
            "expression",
            [_p("val", "expr", description="Zu serialisierender Wert.")],
            "JSON.stringify({val})",
            'B2(raw, A4(G1(1, 2, 3)))',
            "const raw = JSON.stringify([1, 2, 3]);",
        ),
        _cmd(
            "A5",
            "json_parse",
            "Parst einen JSON-String in einen JavaScript-Wert.",
            "expression",
            [_p("text", "expr", description="JSON-Zeichenkette.")],
            "JSON.parse({text})",
            'B2(daten, A5(N"[1, 2]"))',
            'const daten = JSON.parse("[1, 2]");',
        ),
        # =====================================================================
        # Klasse B — Variablen, Typkonvertierung & Strings (14 Befehle)
        # =====================================================================
        _cmd(
            "B1",
            "let_assign",
            "Deklariert eine veränderliche Variable mit let oder weist einem Attribut/bestehenden Bezeichner einen neuen Wert zu.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname oder Attributziel (z. B. self.stand)."),
                _p("val", "expr", description="Zuzuweisender Wert."),
            ],
            "let {name} = {val};",
            "B1(x, 10)",
            "let x = 10;",
        ),
        _cmd(
            "B2",
            "const_assign",
            "Deklariert eine unveränderliche Konstante mit const.",
            "statement",
            [
                _p("name", "identifier", description="Konstantenname."),
                _p("val", "expr", description="Konstanter Wert."),
            ],
            "const {name} = {val};",
            "B2(pi, 3.14159)",
            "const pi = 3.14159;",
        ),
        _cmd(
            "B3",
            "add_assign",
            "Addiert einen Wert direkt auf eine Variable oder ein Attribut (+=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Attribut."),
                _p("val", "expr", description="Summand."),
            ],
            "{target} += {val};",
            "B1(s, 5) B3(s, 3)",
            "let s = 5;\ns += 3;",
        ),
        _cmd(
            "B4",
            "sub_assign",
            "Subtrahiert einen Wert direkt von einer Variable oder einem Attribut (-=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Attribut."),
                _p("val", "number", description="Subtrahend."),
            ],
            "{target} -= {val};",
            "B1(s, 10) B4(s, 4)",
            "let s = 10;\ns -= 4;",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B5",
            "mul_assign",
            "Multipliziert eine Variable oder ein Attribut direkt mit einem Faktor (*=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Attribut."),
                _p("val", "number", description="Faktor."),
            ],
            "{target} *= {val};",
            "B1(s, 3) B5(s, 2)",
            "let s = 3;\ns *= 2;",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B6",
            "to_number",
            "Konvertiert einen Wert in eine Zahl mit Number(val).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "Number({val})",
            'B2(n, B6(N"42"))',
            'const n = Number("42");',
        ),
        _cmd(
            "B7",
            "to_string",
            "Konvertiert einen Wert in eine Zeichenkette mit String(val).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "String({val})",
            "B2(s, B7(42))",
            "const s = String(42);",
        ),
        _cmd(
            "B8",
            "to_boolean",
            "Konvertiert einen Wert in einen Wahrheitswert mit Boolean(val).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "Boolean({val})",
            "B2(flag, B8(1))",
            "const flag = Boolean(1);",
        ),
        _cmd(
            "B9",
            "str_upper",
            "Wandelt eine Zeichenkette in Großbuchstaben um (toUpperCase).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.toUpperCase()",
            'B2(u, B9(N"hallo"))',
            'const u = "hallo".toUpperCase();',
        ),
        _cmd(
            "B10",
            "str_lower",
            "Wandelt eine Zeichenkette in Kleinbuchstaben um (toLowerCase).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.toLowerCase()",
            'B2(l, B10(N"HALLO"))',
            'const l = "HALLO".toLowerCase();',
        ),
        _cmd(
            "B11",
            "str_trim",
            "Entfernt führende und abschließende Leerzeichen (trim).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.trim()",
            'B2(t, B11(N"  hi  "))',
            'const t = "  hi  ".trim();',
        ),
        _cmd(
            "B12",
            "str_split",
            "Teilt eine Zeichenkette an einem Trennzeichen in ein Array (split).",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("sep", "expr", description="Trennzeichen."),
            ],
            "{s}.split({sep})",
            'B2(teile, B12(N"a,b,c", N","))',
            'const teile = "a,b,c".split(",");',
        ),
        _cmd(
            "B13",
            "arr_join",
            "Verbindet die Elemente eines Arrays mit einem Trennzeichen zu einem String (join).",
            "expression",
            [
                _p("arr", "expr", description="Array von Elementen."),
                _p("sep", "expr", description="Trennzeichen."),
            ],
            "{arr}.join({sep})",
            'B2(txt, B13(G1(N"a", N"b"), N"-"))',
            'const txt = ["a", "b"].join("-");',
        ),
        _cmd(
            "B14",
            "str_replace_all",
            "Ersetzt alle Vorkommen eines Teilstrings durch einen neuen String (replaceAll).",
            "expression",
            [
                _p("s", "expr", description="Ausgangsstring."),
                _p("old", "expr", description="Zu ersetzender Teilstring."),
                _p("new", "expr", description="Ersatzstring."),
            ],
            "{s}.replaceAll({old}, {new})",
            'B2(res, B14(N"a-b-c", N"-", N"_"))',
            'const res = "a-b-c".replaceAll("-", "_");',
        ),
        # =====================================================================
        # Klasse C — Bedingungen & Verzweigungen (4 Befehle)
        # =====================================================================
        _cmd(
            "C1",
            "if",
            "Startet eine bedingte Verzweigung (if).",
            "statement",
            [_p("cond", "expr", description="Bedingungsausdruck.")],
            "if ({cond}) {\n  ...\n}",
            'B1(x, 5) C1(x > 0) { F1(N"positiv") }',
            'let x = 5;\nif (x > 0) {\n  console.log("positiv");\n}',
            has_block=True,
        ),
        _cmd(
            "C2",
            "else_if",
            "Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an.",
            "statement",
            [_p("cond", "expr", description="Weitere Bedingung.")],
            "else if ({cond}) {\n  ...\n}",
            'B1(x, 0) C1(x > 0) { F1(N"+") } C2(x == 0) { F1(N"0") }',
            'let x = 0;\nif (x > 0) {\n  console.log("+");\n} else if (x === 0) {\n  console.log("0");\n}',
            has_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C3",
            "else",
            "Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an.",
            "statement",
            [],
            "else {\n  ...\n}",
            'B1(x, -1) C1(x > 0) { F1(N"+") } C3() { F1(N"-") }',
            'let x = -1;\nif (x > 0) {\n  console.log("+");\n} else {\n  console.log("-");\n}',
            has_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C4",
            "ternary",
            "Bedingter Ausdruck (cond ? t : f).",
            "expression",
            [
                _p("cond", "expr", description="Bedingung."),
                _p("t", "expr", description="Wert bei Wahr."),
                _p("f", "expr", description="Wert bei Falsch."),
            ],
            "({cond} ? {t} : {f})",
            'B2(label, C4(True, N"ja", N"nein"))',
            'const label = (true ? "ja" : "nein");',
        ),
        # =====================================================================
        # Klasse D — Schleifen & Iteration (5 Befehle)
        # =====================================================================
        _cmd(
            "D1",
            "for_of",
            "Iteriert mit for (const item of iter) über ein iterierbares Objekt.",
            "statement",
            [
                _p("var", "identifier", description="Laufvariablenname."),
                _p("iter", "expr", description="Iterierbarer Ausdruck (Array, Set, String, Range)."),
            ],
            "for (const {var} of {iter}) {\n  ...\n}",
            "D1(i, D3(3)) { F1(i) }",
            "for (const i of Array.from({ length: Math.max(0, 3) }, (_, i) => i)) {\n  console.log(i);\n}",
            has_block=True,
        ),
        _cmd(
            "D2",
            "while",
            "Wiederholt einen Block solange die Bedingung erfüllt ist (while).",
            "statement",
            [_p("cond", "expr", description="Schleifenbedingung.")],
            "while ({cond}) {\n  ...\n}",
            "B1(n, 3) D2(n > 0) { B4(n, 1) }",
            "let n = 3;\nwhile (n > 0) {\n  n -= 1;\n}",
            has_block=True,
        ),
        _cmd(
            "D3",
            "range",
            "Erzeugt ein kompaktes Zahlen-Array via Array.from(...) für (stop), (start, stop) oder (start, stop, step).",
            "expression",
            [
                _p("start", "number", description="Endwert (bei 1 Argument) oder Startwert."),
                _p("stop", "number", required=False, description="Exklusiver Endwert."),
                _p("step", "number", required=False, description="Schrittweite (ungleich 0)."),
            ],
            "Array.from({ length: ... }, (_, i) => ...)",
            "B2(nums, D3(1, 5))",
            "const nums = Array.from({ length: Math.max(0, (5) - (1)) }, (_, i) => (1) + i);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "D4",
            "break",
            "Bricht die unmittelbar umschließende Schleife ab (break;).",
            "statement",
            [],
            "break;",
            "D2(True) { D4() }",
            "while (true) {\n  break;\n}",
            require_inside=("D1", "D2"),
        ),
        _cmd(
            "D5",
            "continue",
            "Springt zur nächsten Iteration der umschließenden Schleife (continue;).",
            "statement",
            [],
            "continue;",
            "D1(i, D3(3)) { D5() }",
            "for (const i of Array.from({ length: Math.max(0, 3) }, (_, i) => i)) {\n  continue;\n}",
            require_inside=("D1", "D2"),
        ),
        # =====================================================================
        # Klasse E — Funktionen & Async/Await (6 Befehle)
        # =====================================================================
        _cmd(
            "E1",
            "function",
            "Definiert eine Funktion (function name(...)) oder innerhalb von M1 eine Klassenmethode (name(...)).",
            "statement",
            [
                _p("name", "identifier", description="Funktions- oder Methodenname."),
                _p("params", "identifier", required=False, variadic=True, description="Parameterliste."),
            ],
            "function {name}({params}) {\n  ...\n}",
            "E1(add, a, b) { E2(a + b) }",
            "function add(a, b) {\n  return a + b;\n}",
            has_block=True,
        ),
        _cmd(
            "E2",
            "return",
            "Gibt optional einen Wert aus einer Funktion oder Methode zurück.",
            "statement",
            [_p("val", "expr", required=False, description="Optionaler Rückgabewert.")],
            "return {val};",
            "E1(eins) { E2(1) }",
            "function eins() {\n  return 1;\n}",
            require_inside=("E1", "E5"),
        ),
        _cmd(
            "E3",
            "call",
            "Ruft eine Funktion mit beliebig vielen Argumenten auf.",
            "both",
            [
                _p("name", "identifier", description="Funktionsname."),
                _p("args", "expr", required=False, variadic=True, description="Aufrufargumente."),
            ],
            "{name}({args})",
            "E1(id, x) { E2(x) } B2(r, E3(id, 42))",
            "function id(x) {\n  return x;\n}\nconst r = id(42);",
        ),
        _cmd(
            "E4",
            "arrow",
            "Definiert eine kompakte Arrow-Function mit einem Parameter und Ausdrucksrumpf.",
            "expression",
            [
                _p("param", "identifier", description="Parametername."),
                _p("body", "expr", description="Ausdrucksrumpf."),
            ],
            "(({param}) => {body})",
            "B2(dbl, E4(x, x * 2))",
            "const dbl = ((x) => x * 2);",
        ),
        _cmd(
            "E5",
            "async_function",
            "Definiert eine asynchrone Funktion (async function name(...)) oder innerhalb von M1 eine async-Methode.",
            "statement",
            [
                _p("name", "identifier", description="Funktions- oder Methodenname."),
                _p("params", "identifier", required=False, variadic=True, description="Parameterliste."),
            ],
            "async function {name}({params}) {\n  ...\n}",
            "E5(lade, x) { E2(x) }",
            "async function lade(x) {\n  return x;\n}",
            has_block=True,
        ),
        _cmd(
            "E6",
            "await",
            "Wartet auf das Ergebnis einer Promise in einem Ausdruck ((await expr)).",
            "both",
            [_p("expr", "expr", description="Promise-Ausdruck.")],
            "(await {expr})",
            "E5(run, p) { B2(v, E6(p)) E2(v) }",
            "async function run(p) {\n  const v = (await p);\n  return v;\n}",
        ),
        # =====================================================================
        # Klasse F — Ein-/Ausgabe (3 Befehle)
        # =====================================================================
        _cmd(
            "F1",
            "console_log",
            "Gibt einen oder mehrere Werte auf der Standardausgabe aus (console.log).",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Auszugebende Werte.")],
            "console.log({vals});",
            'F1(N"Hallo Welt")',
            'console.log("Hallo Welt");',
        ),
        _cmd(
            "F2",
            "console_error",
            "Gibt eine Fehlermeldung über console.error aus.",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Fehlerwerte.")],
            "console.error({vals});",
            'F2(N"Fehler aufgetreten")',
            'console.error("Fehler aufgetreten");',
        ),
        _cmd(
            "F3",
            "console_warn",
            "Gibt eine Warnung über console.warn aus.",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Warnwerte.")],
            "console.warn({vals});",
            'F3(N"Achtung")',
            'console.warn("Achtung");',
        ),
        # =====================================================================
        # Klasse G — Arrays, Objekte & Sets (12 Befehle)
        # =====================================================================
        _cmd(
            "G1",
            "array",
            "Erstellt ein Array-Literal ([...]).",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Array-Elemente.")],
            "[{items}]",
            "B2(arr, G1(1, 2, 3))",
            "const arr = [1, 2, 3];",
        ),
        _cmd(
            "G2",
            "object",
            "Erstellt ein Objekt-Literal aus abwechselnden Schlüssel-Wert-Paaren ({ k: v, ... }).",
            "expression",
            [_p("kv", "expr", required=False, variadic=True, description="Gerade Anzahl aus Schlüssel und Wert.")],
            "{ {k}: {v}, ... }",
            'B2(user, G2(N"name", N"Ada", N"alter", 36))',
            'const user = { "name": "Ada", "alter": 36 };',
            error_conditions=["Ungerade Anzahl an Schlüssel-/Wert-Argumenten wird abgelehnt (VAL007)."],
        ),
        _cmd(
            "G3",
            "set",
            "Erstellt eine neue Set-Instanz (new Set([...])).",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Elemente des Sets.")],
            "new Set([{items}])",
            "B2(s, G3(1, 2, 2))",
            "const s = new Set([1, 2, 2]);",
        ),
        _cmd(
            "G4",
            "index_get",
            "Liest ein Element per Index oder Schlüssel aus einem Array oder Objekt (col[idx]).",
            "expression",
            [
                _p("col", "expr", description="Array, Objekt oder String."),
                _p("idx", "expr", description="Index oder Schlüssel."),
            ],
            "{col}[{idx}]",
            "B2(arr, G1(10, 20)) B2(first, G4(arr, 0))",
            "const arr = [10, 20];\nconst first = arr[0];",
        ),
        _cmd(
            "G5",
            "index_set",
            "Setzt ein Element per Index oder Schlüssel in einem Array oder Objekt (col[idx] = val;).",
            "statement",
            [
                _p("col", "expr", description="Array oder Objekt."),
                _p("idx", "expr", description="Index oder Schlüssel."),
                _p("val", "expr", description="Neuer Wert."),
            ],
            "{col}[{idx}] = {val};",
            "B1(arr, G1(1, 2)) G5(arr, 0, 99)",
            "let arr = [1, 2];\narr[0] = 99;",
        ),
        _cmd(
            "G6",
            "length",
            "Liefert die Länge eines Arrays oder Strings (col.length).",
            "expression",
            [_p("col", "expr", description="Array oder String.")],
            "{col}.length",
            "B2(n, G6(G1(1, 2, 3)))",
            "const n = [1, 2, 3].length;",
        ),
        _cmd(
            "G7",
            "arr_push",
            "Hängt ein Element an das Ende eines Arrays an (arr.push(item);).",
            "statement",
            [
                _p("arr", "expr", description="Ziel-Array."),
                _p("item", "expr", description="Anzuhängendes Element."),
            ],
            "{arr}.push({item});",
            "B2(arr, G1(1)) G7(arr, 2)",
            "const arr = [1];\narr.push(2);",
        ),
        _cmd(
            "G8",
            "arr_pop",
            "Entfernt das letzte Element eines Arrays und gibt es zurück (arr.pop()).",
            "both",
            [_p("arr", "expr", description="Ziel-Array.")],
            "{arr}.pop()",
            "B2(arr, G1(1, 2)) B2(last, G8(arr))",
            "const arr = [1, 2];\nconst last = arr.pop();",
        ),
        _cmd(
            "G9",
            "arr_map",
            "Transformiert jedes Element eines Arrays mit einer Callback-Funktion (arr.map(fn)).",
            "expression",
            [
                _p("arr", "expr", description="Quell-Array."),
                _p("fn", "expr", description="Transformationsfunktion."),
            ],
            "{arr}.map({fn})",
            "B2(res, G9(G1(1, 2, 3), E4(x, x * 2)))",
            "const res = [1, 2, 3].map(((x) => x * 2));",
        ),
        _cmd(
            "G10",
            "arr_filter",
            "Filtert Elemente eines Arrays anhand einer Prädikatfunktion (arr.filter(fn)).",
            "expression",
            [
                _p("arr", "expr", description="Quell-Array."),
                _p("fn", "expr", description="Prädikatfunktion."),
            ],
            "{arr}.filter({fn})",
            "B2(res, G10(G1(1, 2, 3, 4), E4(x, x > 2)))",
            "const res = [1, 2, 3, 4].filter(((x) => x > 2));",
        ),
        _cmd(
            "G11",
            "object_keys",
            "Liefert ein Array aller eigenen Schlüssel eines Objekts (Object.keys(obj)).",
            "expression",
            [_p("obj", "expr", description="Quellobjekt.")],
            "Object.keys({obj})",
            'B2(ks, G11(G2(N"a", 1)))',
            'const ks = Object.keys({ "a": 1 });',
        ),
        _cmd(
            "G12",
            "object_values",
            "Liefert ein Array aller eigenen Werte eines Objekts (Object.values(obj)).",
            "expression",
            [_p("obj", "expr", description="Quellobjekt.")],
            "Object.values({obj})",
            'B2(vs, G12(G2(N"a", 1)))',
            'const vs = Object.values({ "a": 1 });',
        ),
        # =====================================================================
        # Klasse H — Dateien / Node.js fs (3 Befehle)
        # =====================================================================
        _cmd(
            "H1",
            "read_file",
            "Liest eine UTF-8-Textdatei synchron über Node.js node:fs.",
            "expression",
            [_p("path", "expr", description="Dateipfad.")],
            'fs.readFileSync({path}, "utf8")',
            'B2(txt, H1(N"daten.txt"))',
            'import fs from "node:fs";\n\nconst txt = fs.readFileSync("daten.txt", "utf8");',
            auto_imports=('import fs from "node:fs";',),
        ),
        _cmd(
            "H2",
            "write_file",
            "Schreibt Text synchron als UTF-8 in eine Datei über Node.js node:fs.",
            "statement",
            [
                _p("path", "expr", description="Dateipfad."),
                _p("content", "expr", description="Zu schreibender Inhalt."),
            ],
            'fs.writeFileSync({path}, String({content}), "utf8");',
            'H2(N"out.txt", N"Hallo")',
            'import fs from "node:fs";\n\nfs.writeFileSync("out.txt", String("Hallo"), "utf8");',
            auto_imports=('import fs from "node:fs";',),
        ),
        _cmd(
            "H3",
            "file_exists",
            "Prüft synchron, ob ein Dateipfad existiert (fs.existsSync).",
            "expression",
            [_p("path", "expr", description="Dateipfad.")],
            "fs.existsSync({path})",
            'B2(ok, H3(N"daten.txt"))',
            'import fs from "node:fs";\n\nconst ok = fs.existsSync("daten.txt");',
            auto_imports=('import fs from "node:fs";',),
        ),
        # =====================================================================
        # Klasse I — Fehlerbehandlung (4 Befehle)
        # =====================================================================
        _cmd(
            "I1",
            "try",
            "Startet einen geschützten try-Block.",
            "statement",
            [],
            "try {\n  ...\n}",
            'I1() { I4(N"oops") } I2(err) { F2(err) }',
            'try {\n  throw new Error("oops");\n} catch (err) {\n  console.error(err);\n}',
            has_block=True,
        ),
        _cmd(
            "I2",
            "catch",
            "Fängt Fehler aus einem vorausgehenden try-Block (catch (err) oder catch).",
            "statement",
            [_p("err", "identifier", required=False, description="Optionaler Name der Fehlervariable.")],
            "catch ({err}) {\n  ...\n}",
            'I1() { F1(N"ok") } I2(e) { F2(e) }',
            'try {\n  console.log("ok");\n} catch (e) {\n  console.error(e);\n}',
            has_block=True,
            chain_after=("I1",),
        ),
        _cmd(
            "I3",
            "finally",
            "Führt Aufräumcode unabhängig von Erfolg oder Fehler nach try/catch aus.",
            "statement",
            [],
            "finally {\n  ...\n}",
            'I1() { F1(N"run") } I3() { F1(N"done") }',
            'try {\n  console.log("run");\n} finally {\n  console.log("done");\n}',
            has_block=True,
            chain_after=("I1", "I2"),
        ),
        _cmd(
            "I4",
            "throw_error",
            "Wirft eine neue JavaScript-Error-Instanz (throw new Error(msg);).",
            "statement",
            [_p("msg", "expr", description="Fehlermeldung.")],
            "throw new Error({msg});",
            'I4(N"Ungültiger Zustand")',
            'throw new Error("Ungültiger Zustand");',
        ),
        # =====================================================================
        # Klasse J — ES-Module (3 Befehle)
        # =====================================================================
        _cmd(
            "J1",
            "import_default",
            "Importiert den Default-Export eines ES-Moduls unter einem Alias.",
            "statement",
            [
                _p("mod", "module_name", description="Modulbezeichner oder Pfad (z. B. node:path)."),
                _p("alias", "identifier", description="Lokaler Aliasname."),
            ],
            'import {alias} from "{mod}";',
            'J1(N"node:path", path)',
            'import path from "node:path";',
        ),
        _cmd(
            "J2",
            "import_named",
            "Importiert ein benanntes Symbol aus einem ES-Modul.",
            "statement",
            [
                _p("mod", "module_name", description="Modulbezeichner oder Pfad."),
                _p("sym", "identifier", description="Zu importierendes Symbol."),
            ],
            'import { {sym} } from "{mod}";',
            'J2(N"node:fs", readFileSync)',
            'import { readFileSync } from "node:fs";',
        ),
        _cmd(
            "J3",
            "export_named",
            "Exportiert ein lokales Symbol als benannten ES-Modul-Export.",
            "statement",
            [_p("sym", "identifier", description="Zu exportierendes Symbol.")],
            "export { {sym} };",
            "B2(version, 1) J3(version)",
            "const version = 1;\nexport { version };",
        ),
        # =====================================================================
        # Klasse K — Mathematik & Arithmetik (13 Befehle)
        # =====================================================================
        _cmd(
            "K1",
            "add",
            "Addiert zwei oder mehr Ausdrücke (a + b + ...).",
            "expression",
            [
                _p("a", "expr", description="Erster Summand."),
                _p("b", "expr", description="Zweiter Summand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Summanden."),
            ],
            "({a} + {b}[ + ...])",
            "B2(s, K1(1, 2, 3))",
            "const s = (1 + 2 + 3);",
        ),
        _cmd(
            "K2",
            "sub",
            "Subtrahiert den zweiten numerischen Ausdruck vom ersten (a - b).",
            "expression",
            [
                _p("a", "number", description="Minuend."),
                _p("b", "number", description="Subtrahend."),
            ],
            "({a} - {b})",
            "B2(d, K2(10, 4))",
            "const d = (10 - 4);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K3",
            "mul",
            "Multipliziert zwei oder mehr Ausdrücke (a * b * ...).",
            "expression",
            [
                _p("a", "number", description="Erster Faktor."),
                _p("b", "number", description="Zweiter Faktor."),
                _p("more", "number", required=False, variadic=True, description="Weitere Faktoren."),
            ],
            "({a} * {b}[ * ...])",
            "B2(p, K3(2, 3, 4))",
            "const p = (2 * 3 * 4);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K4",
            "div",
            "Dividiert den ersten numerischen Ausdruck durch den zweiten (a / b).",
            "expression",
            [
                _p("a", "number", description="Dividend."),
                _p("b", "number", description="Divisor."),
            ],
            "({a} / {b})",
            "B2(q, K4(7, 2))",
            "const q = (7 / 2);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K5",
            "mod",
            "Berechnet den Divisionsrest (a % b).",
            "expression",
            [
                _p("a", "number", description="Dividend."),
                _p("b", "number", description="Divisor."),
            ],
            "({a} % {b})",
            "B2(r, K5(7, 2))",
            "const r = (7 % 2);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K6",
            "pow",
            "Berechnet die Potenz (base ** exp).",
            "expression",
            [
                _p("base", "number", description="Basis."),
                _p("exp", "number", description="Exponent."),
            ],
            "({base} ** {exp})",
            "B2(p, K6(2, 8))",
            "const p = (2 ** 8);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K7",
            "abs",
            "Berechnet den Betrag einer Zahl (Math.abs).",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "Math.abs({val})",
            "B2(a, K7(-5))",
            "const a = Math.abs(-5);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K8",
            "round",
            "Rundet eine Zahl kaufmännisch zur nächsten Ganzzahl (Math.round).",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "Math.round({val})",
            "B2(r, K8(3.6))",
            "const r = Math.round(3.6);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K9",
            "floor",
            "Rundet eine Zahl ab (Math.floor).",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "Math.floor({val})",
            "B2(f, K9(3.9))",
            "const f = Math.floor(3.9);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K10",
            "ceil",
            "Rundet eine Zahl auf (Math.ceil).",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "Math.ceil({val})",
            "B2(c, K10(3.1))",
            "const c = Math.ceil(3.1);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K11",
            "sqrt",
            "Berechnet die Quadratwurzel einer Zahl (Math.sqrt).",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "Math.sqrt({val})",
            "B2(w, K11(16))",
            "const w = Math.sqrt(16);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K12",
            "min",
            "Ermittelt das Minimum aus zwei oder mehr Zahlen (Math.min).",
            "expression",
            [
                _p("a", "number", description="Erster Wert."),
                _p("b", "number", description="Zweiter Wert."),
                _p("more", "number", required=False, variadic=True, description="Weitere Werte."),
            ],
            "Math.min({a}, {b}[, ...])",
            "B2(m, K12(3, 1, 5))",
            "const m = Math.min(3, 1, 5);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K13",
            "max",
            "Ermittelt das Maximum aus zwei oder mehr Zahlen (Math.max).",
            "expression",
            [
                _p("a", "number", description="Erster Wert."),
                _p("b", "number", description="Zweiter Wert."),
                _p("more", "number", required=False, variadic=True, description="Weitere Werte."),
            ],
            "Math.max({a}, {b}[, ...])",
            "B2(m, K13(3, 1, 5))",
            "const m = Math.max(3, 1, 5);",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        # =====================================================================
        # Klasse L — Logik & Vergleiche (9 Befehle)
        # =====================================================================
        _cmd(
            "L1",
            "eq",
            "Prüft strikte Gleichheit (===).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} === {b})",
            "B2(ok, L1(1, 1))",
            "const ok = (1 === 1);",
        ),
        _cmd(
            "L2",
            "ne",
            "Prüft strikte Ungleichheit (!==).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} !== {b})",
            "B2(ok, L2(1, 2))",
            "const ok = (1 !== 2);",
        ),
        _cmd(
            "L3",
            "gt",
            "Prüft größer als (>).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} > {b})",
            "B2(ok, L3(5, 2))",
            "const ok = (5 > 2);",
        ),
        _cmd(
            "L4",
            "ge",
            "Prüft größer oder gleich (>=).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} >= {b})",
            "B2(ok, L4(5, 5))",
            "const ok = (5 >= 5);",
        ),
        _cmd(
            "L5",
            "lt",
            "Prüft kleiner als (<).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} < {b})",
            "B2(ok, L5(2, 5))",
            "const ok = (2 < 5);",
        ),
        _cmd(
            "L6",
            "le",
            "Prüft kleiner oder gleich (<=).",
            "expression",
            [
                _p("a", "expr", description="Linker Operand."),
                _p("b", "expr", description="Rechter Operand."),
            ],
            "({a} <= {b})",
            "B2(ok, L6(2, 2))",
            "const ok = (2 <= 2);",
        ),
        _cmd(
            "L7",
            "and",
            "Logisches Und (&&) für zwei oder mehr Ausdrücke.",
            "expression",
            [
                _p("a", "expr", description="Erster Operand."),
                _p("b", "expr", description="Zweiter Operand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Operanden."),
            ],
            "({a} && {b}[ && ...])",
            "B2(ok, L7(True, False))",
            "const ok = (true && false);",
        ),
        _cmd(
            "L8",
            "or",
            "Logisches Oder (||) für zwei oder mehr Ausdrücke.",
            "expression",
            [
                _p("a", "expr", description="Erster Operand."),
                _p("b", "expr", description="Zweiter Operand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Operanden."),
            ],
            "({a} || {b}[ || ...])",
            "B2(ok, L8(False, True))",
            "const ok = (false || true);",
        ),
        _cmd(
            "L9",
            "not",
            "Logische Negation (!a).",
            "expression",
            [_p("a", "expr", description="Zu negierender Ausdruck.")],
            "(!{a})",
            "B2(ok, L9(False))",
            "const ok = (!false);",
        ),
        # =====================================================================
        # Klasse M — Klassen & Objektorientierung (6 Befehle)
        # =====================================================================
        _cmd(
            "M1",
            "class",
            "Definiert eine ES2022-Klasse. Großbuchstaben-Argumente ergeben extends Base; Kleinbuchstaben-Argumente erzeugen einen Auto-Konstruktor.",
            "statement",
            [
                _p("Name", "identifier", description="Klassenname."),
                _p(
                    "bases_or_fields",
                    "identifier",
                    required=False,
                    variadic=True,
                    description="Optionale Basisklasse (Großbuchstabe) und/oder Konstruktorfelder (Kleinbuchstaben).",
                ),
            ],
            "class {Name}[ extends {Base}] {\n  ...\n}",
            'M1(Punkt, x, y) { E1(summe) { E2(self.x + self.y) } }',
            "class Punkt {\n  constructor(x, y) {\n    this.x = x;\n    this.y = y;\n  }\n  summe() {\n    return this.x + this.y;\n  }\n}",
            has_block=True,
        ),
        _cmd(
            "M2",
            "new_instance",
            "Instanziiert eine Klasse mit new Cls(...).",
            "expression",
            [
                _p("Cls", "identifier", description="Klassenname."),
                _p("args", "expr", required=False, variadic=True, description="Konstruktorargumente."),
            ],
            "new {Cls}({args})",
            "M1(Punkt, x, y) { A2() } B2(p, M2(Punkt, 3, 4))",
            "class Punkt {\n  constructor(x, y) {\n    this.x = x;\n    this.y = y;\n  }\n  /* pass */\n}\nconst p = new Punkt(3, 4);",
        ),
        _cmd(
            "M3",
            "get_attr",
            "Liest ein Attribut eines Objekts (obj.attr).",
            "expression",
            [
                _p("obj", "expr", description="Zielobjekt."),
                _p("attr", "identifier", description="Attributname."),
            ],
            "{obj}.{attr}",
            'B2(o, G2(N"x", 10)) B2(v, M3(o, x))',
            'const o = { "x": 10 };\nconst v = o.x;',
        ),
        _cmd(
            "M4",
            "set_attr",
            "Setzt ein Attribut eines Objekts (obj.attr = val;).",
            "statement",
            [
                _p("obj", "expr", description="Zielobjekt."),
                _p("attr", "identifier", description="Attributname."),
                _p("val", "expr", description="Neuer Wert."),
            ],
            "{obj}.{attr} = {val};",
            'B2(o, G2(N"x", 10)) M4(o, x, 20)',
            'const o = { "x": 10 };\no.x = 20;',
        ),
        _cmd(
            "M5",
            "call_method",
            "Ruft eine Methode eines Objekts auf (obj.method(...)).",
            "both",
            [
                _p("obj", "expr", description="Zielobjekt."),
                _p("method", "identifier", description="Methodenname."),
                _p("args", "expr", required=False, variadic=True, description="Methodenargumente."),
            ],
            "{obj}.{method}({args})",
            'B2(s, M5(N"hi", toUpperCase))',
            'const s = "hi".toUpperCase();',
        ),
        _cmd(
            "M6",
            "instanceof",
            "Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)).",
            "expression",
            [
                _p("obj", "expr", description="Zu prüfendes Objekt."),
                _p("Cls", "identifier", description="Klassenname."),
            ],
            "({obj} instanceof {Cls})",
            "M1(Box) { A2() } B2(b, M2(Box)) B2(ok, M6(b, Box))",
            "class Box {\n  /* pass */\n}\nconst b = new Box();\nconst ok = (b instanceof Box);",
        ),
    ]


class JSCommandRegistry:
    """Deterministische Befehls-Registry für den eigenständigen JavaScript-Modus."""

    def __init__(self, commands: list[JSCommandSpec] | None = None) -> None:
        specs = _build_default_js_commands() if commands is None else commands
        self._commands: dict[str, JSCommandSpec] = {}
        for spec in specs:
            if spec.id in self._commands:
                raise ValueError(f"Doppelte JS-Befehls-ID in Registry: {spec.id}")
            self._commands[spec.id] = spec

    def get(self, command_id: str) -> JSCommandSpec | None:
        """Liefert die Spezifikation für eine Befehls-ID (Groß-/Kleinschreibung egal) oder None."""
        return self._commands.get(command_id.upper())

    def __contains__(self, command_id: str) -> bool:
        return isinstance(command_id, str) and command_id.upper() in self._commands

    def __len__(self) -> int:
        return len(self._commands)

    def list_all(self) -> list[JSCommandSpec]:
        """Liefert alle JS-Befehle in deterministischer Klassen- und Nummernreihenfolge."""
        return sorted(
            self._commands.values(),
            key=lambda s: (s.command_class, s.number),
        )

    def list_by_class(self, command_class: str) -> list[JSCommandSpec]:
        """Liefert alle JS-Befehle einer bestimmten Klasse in numerischer Reihenfolge."""
        return sorted(
            (s for s in self._commands.values() if s.command_class == command_class),
            key=lambda s: s.number,
        )

    def count_by_class(self) -> dict[str, int]:
        """Zählt alle registrierten JS-Befehle je Klasse A–M."""
        counts: dict[str, int] = {}
        for cls in CLASS_ORDER:
            if cls == "N":
                continue
            counts[cls] = len(self.list_by_class(cls))
        return counts

    def to_json_dict(self) -> dict[str, Any]:
        """Exportiert die vollständige maschinenlesbare JS-Befehlsreferenz als Dictionary."""
        classes_payload: dict[str, Any] = {}
        for cls in CLASS_ORDER:
            meta = CLASS_DESCRIPTIONS[cls]
            if cls == "N":
                classes_payload[cls] = {
                    "id": "N",
                    "title": meta["title"],
                    "description": meta["description"],
                    "is_literal_class": True,
                    "command_count": 0,
                    "commands": [],
                }
            else:
                cls_cmds = self.list_by_class(cls)
                classes_payload[cls] = {
                    "id": cls,
                    "title": meta["title"],
                    "description": meta["description"],
                    "is_literal_class": False,
                    "command_count": len(cls_cmds),
                    "commands": [c.id for c in cls_cmds],
                }

        all_cmds = self.list_all()
        return {
            "version": REGISTRY_VERSION,
            "mode": "javascript",
            "total_commands": len(all_cmds),
            "syntax_rules": dict(SYNTAX_RULES_SUMMARY),
            "classes": classes_payload,
            "commands": [spec.to_dict() for spec in all_cmds],
        }

    def to_markdown(self) -> str:
        """Exportiert eine vollständige, deterministische Markdown-Referenz für den JS-Modus."""
        all_cmds = self.list_all()
        lines: list[str] = [
            "# Qodely-Cheap — JavaScript-Befehlsreferenz (`COMMAND_REFERENCE_JS.md`)",
            "",
            "> **Modus:** JavaScript (`javascript`, ES2022+)  ",
            f"> **Version:** {REGISTRY_VERSION}  ",
            f"> **Gesamtanzahl Befehle:** {len(all_cmds)} (Klassen `A`–`M` + Literalklasse `N`)",
            "",
            "---",
            "",
            "## Übersicht der Klassen (`N` und `A`–`M`)",
            "",
            "| Klasse | Titel | Befehle | Beschreibung |",
            "|---|---|---|---|",
        ]

        for cls in CLASS_ORDER:
            meta = CLASS_DESCRIPTIONS[cls]
            count_label = 'Literal `N"..."`' if cls == "N" else str(len(self.list_by_class(cls)))
            lines.append(f"| `{cls}` | {meta['title']} | {count_label} | {meta['description']} |")

        lines.extend(
            [
                "",
                "---",
                "",
                "## Sonderklasse `N` — Namen und Text",
                "",
                CLASS_DESCRIPTIONS["N"]["description"],
                "",
                '- Gültig: `N"mein_name"`, `N"Hallo Welt"`, `N"Kontostand: {this.stand} EUR"`',
                '- Verboten: `N(10)`, `N1`, Rohstrings `"Hallo"`, sowie `N"10"` für numerische Parameter.',
                "",
            ]
        )

        for cls in CLASS_ORDER:
            if cls == "N":
                continue
            meta = CLASS_DESCRIPTIONS[cls]
            cls_cmds = self.list_by_class(cls)
            lines.extend(
                [
                    "---",
                    "",
                    f"## Klasse `{cls}` — {meta['title']} ({len(cls_cmds)} Befehle)",
                    "",
                    meta["description"],
                    "",
                    "| ID | Name | Rolle | Signatur | JavaScript-Ziel | Beschreibung |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for spec in cls_cmds:
                sig = spec.signature_qodely().replace("|", "\\|")
                tmpl = spec.js_template.replace("\n", " \\n ").replace("|", "\\|")
                desc = spec.description.replace("|", "\\|")
                lines.append(f"| `{spec.id}` | `{spec.name}` | `{spec.role}` | `{sig}` | `{tmpl}` | {desc} |")

            lines.append("")
            for spec in cls_cmds:
                lines.append(f"### `{spec.id}` — `{spec.name}`")
                lines.append("")
                lines.append(spec.description)
                lines.append("")
                lines.append(f"- **Rolle:** `{spec.role}`")
                lines.append(f"- **Signatur:** `{spec.signature_qodely()}`")
                lines.append(f"- **JavaScript-Vorlage:** `{spec.js_template.replace(chr(10), ' / ')}`")
                if spec.auto_imports:
                    imports_str = ", ".join(f"`{imp}`" for imp in spec.auto_imports)
                    lines.append(f"- **Auto-Imports:** {imports_str}")
                if spec.chain_after:
                    lines.append(f"- **Kette nach:** {', '.join(f'`{c}`' for c in spec.chain_after)}")
                if spec.require_inside:
                    lines.append(f"- **Nur innerhalb von:** {', '.join(f'`{c}`' for c in spec.require_inside)}")
                if spec.examples:
                    ex = spec.examples[0]
                    lines.append(f"- **Beispiel (Qodely-Cheap):** `{ex['qodely']}`")
                    js_one_line = ex["javascript"].replace("\n", " ; ")
                    lines.append(f"- **Beispiel (JavaScript):** `{js_one_line}`")
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"


DEFAULT_JS_REGISTRY = JSCommandRegistry()


def get_default_js_registry() -> JSCommandRegistry:
    """Liefert die globale Standard-Instanz der JavaScript-CommandRegistry."""
    return DEFAULT_JS_REGISTRY
