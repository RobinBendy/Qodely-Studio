"""Zentrale Befehls-Registry (Single Source of Truth) für Qodely-Cheap (Python-Modus).

Definiert alle 131 Befehle der Klassen A–M sowie die Klassenmetadaten inklusive N
(Namen und Text) und bietet deterministische JSON- und Markdown-Exporte.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

ParamType = Literal["identifier", "module_name", "text", "number", "bool", "expr"]
CommandRole = Literal["statement", "expression", "both"]

REGISTRY_VERSION = "0.1.1"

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
            "N steht ausschließlich für Namen und Zeichenketten, niemals für Zahlen."
        ),
    },
    "A": {
        "title": "Programmsteuerung & Laufzeit",
        "description": "Kontrolle über Programmausführung, Kontextmanager, Scope-Deklarationen und Objekt-Metadaten.",
    },
    "B": {
        "title": "Variablen, Typkonvertierung & String-Operationen",
        "description": "Variablenzuweisungen, Rechenzuweisungen, Typumwandlungen und Zeichenkettenmethoden.",
    },
    "C": {
        "title": "Bedingungen & Verzweigungen",
        "description": "Bedingte Ausführung mit if/elif/else-Blöcken sowie bedingter Ausdruck (Ternary).",
    },
    "D": {
        "title": "Schleifen & Iteration",
        "description": "for- und while-Schleifen, Schleifensteuerung sowie Python-Iterationshelfer.",
    },
    "E": {
        "title": "Funktionen, Lambdas & funktionale Helfer",
        "description": "Funktionsdefinitionen, Rückgaben, Generatoren, Aufrufe, Keyword-Argumente und map/filter.",
    },
    "F": {
        "title": "Ein-/Ausgabe & Formatierung",
        "description": "Standardausgabe, Benutzereingabe, Fehlerausgabe und String-/Wertformatierung.",
    },
    "G": {
        "title": "Datenstrukturen & Collections",
        "description": "Listen, Dictionaries, Sets, Tupel, Indizierung, Slicing, Listenmethoden und Comprehensions.",
    },
    "H": {
        "title": "Datei- & Verzeichnisoperationen",
        "description": "Lesen, Schreiben, Anhängen, Zeilenlesen und Verzeichnisverwaltung über pathlib/open.",
    },
    "I": {
        "title": "Fehlerbehandlung (Exceptions)",
        "description": "Strukturierte try/except/else/finally-Ketten sowie Auslösen von Ausnahmen mit raise.",
    },
    "J": {
        "title": "Module, Imports & Modulaufrufe",
        "description": "Importieren von Modulen und Symbolen sowie Aufruf und Zugriff auf Modulmitglieder.",
    },
    "K": {
        "title": "Mathematik & Arithmetik",
        "description": "Grundrechenarten, Potenz, Rundung, math-Funktionen sowie min/max/sum.",
    },
    "L": {
        "title": "Vergleiche & Logik",
        "description": "Vergleichs-, Logik-, Zugehörigkeits- und Identitätsoperatoren sowie all/any.",
    },
    "M": {
        "title": "Klassen & Objektorientierung (OOP)",
        "description": "Klassendefinitionen, Instanziierung, Attribut- und Methodenzugriff, super() und Introspektion.",
    },
}

SYNTAX_RULES_SUMMARY: dict[str, Any] = {
    "version": REGISTRY_VERSION,
    "mode": "python",
    "command_pattern": "[A-Ma-m][1-9][0-9]*",
    "name_and_text_literal": 'N"..." / n"..." (ausschließlich Namen/Text, niemals für Zahlen; unterstützt {expr}-Interpolation)',
    "numbers": "-?[0-9]+(\\.[0-9]+)?",
    "booleans": ["True", "False"],
    "none_literal": "None",
    "variable_reference": "[a-z_][a-zA-Z0-9_]* | [A-Z][a-zA-Z0-9_]* (nicht [A-Z][0-9]+)",
    "direct_identifiers": "Bezeichner in Parameterposition wahlweise direkt (z. B. B1(x, 10), M1(Konto, ...)) oder als N\"...\"",
    "dot_notation_and_calls": "obj.attr, fn(args), obj.methode(args) (auch als Statement)",
    "infix_operators": [
        "or",
        "and",
        "not",
        "==",
        "!=",
        "<",
        "<=",
        ">",
        ">=",
        "in",
        "not in",
        "is",
        "is not",
        "+",
        "-",
        "*",
        "/",
        "//",
        "%",
        "**",
    ],
    "class_shorthands": "M1(Name, Basisklasse, feld1, feld2){...} erzeugt Auto-__init__; E1 in M1 ergänzt automatisch self",
    "blocks": "{ ... }",
    "comments": "# ...",
    "optional_semicolon": ";",
    "chains": {
        "conditional": ["C1", "C2", "C3"],
        "exception": ["I1", "I2", "I4", "I3"],
    },
}


@dataclass(frozen=True, slots=True)
class ParamSpec:
    """Beschreibung eines einzelnen Befehlsparameters."""

    name: str
    param_type: ParamType
    required: bool = True
    variadic: bool = False
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialisiert die Parameterspezifikation als JSON-kompatibles Dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Vollständige, deterministische Spezifikation eines Qodely-Cheap-Befehls."""

    id: str
    command_class: str
    number: int
    name: str
    description: str
    role: CommandRole
    params: list[ParamSpec]
    requires_block: bool = False
    allows_block: bool = False
    chain_after: tuple[str, ...] = ()
    require_inside: tuple[str, ...] = ()
    even_args: bool = False
    auto_imports: tuple[str, ...] = ()
    python_template: str = ""
    error_conditions: list[str] = field(default_factory=list)
    examples: list[dict[str, str]] = field(default_factory=list)
    status: str = "implemented"

    def min_args(self) -> int:
        """Berechnet die minimale Anzahl erforderlicher Argumente."""
        return sum(1 for p in self.params if p.required and not p.variadic)

    def max_args(self) -> int | None:
        """Berechnet die maximale Anzahl Argumente oder None bei variadischen Parametern."""
        if any(p.variadic for p in self.params):
            return None
        return len(self.params)

    def signature_qodely(self) -> str:
        """Formatiert eine kompakte Qodely-Cheap-Signatur für Doku und Fehlermeldungen."""
        parts: list[str] = []
        for param in self.params:
            if param.variadic:
                parts.append(f"*{param.name}: {param.param_type}")
            elif not param.required:
                parts.append(f"{param.name}?: {param.param_type}")
            else:
                parts.append(f"{param.name}: {param.param_type}")
        args_str = f"({', '.join(parts)})" if parts else "()"
        block_str = " { ... }" if self.requires_block else ""
        return f"{self.id}{args_str}{block_str}"

    def to_dict(self) -> dict[str, Any]:
        """Serialisiert die Befehlsspezifikation als JSON-kompatibles Dictionary."""
        return {
            "id": self.id,
            "command_class": self.command_class,
            "number": self.number,
            "name": self.name,
            "description": self.description,
            "role": self.role,
            "signature": self.signature_qodely(),
            "params": [p.to_dict() for p in self.params],
            "requires_block": self.requires_block,
            "allows_block": self.allows_block,
            "chain_after": list(self.chain_after),
            "require_inside": list(self.require_inside),
            "even_args": self.even_args,
            "auto_imports": list(self.auto_imports),
            "python_template": self.python_template,
            "error_conditions": list(self.error_conditions),
            "examples": [dict(ex) for ex in self.examples],
            "status": self.status,
        }


def _p(
    name: str,
    param_type: ParamType = "expr",
    *,
    required: bool = True,
    variadic: bool = False,
    description: str = "",
) -> ParamSpec:
    """Hilfsfunktion zum kompakten Erstellen von ParamSpec-Instanzen."""
    return ParamSpec(
        name=name,
        param_type=param_type,
        required=required,
        variadic=variadic,
        description=description,
    )


def _cmd(
    cid: str,
    name: str,
    description: str,
    role: CommandRole,
    params: list[ParamSpec],
    python_template: str,
    qodely_example: str,
    python_example: str,
    *,
    requires_block: bool = False,
    allows_block: bool | None = None,
    chain_after: tuple[str, ...] = (),
    require_inside: tuple[str, ...] = (),
    even_args: bool = False,
    auto_imports: tuple[str, ...] = (),
    error_conditions: list[str] | None = None,
) -> CommandSpec:
    """Erstellt eine vollständige CommandSpec mit abgeleiteter Klasse und Nummer."""
    cmd_class = cid[0]
    cmd_number = int(cid[1:])
    resolved_allows_block = requires_block if allows_block is None else allows_block

    default_errors: list[str] = []
    if role == "statement":
        default_errors.append("Darf nicht in Ausdrucksposition verwendet werden (VAL002).")
    elif role == "expression":
        default_errors.append("Darf nicht als eigenständiges Statement stehen (VAL002).")
    if requires_block:
        default_errors.append("Erfordert zwingend einen Code-Block { ... } (VAL005).")
    elif not resolved_allows_block:
        default_errors.append("Erlaubt keinen Code-Block { ... } (VAL005).")
    if chain_after:
        joined = ", ".join(chain_after)
        default_errors.append(f"Darf nur unmittelbar nach {joined} stehen (VAL006).")
    if require_inside:
        joined = ", ".join(require_inside)
        default_errors.append(f"Darf nur innerhalb von {joined} verwendet werden (VAL007).")
    if even_args:
        default_errors.append("Erfordert eine gerade Anzahl von Schlüssel-Wert-Argumenten (VAL003).")
    if error_conditions:
        default_errors.extend(error_conditions)

    return CommandSpec(
        id=cid,
        command_class=cmd_class,
        number=cmd_number,
        name=name,
        description=description,
        role=role,
        params=params,
        requires_block=requires_block,
        allows_block=resolved_allows_block,
        chain_after=chain_after,
        require_inside=require_inside,
        even_args=even_args,
        auto_imports=auto_imports,
        python_template=python_template,
        error_conditions=default_errors,
        examples=[{"qodely": qodely_example, "python": python_example}],
        status="implemented",
    )


def _build_all_specs() -> list[CommandSpec]:
    """Erzeugt die deterministische Liste aller 131 Python-Befehle (Klassen A–M)."""
    return [
        # =====================================================================
        # Klasse A — Programmsteuerung & Laufzeit (10 Befehle)
        # =====================================================================
        _cmd(
            "A1",
            "sleep",
            "Pausiert die Programmausführung für die angegebene Dauer in Sekunden.",
            "statement",
            [_p("seconds", "number", description="Wartezeit in Sekunden (Zahl oder numerischer Ausdruck).")],
            "time.sleep({seconds})",
            "A1(0.5)",
            "import time\n\ntime.sleep(0.5)",
            auto_imports=("import time",),
            error_conditions=['N"..." als Sekundenwert wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "A2",
            "pass",
            "Leere Platzhalter-Anweisung ohne Wirkung.",
            "statement",
            [],
            "pass",
            "A2",
            "pass",
        ),
        _cmd(
            "A3",
            "exit",
            "Beendet das Programm optional mit einem Exit-Code oder einer Meldung.",
            "statement",
            [_p("code", "expr", required=False, description="Optionaler Exit-Code oder Statusmeldung.")],
            "sys.exit({code?})",
            "A3(0)",
            "import sys\n\nsys.exit(0)",
            auto_imports=("import sys",),
        ),
        _cmd(
            "A4",
            "assert",
            "Prüft eine Bedingung und löst bei Falschheit einen AssertionError aus.",
            "statement",
            [
                _p("cond", "expr", description="Zu prüfende Bedingung."),
                _p("msg", "expr", required=False, description="Optionale Fehlermeldung."),
            ],
            "assert {cond}[, {msg}]",
            'A4(L3(x, 0), N"x muss positiv sein")',
            'assert x > 0, "x muss positiv sein"',
        ),
        _cmd(
            "A5",
            "del",
            "Löscht eine Variable aus dem aktuellen Namensraum.",
            "statement",
            [_p("target", "identifier", description="Name der zu löschenden Variable.")],
            "del {target}",
            'A5(N"temp")',
            "del temp",
        ),
        _cmd(
            "A6",
            "global",
            "Deklariert eine Variable als global im umgebenden Modul-Scope.",
            "statement",
            [_p("name", "identifier", description="Name der globalen Variable.")],
            "global {name}",
            'A6(N"zaehler")',
            "global zaehler",
        ),
        _cmd(
            "A7",
            "nonlocal",
            "Deklariert eine Variable als nonlocal für umschließende Funktions-Scopes.",
            "statement",
            [_p("name", "identifier", description="Name der nonlocal-Variable.")],
            "nonlocal {name}",
            'A7(N"status")',
            "nonlocal status",
        ),
        _cmd(
            "A8",
            "with",
            "Öffnet einen Kontextmanager-Block optional mit Alias-Variable.",
            "statement",
            [
                _p("ctx", "expr", description="Kontextmanager-Ausdruck."),
                _p("alias", "identifier", required=False, description="Optionaler Aliasname nach 'as'."),
            ],
            "with {ctx}[ as {alias}]:",
            'A8(E3(N"open", N"demo.txt"), N"f"){ A2 }',
            'with open("demo.txt") as f:\n    pass',
            requires_block=True,
        ),
        _cmd(
            "A9",
            "type",
            "Liefert den Laufzeittyp eines Wertes.",
            "expression",
            [_p("val", "expr", description="Beliebiger Ausdruck.")],
            "type({val})",
            "F1(A9(42))",
            "print(type(42))",
        ),
        _cmd(
            "A10",
            "id",
            "Liefert die eindeutige Objekt-Identität (Speicher-ID) eines Wertes.",
            "expression",
            [_p("val", "expr", description="Beliebiger Ausdruck.")],
            "id({val})",
            "F1(A10(x))",
            "print(id(x))",
        ),
        # =====================================================================
        # Klasse B — Variablen, Typkonvertierung & String-Operationen (18 Befehle)
        # =====================================================================
        _cmd(
            "B1",
            "assign",
            "Weist einer Variable einen Wert zu.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname als N\"...\"."),
                _p("val", "expr", description="Zuzuweisender Ausdruck."),
            ],
            "{name} = {val}",
            'B1(N"x", 10)',
            "x = 10",
        ),
        _cmd(
            "B2",
            "add_assign",
            "Erhöht eine Variable per += um einen Wert.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname."),
                _p("val", "expr", description="Zu addierender Wert."),
            ],
            "{name} += {val}",
            'B2(N"x", 5)',
            "x += 5",
        ),
        _cmd(
            "B3",
            "sub_assign",
            "Verringert eine Variable per -= um einen Wert.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname."),
                _p("val", "expr", description="Zu subtrahierender Wert."),
            ],
            "{name} -= {val}",
            'B3(N"x", 2)',
            "x -= 2",
        ),
        _cmd(
            "B4",
            "mul_assign",
            "Multipliziert eine Variable per *= mit einem Wert.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname."),
                _p("val", "expr", description="Multiplikator."),
            ],
            "{name} *= {val}",
            'B4(N"x", 3)',
            "x *= 3",
        ),
        _cmd(
            "B5",
            "div_assign",
            "Dividiert eine Variable per /= durch einen numerischen Wert.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname."),
                _p("val", "number", description="Divisor (Zahl oder numerischer Ausdruck)."),
            ],
            "{name} /= {val}",
            'B5(N"x", 2)',
            "x /= 2",
            error_conditions=['N"..." als Divisor wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B6",
            "to_int",
            "Konvertiert einen Wert in eine Ganzzahl (int).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "int({val})",
            'B1(N"n", B6(N"42"))',
            'n = int("42")',
        ),
        _cmd(
            "B7",
            "to_float",
            "Konvertiert einen Wert in eine Gleitkommazahl (float).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "float({val})",
            'B1(N"f", B7(N"3.5"))',
            'f = float("3.5")',
        ),
        _cmd(
            "B8",
            "to_str",
            "Konvertiert einen Wert in eine Zeichenkette (str).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "str({val})",
            'B1(N"s", B8(123))',
            "s = str(123)",
        ),
        _cmd(
            "B9",
            "to_bool",
            "Konvertiert einen Wert in einen Wahrheitswert (bool).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "bool({val})",
            'B1(N"flag", B9(1))',
            "flag = bool(1)",
        ),
        _cmd(
            "B10",
            "str_upper",
            "Wandelt eine Zeichenkette in Großbuchstaben um.",
            "expression",
            [_p("s", "expr", description="Quell-String.")],
            "{s}.upper()",
            'F1(B10(N"hallo"))',
            'print("hallo".upper())',
        ),
        _cmd(
            "B11",
            "str_lower",
            "Wandelt eine Zeichenkette in Kleinbuchstaben um.",
            "expression",
            [_p("s", "expr", description="Quell-String.")],
            "{s}.lower()",
            'F1(B11(N"HALLO"))',
            'print("HALLO".lower())',
        ),
        _cmd(
            "B12",
            "str_strip",
            "Entfernt führende und abschließende Leer- oder angegebene Zeichen.",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("chars", "expr", required=False, description="Optional zu entfernende Zeichen."),
            ],
            "{s}.strip({chars?})",
            'F1(B12(N"  hi  "))',
            'print("  hi  ".strip())',
        ),
        _cmd(
            "B13",
            "str_split",
            "Teilt eine Zeichenkette in eine Liste von Teilstrings.",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("sep", "expr", required=False, description="Optionales Trennzeichen."),
            ],
            "{s}.split({sep?})",
            'B1(N"teile", B13(N"a,b,c", N","))',
            'teile = "a,b,c".split(",")',
        ),
        _cmd(
            "B14",
            "str_join",
            "Verbindet eine Sequenz von Strings mit einem Trennzeichen.",
            "expression",
            [
                _p("sep", "expr", description="Trenn-String."),
                _p("items", "expr", description="Iterable von Strings."),
            ],
            "{sep}.join({items})",
            'F1(B14(N"-", teile))',
            'print("-".join(teile))',
        ),
        _cmd(
            "B15",
            "str_replace",
            "Ersetzt alle Vorkommen eines Teilstrings durch einen neuen Teilstring.",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("old", "expr", description="Zu ersetzender Teilstring."),
                _p("new", "expr", description="Ersatz-Teilstring."),
            ],
            "{s}.replace({old}, {new})",
            'F1(B15(N"abc", N"b", N"X"))',
            'print("abc".replace("b", "X"))',
        ),
        _cmd(
            "B16",
            "str_startswith",
            "Prüft, ob eine Zeichenkette mit einem bestimmten Präfix beginnt.",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("pre", "expr", description="Präfix."),
            ],
            "{s}.startswith({pre})",
            'F1(B16(name, N"Qo"))',
            'print(name.startswith("Qo"))',
        ),
        _cmd(
            "B17",
            "str_endswith",
            "Prüft, ob eine Zeichenkette mit einem bestimmten Suffix endet.",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("suf", "expr", description="Suffix."),
            ],
            "{s}.endswith({suf})",
            'F1(B17(datei, N".py"))',
            'print(datei.endswith(".py"))',
        ),
        _cmd(
            "B18",
            "str_find",
            "Sucht den ersten Index eines Teilstrings (-1 falls nicht gefunden).",
            "expression",
            [
                _p("s", "expr", description="Quell-String."),
                _p("sub", "expr", description="Gesuchter Teilstring."),
            ],
            "{s}.find({sub})",
            'F1(B18(N"qodely", N"del"))',
            'print("qodely".find("del"))',
        ),
        # =====================================================================
        # Klasse C — Bedingungen & Verzweigungen (4 Befehle)
        # =====================================================================
        _cmd(
            "C1",
            "if",
            "Startet eine bedingte Verzweigung (if-Block).",
            "statement",
            [_p("cond", "expr", description="Bedingungsausdruck.")],
            "if {cond}:",
            'C1(L3(x, 0)){ F1(N"positiv") }',
            'if x > 0:\n    print("positiv")',
            requires_block=True,
        ),
        _cmd(
            "C2",
            "elif",
            "Fügt eine weitere Bedingung an eine C1/C2-Verzweigung an.",
            "statement",
            [_p("cond", "expr", description="Weitere Bedingung.")],
            "elif {cond}:",
            'C1(L3(x, 0)){ A2 } C2(L1(x, 0)){ A2 }',
            "if x > 0:\n    pass\nelif x == 0:\n    pass",
            requires_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C3",
            "else",
            "Definiert den Alternativzweig einer C1/C2-Verzweigung.",
            "statement",
            [],
            "else:",
            "C1(flag){ A2 } C3{ A2 }",
            "if flag:\n    pass\nelse:\n    pass",
            requires_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C4",
            "ternary",
            "Bedingter Ausdruck (if_t if cond else if_f).",
            "expression",
            [
                _p("cond", "expr", description="Bedingung."),
                _p("if_t", "expr", description="Wert wenn Bedingung wahr ist."),
                _p("if_f", "expr", description="Wert wenn Bedingung falsch ist."),
            ],
            "({if_t} if {cond} else {if_f})",
            'B1(N"label", C4(L3(x, 0), N"pos", N"nonpos"))',
            'label = "pos" if x > 0 else "nonpos"',
        ),
        # =====================================================================
        # Klasse D — Schleifen & Iteration (8 Befehle)
        # =====================================================================
        _cmd(
            "D1",
            "for",
            "Iteriert über ein Iterable und bindet jedes Element an eine Laufvariable.",
            "statement",
            [
                _p("var", "identifier", description="Name der Laufvariable."),
                _p("it", "expr", description="Iterable-Ausdruck."),
            ],
            "for {var} in {it}:",
            'D1(N"i", D3(5)){ F1(i) }',
            "for i in range(5):\n    print(i)",
            requires_block=True,
        ),
        _cmd(
            "D2",
            "while",
            "Wiederholt einen Block solange die Bedingung wahr ist.",
            "statement",
            [_p("cond", "expr", description="Schleifenbedingung.")],
            "while {cond}:",
            'D2(L5(n, 3)){ B2(N"n", 1) }',
            "while n < 3:\n    n += 1",
            requires_block=True,
        ),
        _cmd(
            "D3",
            "range",
            "Erzeugt einen Zahlenbereich range(a[, b[, step]]).",
            "expression",
            [
                _p("a", "number", description="Stop (bei 1 Arg.) oder Start (bei 2–3 Arg.)."),
                _p("b", "number", required=False, description="Optionales Ende (exklusiv)."),
                _p("step", "number", required=False, description="Optionale Schrittweite."),
            ],
            "range({a}[, {b}[, {step}]])",
            'D1(N"i", D3(0, 10, 2)){ F1(i) }',
            "for i in range(0, 10, 2):\n    print(i)",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "D4",
            "break",
            "Bricht die unmittelbar umschließende Schleife ab.",
            "statement",
            [],
            "break",
            'D1(N"i", D3(5)){ C1(L1(i, 3)){ D4 } }',
            "for i in range(5):\n    if i == 3:\n        break",
            require_inside=("D1", "D2"),
        ),
        _cmd(
            "D5",
            "continue",
            "Springt unmittelbar zur nächsten Iteration der umschließenden Schleife.",
            "statement",
            [],
            "continue",
            'D1(N"i", D3(5)){ C1(L1(i, 2)){ D5 } }',
            "for i in range(5):\n    if i == 2:\n        continue",
            require_inside=("D1", "D2"),
        ),
        _cmd(
            "D6",
            "enumerate",
            "Liefert Index-Element-Paare eines Iterables.",
            "expression",
            [
                _p("it", "expr", description="Iterable."),
                _p("start", "number", required=False, description="Optionaler Startindex."),
            ],
            "enumerate({it}[, {start}])",
            'B1(N"paare", D6(xs, 1))',
            "paare = enumerate(xs, 1)",
            error_conditions=['N"..." als Startindex wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "D7",
            "zip",
            "Kombiniert zwei oder mehr Iterables elementweise zu Tupeln.",
            "expression",
            [
                _p("i1", "expr", description="Erstes Iterable."),
                _p("i2", "expr", description="Zweites Iterable."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Iterables."),
            ],
            "zip({i1}, {i2}[, ...])",
            'B1(N"z", D7(a, b))',
            "z = zip(a, b)",
        ),
        _cmd(
            "D8",
            "reversed",
            "Liefert einen umgekehrten Iterator über eine Sequenz.",
            "expression",
            [_p("it", "expr", description="Umkehrbare Sequenz.")],
            "reversed({it})",
            'D1(N"x", D8(xs)){ F1(x) }',
            "for x in reversed(xs):\n    print(x)",
        ),
        # =====================================================================
        # Klasse E — Funktionen, Lambdas & funktionale Helfer (8 Befehle)
        # =====================================================================
        _cmd(
            "E1",
            "def",
            "Definiert eine Funktion mit Namen und optionalen Parametern.",
            "statement",
            [
                _p("name", "identifier", description="Funktionsname."),
                _p("params", "identifier", required=False, variadic=True, description="Parameternamen."),
            ],
            "def {name}({params}):",
            'E1(N"add", N"a", N"b"){ E2(K1(a, b)) }',
            "def add(a, b):\n    return a + b",
            requires_block=True,
            error_conditions=["Doppelte Parameternamen sind unzulässig (VAL004)."],
        ),
        _cmd(
            "E2",
            "return",
            "Gibt optional einen Wert aus einer Funktion zurück.",
            "statement",
            [_p("val", "expr", required=False, description="Optionaler Rückgabewert.")],
            "return[ {val}]",
            'E1(N"f"){ E2(42) }',
            "def f():\n    return 42",
            require_inside=("E1",),
        ),
        _cmd(
            "E3",
            "call",
            "Ruft eine Funktion mit beliebigen Positions- und Keyword-Argumenten auf.",
            "both",
            [
                _p("name", "identifier", description="Name der aufzurufenden Funktion."),
                _p("args", "expr", required=False, variadic=True, description="Argumente (inkl. E6-Kwargs)."),
            ],
            "{name}({args})",
            'F1(E3(N"add", 2, 3))',
            "print(add(2, 3))",
        ),
        _cmd(
            "E4",
            "yield",
            "Erzeugt einen Wert innerhalb einer Generator-Funktion.",
            "statement",
            [_p("val", "expr", description="Zu liefernder Generatorwert.")],
            "yield {val}",
            'E1(N"gen"){ E4(1) }',
            "def gen():\n    yield 1",
            require_inside=("E1",),
        ),
        _cmd(
            "E5",
            "lambda",
            "Erzeugt eine anonyme einparametrige Lambda-Funktion.",
            "expression",
            [
                _p("param", "identifier", description="Parametername."),
                _p("body", "expr", description="Rückgabeausdruck."),
            ],
            "(lambda {param}: {body})",
            'B1(N"sq", E5(N"x", K3(x, x)))',
            "sq = lambda x: x * x",
        ),
        _cmd(
            "E6",
            "kwarg",
            "Benanntes Keyword-Argument (name=val) für Funktions-, Methoden- und Modulaufrufe.",
            "expression",
            [
                _p("name", "identifier", description="Keyword-Parametername."),
                _p("val", "expr", description="Argumentwert."),
            ],
            "{name}={val}",
            'F1(N"a", N"b", E6(N"sep", N"-"))',
            'print("a", "b", sep="-")',
            error_conditions=[
                "Darf nur als direktes Argument in Aufrufbefehlen (E3, J5, M2, M5, M6, F1, F3) stehen (VAL008).",
                "Positionsargumente nach E6 sind im selben Aufruf nicht erlaubt (VAL008).",
            ],
        ),
        _cmd(
            "E7",
            "map_list",
            "Wendet eine Funktion auf jedes Element an und gibt das Ergebnis als Liste zurück.",
            "expression",
            [
                _p("fn", "expr", description="Transformationsfunktion."),
                _p("it", "expr", description="Iterable."),
            ],
            "list(map({fn}, {it}))",
            'B1(N"ys", E7(E5(N"x", K3(x, 2)), xs))',
            "ys = list(map(lambda x: x * 2, xs))",
        ),
        _cmd(
            "E8",
            "filter_list",
            "Filtert Elemente eines Iterables anhand einer Prädikatfunktion als Liste.",
            "expression",
            [
                _p("fn", "expr", description="Prädikatfunktion."),
                _p("it", "expr", description="Iterable."),
            ],
            "list(filter({fn}, {it}))",
            'B1(N"pos", E8(E5(N"x", L3(x, 0)), xs))',
            "pos = list(filter(lambda x: x > 0, xs))",
        ),
        # =====================================================================
        # Klasse F — Ein-/Ausgabe & Formatierung (6 Befehle)
        # =====================================================================
        _cmd(
            "F1",
            "print",
            "Gibt null oder mehr Werte auf der Standardausgabe aus.",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Auszugebende Werte (inkl. E6-Kwargs).")],
            "print({vals})",
            'F1(N"Hallo", 42)',
            'print("Hallo", 42)',
        ),
        _cmd(
            "F2",
            "input",
            "Liest eine Textzeile von der Standardeingabe ein.",
            "expression",
            [_p("prompt", "expr", required=False, description="Optionaler Eingabe-Prompt.")],
            "input({prompt?})",
            'B1(N"name", F2(N"Name: "))',
            'name = input("Name: ")',
        ),
        _cmd(
            "F3",
            "str_format",
            "Formatiert eine Vorlagen-Zeichenkette mittels str.format(...).",
            "expression",
            [
                _p("tmpl", "expr", description="Vorlagen-String."),
                _p("args", "expr", required=False, variadic=True, description="Format-Argumente (inkl. E6-Kwargs)."),
            ],
            "{tmpl}.format({args})",
            'F1(F3(N"Hallo {}", name))',
            'print("Hallo {}".format(name))',
        ),
        _cmd(
            "F4",
            "repr",
            "Liefert die offizielle String-Repräsentation eines Objekts.",
            "expression",
            [_p("val", "expr", description="Objekt.")],
            "repr({val})",
            'F1(F4(N"hi"))',
            'print(repr("hi"))',
        ),
        _cmd(
            "F5",
            "format_val",
            "Formatiert einen einzelnen Wert gemäß Python-Format-Spezifikation.",
            "expression",
            [
                _p("val", "expr", description="Zu formatierender Wert."),
                _p("spec", "expr", description="Format-Spezifikation (z. B. N\".2f\")."),
            ],
            "format({val}, {spec})",
            'F1(F5(3.14159, N".2f"))',
            'print(format(3.14159, ".2f"))',
        ),
        _cmd(
            "F6",
            "stderr_write",
            "Schreibt eine Textzeile auf den Standardfehlerstrom (sys.stderr).",
            "statement",
            [_p("text", "expr", description="Auszugebender Fehlertext.")],
            'sys.stderr.write(str({text}) + "\\n")',
            'F6(N"Warnung")',
            'import sys\n\nsys.stderr.write(str("Warnung") + "\\n")',
            auto_imports=("import sys",),
        ),
        # =====================================================================
        # Klasse G — Datenstrukturen & Collections (18 Befehle)
        # =====================================================================
        _cmd(
            "G1",
            "list_literal",
            "Erstellt eine Python-Liste aus beliebigen Elementen.",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Listenelemente.")],
            "[{items}]",
            'B1(N"xs", G1(1, 2, 3))',
            "xs = [1, 2, 3]",
        ),
        _cmd(
            "G2",
            "dict_literal",
            "Erstellt ein Python-Dictionary aus abwechselnden Schlüssel-Wert-Paaren.",
            "expression",
            [_p("kv_pairs", "expr", required=False, variadic=True, description="Schlüssel-Wert-Paare (gerade Anzahl).")],
            "{{{k1}: {v1}, ...}}",
            'B1(N"d", G2(N"a", 1, N"b", 2))',
            'd = {"a": 1, "b": 2}',
            even_args=True,
        ),
        _cmd(
            "G3",
            "set_literal",
            "Erstellt ein Python-Set (set() bei 0 Argumenten, sonst {a, b, ...}).",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Set-Elemente.")],
            "set() / {{{items}}}",
            'B1(N"s", G3(1, 2, 3))',
            "s = {1, 2, 3}",
        ),
        _cmd(
            "G4",
            "tuple_literal",
            "Erstellt ein Python-Tupel ((), (a,) oder (a, b, ...)).",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Tupel-Elemente.")],
            "() / ({a},) / ({items})",
            'B1(N"t", G4(1, 2))',
            "t = (1, 2)",
        ),
        _cmd(
            "G5",
            "index_get",
            "Liest ein Element über Index oder Schlüssel aus einer Collection.",
            "expression",
            [
                _p("col", "expr", description="Liste, Tupel, String oder Dict."),
                _p("idx", "expr", description="Index oder Schlüssel."),
            ],
            "{col}[{idx}]",
            "F1(G5(xs, 0))",
            "print(xs[0])",
        ),
        _cmd(
            "G6",
            "index_set",
            "Setzt ein Element über Index oder Schlüssel in einer veränderlichen Collection.",
            "statement",
            [
                _p("col", "expr", description="Liste oder Dict."),
                _p("idx", "expr", description="Index oder Schlüssel."),
                _p("val", "expr", description="Neuer Wert."),
            ],
            "{col}[{idx}] = {val}",
            "G6(xs, 0, 99)",
            "xs[0] = 99",
        ),
        _cmd(
            "G7",
            "slice",
            "Schneidet eine Teilsequenz aus (None erzeugt ein offenes Slice-Segment).",
            "expression",
            [
                _p("col", "expr", description="Sequenz."),
                _p("start", "expr", description="Startindex oder None."),
                _p("stop", "expr", description="Stoppindex oder None."),
                _p("step", "expr", required=False, description="Optionale Schrittweite oder None."),
            ],
            "{col}[{start}:{stop}[:{step}]]",
            "B1(N\"teil\", G7(xs, 1, None))",
            "teil = xs[1:]",
        ),
        _cmd(
            "G8",
            "len",
            "Liefert die Anzahl der Elemente einer Collection.",
            "expression",
            [_p("col", "expr", description="Collection oder String.")],
            "len({col})",
            "F1(G8(xs))",
            "print(len(xs))",
        ),
        _cmd(
            "G9",
            "list_append",
            "Hängt ein einzelnes Element an das Ende einer Liste an.",
            "statement",
            [
                _p("lst", "expr", description="Zielliste."),
                _p("item", "expr", description="Anzuhängendes Element."),
            ],
            "{lst}.append({item})",
            "G9(xs, 4)",
            "xs.append(4)",
        ),
        _cmd(
            "G10",
            "list_extend",
            "Erweitert eine Liste um alle Elemente eines Iterables.",
            "statement",
            [
                _p("lst", "expr", description="Zielliste."),
                _p("items", "expr", description="Iterable weiterer Elemente."),
            ],
            "{lst}.extend({items})",
            "G10(xs, G1(4, 5))",
            "xs.extend([4, 5])",
        ),
        _cmd(
            "G11",
            "list_pop",
            "Entfernt das letzte oder das indizierte Element einer Liste und liefert es zurück.",
            "both",
            [
                _p("lst", "expr", description="Liste."),
                _p("idx", "expr", required=False, description="Optionaler Index."),
            ],
            "{lst}.pop({idx?})",
            'B1(N"last", G11(xs))',
            "last = xs.pop()",
        ),
        _cmd(
            "G12",
            "list_remove",
            "Entfernt das erste Vorkommen eines Elements aus einer Liste.",
            "statement",
            [
                _p("lst", "expr", description="Liste."),
                _p("item", "expr", description="Zu entfernendes Element."),
            ],
            "{lst}.remove({item})",
            "G12(xs, 2)",
            "xs.remove(2)",
        ),
        _cmd(
            "G13",
            "sorted",
            "Gibt eine sortierte Kopie eines Iterables zurück.",
            "expression",
            [
                _p("it", "expr", description="Zu sortierendes Iterable."),
                _p("rev", "bool", required=False, description="Optional absteigend sortieren (True/False)."),
            ],
            "sorted({it}[, reverse={rev}])",
            'B1(N"s", G13(xs, True))',
            "s = sorted(xs, reverse=True)",
        ),
        _cmd(
            "G14",
            "dict_get",
            "Liest einen Schlüssel sicher aus einem Dictionary optional mit Standardwert.",
            "expression",
            [
                _p("d", "expr", description="Dictionary."),
                _p("key", "expr", description="Gesuchter Schlüssel."),
                _p("default", "expr", required=False, description="Optionaler Standardwert."),
            ],
            "{d}.get({key}[, {default}])",
            'F1(G14(d, N"x", 0))',
            'print(d.get("x", 0))',
        ),
        _cmd(
            "G15",
            "dict_keys",
            "Liefert alle Schlüssel eines Dictionaries als Liste.",
            "expression",
            [_p("d", "expr", description="Dictionary.")],
            "list({d}.keys())",
            "F1(G15(d))",
            "print(list(d.keys()))",
        ),
        _cmd(
            "G16",
            "dict_values",
            "Liefert alle Werte eines Dictionaries als Liste.",
            "expression",
            [_p("d", "expr", description="Dictionary.")],
            "list({d}.values())",
            "F1(G16(d))",
            "print(list(d.values()))",
        ),
        _cmd(
            "G17",
            "dict_items",
            "Liefert alle Schlüssel-Wert-Paare eines Dictionaries als Liste.",
            "expression",
            [_p("d", "expr", description="Dictionary.")],
            "list({d}.items())",
            "F1(G17(d))",
            "print(list(d.items()))",
        ),
        _cmd(
            "G18",
            "list_comp",
            "Erzeugt eine Listenabstraktion (List Comprehension) mit optionaler Filterbedingung.",
            "expression",
            [
                _p("var", "identifier", description="Laufvariable."),
                _p("it", "expr", description="Quell-Iterable."),
                _p("body", "expr", description="Ergebnisausdruck pro Element."),
                _p("cond", "expr", required=False, description="Optionale Filterbedingung."),
            ],
            "[{body} for {var} in {it}[ if {cond}]]",
            'B1(N"sq", G18(N"x", D3(5), K3(x, x), L3(x, 1)))',
            "sq = [x * x for x in range(5) if x > 1]",
        ),
        # =====================================================================
        # Klasse H — Datei- & Verzeichnisoperationen (7 Befehle)
        # =====================================================================
        _cmd(
            "H1",
            "file_read",
            "Liest den gesamten Textinhalt einer Datei.",
            "expression",
            [
                _p("path", "expr", description="Dateipfad."),
                _p("enc", "expr", required=False, description='Zeichenkodierung (Standard: "utf-8").'),
            ],
            'Path({path}).read_text(encoding={enc|"utf-8"})',
            'B1(N"txt", H1(N"daten.txt"))',
            'from pathlib import Path\n\ntxt = Path("daten.txt").read_text(encoding="utf-8")',
            auto_imports=("from pathlib import Path",),
        ),
        _cmd(
            "H2",
            "file_write",
            "Schreibt Textinhalt in eine Datei (überschreibt vorhandenen Inhalt).",
            "statement",
            [
                _p("path", "expr", description="Dateipfad."),
                _p("content", "expr", description="Zu schreibender Inhalt."),
                _p("enc", "expr", required=False, description='Zeichenkodierung (Standard: "utf-8").'),
            ],
            'Path({path}).write_text(str({content}), encoding={enc|"utf-8"})',
            'H2(N"out.txt", N"Hallo")',
            'from pathlib import Path\n\nPath("out.txt").write_text(str("Hallo"), encoding="utf-8")',
            auto_imports=("from pathlib import Path",),
        ),
        _cmd(
            "H3",
            "file_append",
            "Hängt Textinhalt an eine bestehende oder neue Datei an.",
            "statement",
            [
                _p("path", "expr", description="Dateipfad."),
                _p("content", "expr", description="Anzuhängender Inhalt."),
                _p("enc", "expr", required=False, description='Zeichenkodierung (Standard: "utf-8").'),
            ],
            'with open({path}, "a", encoding={enc|"utf-8"}) as _qc_file:\n    _qc_file.write(str({content}))',
            'H3(N"log.txt", N"Zeile\\n")',
            'with open("log.txt", "a", encoding="utf-8") as _qc_file:\n    _qc_file.write(str("Zeile\\n"))',
        ),
        _cmd(
            "H4",
            "file_readlines",
            "Liest eine Datei zeilenweise als Liste von Strings (ohne Zeilenumbrüche).",
            "expression",
            [
                _p("path", "expr", description="Dateipfad."),
                _p("enc", "expr", required=False, description='Zeichenkodierung (Standard: "utf-8").'),
            ],
            'Path({path}).read_text(encoding={enc|"utf-8"}).splitlines()',
            'B1(N"zeilen", H4(N"daten.txt"))',
            'from pathlib import Path\n\nzeilen = Path("daten.txt").read_text(encoding="utf-8").splitlines()',
            auto_imports=("from pathlib import Path",),
        ),
        _cmd(
            "H5",
            "path_exists",
            "Prüft, ob eine Datei oder ein Verzeichnis existiert.",
            "expression",
            [_p("path", "expr", description="Datei- oder Verzeichnispfad.")],
            "Path({path}).exists()",
            'C1(H5(N"daten.txt")){ A2 }',
            'from pathlib import Path\n\nif Path("daten.txt").exists():\n    pass',
            auto_imports=("from pathlib import Path",),
        ),
        _cmd(
            "H6",
            "dir_mkdir",
            "Erstellt ein Verzeichnis inklusive fehlender Elternverzeichnisse.",
            "statement",
            [_p("path", "expr", description="Verzeichnispfad.")],
            "Path({path}).mkdir(parents=True, exist_ok=True)",
            'H6(N"ausgabe/berichte")',
            'from pathlib import Path\n\nPath("ausgabe/berichte").mkdir(parents=True, exist_ok=True)',
            auto_imports=("from pathlib import Path",),
        ),
        _cmd(
            "H7",
            "dir_list",
            "Listet alle Einträge eines Verzeichnisses als Liste von Pfad-Strings auf.",
            "expression",
            [_p("path", "expr", description="Verzeichnispfad.")],
            "[str(p) for p in Path({path}).iterdir()]",
            'B1(N"eintraege", H7(N"."))',
            'from pathlib import Path\n\neintraege = [str(p) for p in Path(".").iterdir()]',
            auto_imports=("from pathlib import Path",),
        ),
        # =====================================================================
        # Klasse I — Fehlerbehandlung (5 Befehle)
        # =====================================================================
        _cmd(
            "I1",
            "try",
            "Beginnt einen Fehlerbehandlungsblock (benötigt mindestens I2 oder I3).",
            "statement",
            [],
            "try:",
            'I1{ A2 } I2(N"Exception", N"e"){ F1(e) }',
            "try:\n    pass\nexcept Exception as e:\n    print(e)",
            requires_block=True,
            error_conditions=["Benötigt mindestens eine nachfolgende I2- oder I3-Klausel (VAL006)."],
        ),
        _cmd(
            "I2",
            "except",
            "Fängt Ausnahmen aus einem vorangehenden I1-Block ab.",
            "statement",
            [
                _p("exc_type", "identifier", required=False, description="Optionaler Ausnahmetyp (z. B. N\"ValueError\")."),
                _p("alias", "identifier", required=False, description="Optionaler Variablenname für das Fehlerobjekt."),
            ],
            "except[ {exc_type}[ as {alias}]]:",
            'I1{ A2 } I2(N"ValueError", N"err"){ F1(err) }',
            "try:\n    pass\nexcept ValueError as err:\n    print(err)",
            requires_block=True,
            chain_after=("I1", "I2"),
        ),
        _cmd(
            "I3",
            "finally",
            "Definiert einen Aufräumblock, der nach try/except/else immer ausgeführt wird.",
            "statement",
            [],
            "finally:",
            "I1{ A2 } I3{ A2 }",
            "try:\n    pass\nfinally:\n    pass",
            requires_block=True,
            chain_after=("I1", "I2", "I4"),
        ),
        _cmd(
            "I4",
            "try_else",
            "Wird ausgeführt, wenn im I1-Block keine Ausnahme aufgetreten ist.",
            "statement",
            [],
            "else:",
            'I1{ A2 } I2(N"Exception"){ A2 } I4{ A2 }',
            "try:\n    pass\nexcept Exception:\n    pass\nelse:\n    pass",
            requires_block=True,
            chain_after=("I2",),
        ),
        _cmd(
            "I5",
            "raise",
            "Löst eine Ausnahme aus oder wirft die aktuelle Ausnahme erneut.",
            "statement",
            [
                _p("exc_type", "identifier", required=False, description="Optionaler Ausnahmetyp."),
                _p("msg", "expr", required=False, description="Optionale Fehlermeldung."),
            ],
            "raise[ {exc_type}([{msg}])]",
            'I5(N"ValueError", N"ungueltig")',
            'raise ValueError("ungueltig")',
        ),
        # =====================================================================
        # Klasse J — Module, Imports & Modulaufrufe (6 Befehle)
        # =====================================================================
        _cmd(
            "J1",
            "import",
            "Importiert ein Python-Modul.",
            "statement",
            [_p("module", "module_name", description='Gepunkteter Modulname als N"...".')],
            "import {module}",
            'J1(N"json")',
            "import json",
        ),
        _cmd(
            "J2",
            "import_as",
            "Importiert ein Python-Modul unter einem Aliasnamen.",
            "statement",
            [
                _p("module", "module_name", description="Modulname."),
                _p("alias", "identifier", description="Aliasname."),
            ],
            "import {module} as {alias}",
            'J2(N"datetime", N"dt")',
            "import datetime as dt",
        ),
        _cmd(
            "J3",
            "from_import",
            "Importiert ein einzelnes Symbol direkt aus einem Modul.",
            "statement",
            [
                _p("module", "module_name", description="Modulname."),
                _p("symbol", "identifier", description="Zu importierendes Symbol."),
            ],
            "from {module} import {symbol}",
            'J3(N"math", N"pi")',
            "from math import pi",
        ),
        _cmd(
            "J4",
            "from_import_as",
            "Importiert ein Symbol aus einem Modul unter einem Aliasnamen.",
            "statement",
            [
                _p("module", "module_name", description="Modulname."),
                _p("symbol", "identifier", description="Symbolname."),
                _p("alias", "identifier", description="Aliasname."),
            ],
            "from {module} import {symbol} as {alias}",
            'J4(N"math", N"sqrt", N"wurzel")',
            "from math import sqrt as wurzel",
        ),
        _cmd(
            "J5",
            "module_call",
            "Ruft eine Funktion eines importierten Moduls auf.",
            "both",
            [
                _p("module", "identifier", description="Modul- oder Aliasname."),
                _p("func", "identifier", description="Funktionsname im Modul."),
                _p("args", "expr", required=False, variadic=True, description="Argumente (inkl. E6-Kwargs)."),
            ],
            "{module}.{func}({args})",
            'B1(N"raw", J5(N"json", N"dumps", d))',
            "raw = json.dumps(d)",
        ),
        _cmd(
            "J6",
            "module_attr",
            "Greift auf ein Attribut oder eine Konstante eines Moduls zu.",
            "expression",
            [
                _p("module", "identifier", description="Modul- oder Aliasname."),
                _p("attr", "identifier", description="Attributname."),
            ],
            "{module}.{attr}",
            'F1(J6(N"math", N"pi"))',
            "print(math.pi)",
        ),
        # =====================================================================
        # Klasse K — Mathematik & Arithmetik (16 Befehle)
        # =====================================================================
        _cmd(
            "K1",
            "add",
            "Addiert zwei oder mehr Ausdrücke (oder verkettet Strings/Listen).",
            "expression",
            [
                _p("a", "expr", description="Erster Summand."),
                _p("b", "expr", description="Zweiter Summand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Summanden."),
            ],
            "({a} + {b}[ + ...])",
            'B1(N"s", K1(1, 2, 3))',
            "s = 1 + 2 + 3",
        ),
        _cmd(
            "K2",
            "sub",
            "Subtrahiert den zweiten numerischen Ausdruck vom ersten.",
            "expression",
            [
                _p("a", "number", description="Minuend."),
                _p("b", "number", description="Subtrahend."),
            ],
            "({a} - {b})",
            'B1(N"d", K2(10, 4))',
            "d = 10 - 4",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K3",
            "mul",
            "Multipliziert zwei oder mehr Ausdrücke.",
            "expression",
            [
                _p("a", "expr", description="Erster Faktor."),
                _p("b", "expr", description="Zweiter Faktor."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Faktoren."),
            ],
            "({a} * {b}[ * ...])",
            'B1(N"p", K3(K1(2, 3), 4))',
            "p = (2 + 3) * 4",
        ),
        _cmd(
            "K4",
            "div",
            "Führt eine Gleitkomma-Division (/) durch.",
            "expression",
            [
                _p("a", "number", description="Dividend."),
                _p("b", "number", description="Divisor."),
            ],
            "({a} / {b})",
            'B1(N"q", K4(7, 2))',
            "q = 7 / 2",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K5",
            "floordiv",
            "Führt eine Ganzzahl-Division (//) durch.",
            "expression",
            [
                _p("a", "number", description="Dividend."),
                _p("b", "number", description="Divisor."),
            ],
            "({a} // {b})",
            'B1(N"q", K5(7, 2))',
            "q = 7 // 2",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K6",
            "mod",
            "Berechnet den Divisionsrest (%).",
            "expression",
            [
                _p("a", "number", description="Dividend."),
                _p("b", "number", description="Divisor."),
            ],
            "({a} % {b})",
            'B1(N"r", K6(7, 2))',
            "r = 7 % 2",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K7",
            "pow",
            "Berechnet die Potenz (base ** exp).",
            "expression",
            [
                _p("base", "number", description="Basis."),
                _p("exp", "number", description="Exponent."),
            ],
            "({base} ** {exp})",
            'B1(N"p", K7(2, 8))',
            "p = 2 ** 8",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K8",
            "neg",
            "Negiert einen numerischen Wert (-val).",
            "expression",
            [_p("val", "number", description="Zu negierender numerischer Ausdruck.")],
            "(-{val})",
            'B1(N"y", K8(x))',
            "y = -x",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K9",
            "abs",
            "Berechnet den Absolutbetrag einer Zahl.",
            "expression",
            [_p("val", "number", description="Numerischer Ausdruck.")],
            "abs({val})",
            "F1(K9(-7))",
            "print(abs(-7))",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K10",
            "round",
            "Rundet eine Zahl auf ganze Zahlen oder angegebene Nachkommastellen.",
            "expression",
            [
                _p("val", "number", description="Zu rundende Zahl."),
                _p("digits", "number", required=False, description="Optionale Anzahl Nachkommastellen."),
            ],
            "round({val}[, {digits}])",
            "F1(K10(3.14159, 2))",
            "print(round(3.14159, 2))",
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K11",
            "sqrt",
            "Berechnet die Quadratwurzel mittels math.sqrt.",
            "expression",
            [_p("val", "number", description="Nicht-negative Zahl.")],
            "math.sqrt({val})",
            "F1(K11(9))",
            "import math\n\nprint(math.sqrt(9))",
            auto_imports=("import math",),
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K12",
            "floor",
            "Rundet eine Zahl ab (math.floor).",
            "expression",
            [_p("val", "number", description="Zahl.")],
            "math.floor({val})",
            "F1(K12(3.7))",
            "import math\n\nprint(math.floor(3.7))",
            auto_imports=("import math",),
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K13",
            "ceil",
            "Rundet eine Zahl auf (math.ceil).",
            "expression",
            [_p("val", "number", description="Zahl.")],
            "math.ceil({val})",
            "F1(K13(3.2))",
            "import math\n\nprint(math.ceil(3.2))",
            auto_imports=("import math",),
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K14",
            "min",
            "Liefert das Minimum eines Iterables oder mehrerer Werte.",
            "expression",
            [
                _p("a", "expr", description="Erster Wert oder Iterable."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Werte."),
            ],
            "min({a}[, ...])",
            "F1(K14(3, 1, 2))",
            "print(min(3, 1, 2))",
        ),
        _cmd(
            "K15",
            "max",
            "Liefert das Maximum eines Iterables oder mehrerer Werte.",
            "expression",
            [
                _p("a", "expr", description="Erster Wert oder Iterable."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Werte."),
            ],
            "max({a}[, ...])",
            "F1(K15(3, 1, 2))",
            "print(max(3, 1, 2))",
        ),
        _cmd(
            "K16",
            "sum",
            "Summiert alle Elemente eines numerischen Iterables.",
            "expression",
            [_p("it", "expr", description="Numerisches Iterable.")],
            "sum({it})",
            "F1(K16(G1(1, 2, 3)))",
            "print(sum([1, 2, 3]))",
        ),
        # =====================================================================
        # Klasse L — Vergleiche & Logik (15 Befehle)
        # =====================================================================
        _cmd(
            "L1",
            "eq",
            "Prüft Wertgleichheit (==).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} == {b})",
            "C1(L1(x, 10)){ A2 }",
            "if x == 10:\n    pass",
        ),
        _cmd(
            "L2",
            "ne",
            "Prüft Wertungleichheit (!=).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} != {b})",
            "C1(L2(x, 0)){ A2 }",
            "if x != 0:\n    pass",
        ),
        _cmd(
            "L3",
            "gt",
            "Prüft ob links größer als rechts ist (>).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} > {b})",
            "C1(L3(x, 5)){ A2 }",
            "if x > 5:\n    pass",
        ),
        _cmd(
            "L4",
            "ge",
            "Prüft ob links größer oder gleich rechts ist (>=).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} >= {b})",
            "C1(L4(x, 5)){ A2 }",
            "if x >= 5:\n    pass",
        ),
        _cmd(
            "L5",
            "lt",
            "Prüft ob links kleiner als rechts ist (<).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} < {b})",
            "C1(L5(x, 5)){ A2 }",
            "if x < 5:\n    pass",
        ),
        _cmd(
            "L6",
            "le",
            "Prüft ob links kleiner oder gleich rechts ist (<=).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} <= {b})",
            "C1(L6(x, 5)){ A2 }",
            "if x <= 5:\n    pass",
        ),
        _cmd(
            "L7",
            "and",
            "Logisches UND über zwei oder mehr Ausdrücke.",
            "expression",
            [
                _p("a", "expr", description="Erster Operand."),
                _p("b", "expr", description="Zweiter Operand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Operanden."),
            ],
            "({a} and {b}[ and ...])",
            "C1(L7(L3(x, 0), L5(x, 10))){ A2 }",
            "if (x > 0) and (x < 10):\n    pass",
        ),
        _cmd(
            "L8",
            "or",
            "Logisches ODER über zwei oder mehr Ausdrücke.",
            "expression",
            [
                _p("a", "expr", description="Erster Operand."),
                _p("b", "expr", description="Zweiter Operand."),
                _p("more", "expr", required=False, variadic=True, description="Weitere Operanden."),
            ],
            "({a} or {b}[ or ...])",
            "C1(L8(a, b)){ A2 }",
            "if a or b:\n    pass",
        ),
        _cmd(
            "L9",
            "not",
            "Logische Negation (not a).",
            "expression",
            [_p("a", "expr", description="Zu negierender Ausdruck.")],
            "(not {a})",
            "C1(L9(fertig)){ A2 }",
            "if not fertig:\n    pass",
        ),
        _cmd(
            "L10",
            "in",
            "Prüft Zugehörigkeit (item in cont).",
            "expression",
            [
                _p("item", "expr", description="Gesuchtes Element."),
                _p("cont", "expr", description="Container."),
            ],
            "({item} in {cont})",
            'C1(L10(N"a", xs)){ A2 }',
            'if "a" in xs:\n    pass',
        ),
        _cmd(
            "L11",
            "not_in",
            "Prüft Nicht-Zugehörigkeit (item not in cont).",
            "expression",
            [
                _p("item", "expr", description="Gesuchtes Element."),
                _p("cont", "expr", description="Container."),
            ],
            "({item} not in {cont})",
            'C1(L11(N"z", xs)){ A2 }',
            'if "z" not in xs:\n    pass',
        ),
        _cmd(
            "L12",
            "is",
            "Prüft Objektidentität (is).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} is {b})",
            "C1(L12(x, None)){ A2 }",
            "if x is None:\n    pass",
        ),
        _cmd(
            "L13",
            "is_not",
            "Prüft Objekt-Nichtidentität (is not).",
            "expression",
            [
                _p("a", "expr", description="Linker Ausdruck."),
                _p("b", "expr", description="Rechter Ausdruck."),
            ],
            "({a} is not {b})",
            "C1(L13(x, None)){ A2 }",
            "if x is not None:\n    pass",
        ),
        _cmd(
            "L14",
            "all",
            "Prüft, ob alle Elemente eines Iterables wahr sind.",
            "expression",
            [_p("it", "expr", description="Iterable von Wahrheitswerten.")],
            "all({it})",
            "F1(L14(G1(True, True)))",
            "print(all([True, True]))",
        ),
        _cmd(
            "L15",
            "any",
            "Prüft, ob mindestens ein Element eines Iterables wahr ist.",
            "expression",
            [_p("it", "expr", description="Iterable von Wahrheitswerten.")],
            "any({it})",
            "F1(L15(G1(False, True)))",
            "print(any([False, True]))",
        ),
        # =====================================================================
        # Klasse M — Klassen & Objektorientierung (10 Befehle)
        # =====================================================================
        _cmd(
            "M1",
            "class_def",
            "Definiert eine Klasse optional mit einer oder mehreren Basisklassen.",
            "statement",
            [
                _p("name", "identifier", description="Klassenname."),
                _p("bases", "identifier", required=False, variadic=True, description="Optionale Basisklassen."),
            ],
            "class {name}[({bases})]:",
            'M1(N"Punkt"){ E1(N"__init__", N"self", N"x"){ M4(self, N"x", x) } }',
            "class Punkt:\n    def __init__(self, x):\n        self.x = x",
            requires_block=True,
        ),
        _cmd(
            "M2",
            "instantiate",
            "Erzeugt eine neue Instanz einer Klasse.",
            "expression",
            [
                _p("cls", "identifier", description="Klassenname."),
                _p("args", "expr", required=False, variadic=True, description="Konstruktor-Argumente (inkl. E6-Kwargs)."),
            ],
            "{cls}({args})",
            'B1(N"p", M2(N"Punkt", 5))',
            "p = Punkt(5)",
        ),
        _cmd(
            "M3",
            "attr_get",
            "Liest ein benanntes Attribut eines Objekts.",
            "expression",
            [
                _p("obj", "expr", description="Objektausdruck."),
                _p("attr", "identifier", description="Attributname."),
            ],
            "{obj}.{attr}",
            'F1(M3(p, N"x"))',
            "print(p.x)",
        ),
        _cmd(
            "M4",
            "attr_set",
            "Setzt ein benanntes Attribut eines Objekts.",
            "statement",
            [
                _p("obj", "expr", description="Objektausdruck."),
                _p("attr", "identifier", description="Attributname."),
                _p("val", "expr", description="Neuer Attributwert."),
            ],
            "{obj}.{attr} = {val}",
            'M4(p, N"x", 10)',
            "p.x = 10",
        ),
        _cmd(
            "M5",
            "method_call",
            "Ruft eine Methode auf einem Objekt auf.",
            "both",
            [
                _p("obj", "expr", description="Objektausdruck."),
                _p("method", "identifier", description="Methodenname."),
                _p("args", "expr", required=False, variadic=True, description="Argumente (inkl. E6-Kwargs)."),
            ],
            "{obj}.{method}({args})",
            'M5(p, N"verschiebe", 3)',
            "p.verschiebe(3)",
        ),
        _cmd(
            "M6",
            "super_call",
            "Ruft eine Methode der Oberklasse über super() auf.",
            "both",
            [
                _p("method", "identifier", description="Methodenname der Basisklasse."),
                _p("args", "expr", required=False, variadic=True, description="Argumente (inkl. E6-Kwargs)."),
            ],
            "super().{method}({args})",
            'M6(N"__init__", x)',
            "super().__init__(x)",
        ),
        _cmd(
            "M7",
            "isinstance",
            "Prüft, ob ein Objekt eine Instanz der angegebenen Klasse ist.",
            "expression",
            [
                _p("obj", "expr", description="Zu prüfendes Objekt."),
                _p("cls", "identifier", description="Klassenname."),
            ],
            "isinstance({obj}, {cls})",
            'F1(M7(p, N"Punkt"))',
            "print(isinstance(p, Punkt))",
        ),
        _cmd(
            "M8",
            "hasattr",
            "Prüft dynamisch, ob ein Objekt ein Attribut mit dem gegebenen Namen besitzt.",
            "expression",
            [
                _p("obj", "expr", description="Objekt."),
                _p("attr", "expr", description="Attributname als String-Ausdruck."),
            ],
            "hasattr({obj}, {attr})",
            'F1(M8(p, N"x"))',
            'print(hasattr(p, "x"))',
        ),
        _cmd(
            "M9",
            "getattr",
            "Liest ein Attribut dynamisch anhand seines Namens optional mit Standardwert.",
            "expression",
            [
                _p("obj", "expr", description="Objekt."),
                _p("attr", "expr", description="Attributname als String-Ausdruck."),
                _p("default", "expr", required=False, description="Optionaler Standardwert."),
            ],
            "getattr({obj}, {attr}[, {default}])",
            'F1(M9(p, N"y", 0))',
            'print(getattr(p, "y", 0))',
        ),
        _cmd(
            "M10",
            "setattr",
            "Setzt ein Attribut dynamisch anhand seines Namens.",
            "statement",
            [
                _p("obj", "expr", description="Objekt."),
                _p("attr", "expr", description="Attributname als String-Ausdruck."),
                _p("val", "expr", description="Neuer Attributwert."),
            ],
            "setattr({obj}, {attr}, {val})",
            'M10(p, N"y", 20)',
            'setattr(p, "y", 20)',
        ),
    ]


class CommandRegistry:
    """Zentrale, unveränderliche Single Source of Truth für alle Qodely-Cheap-Befehle."""

    def __init__(self, specs: list[CommandSpec] | None = None) -> None:
        raw_specs = specs if specs is not None else _build_all_specs()
        self._commands: dict[str, CommandSpec] = {}
        for spec in raw_specs:
            if spec.id in self._commands:
                raise ValueError(f"Doppelte Befehls-ID in der Registry: {spec.id}")
            self._commands[spec.id] = spec

    def __len__(self) -> int:
        return len(self._commands)

    def __contains__(self, command_id: object) -> bool:
        return isinstance(command_id, str) and command_id.upper() in self._commands

    def get(self, command_id: str) -> CommandSpec | None:
        """Liefert die Spezifikation einer Befehls-ID (Groß-/Kleinschreibung egal) oder None."""
        return self._commands.get(command_id.upper())

    def require(self, command_id: str) -> CommandSpec:
        """Liefert die Spezifikation einer Befehls-ID oder wirft einen KeyError."""
        spec = self._commands.get(command_id.upper())
        if spec is None:
            raise KeyError(f"Unbekannte Befehls-ID: {command_id}")
        return spec

    def list_all(self) -> list[CommandSpec]:
        """Liefert alle Befehle deterministisch nach Klasse (A–M) und Nummer sortiert."""
        return sorted(
            self._commands.values(),
            key=lambda s: (s.command_class, s.number),
        )

    def list_by_class(self, command_class: str) -> list[CommandSpec]:
        """Liefert alle Befehle einer bestimmten Klasse in numerischer Reihenfolge."""
        cls_upper = command_class.upper()
        return sorted(
            (s for s in self._commands.values() if s.command_class == cls_upper),
            key=lambda s: s.number,
        )

    def count_by_class(self) -> dict[str, int]:
        """Zählt alle registrierten Befehle je Klasse A–M."""
        counts: dict[str, int] = {}
        for cls in CLASS_ORDER:
            if cls == "N":
                continue
            counts[cls] = len(self.list_by_class(cls))
        return counts

    def to_json_dict(self) -> dict[str, Any]:
        """Exportiert die vollständige maschinenlesbare Befehlsreferenz als Dictionary."""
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
            "mode": "python",
            "total_commands": len(all_cmds),
            "syntax_rules": dict(SYNTAX_RULES_SUMMARY),
            "classes": classes_payload,
            "commands": [spec.to_dict() for spec in all_cmds],
        }

    def to_markdown(self) -> str:
        """Exportiert eine vollständige, deterministische Markdown-Referenz (COMMAND_REFERENCE.md)."""
        all_cmds = self.list_all()
        lines: list[str] = [
            "# Qodely-Cheap — Vollständige Befehlsreferenz (`COMMAND_REFERENCE.md`)",
            "",
            f"> **Modus:** Python (`python`)  ",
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
                "- Gültig: `N\"mein_name\"`, `N\"Hallo Welt\"`, `N\"Zeile 1\\nZeile 2\"`",
                "- Verboten: `N(10)`, `N1`, Rohstrings `\"Hallo\"`, sowie `N\"10\"` für numerische Parameter.",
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
                    "| ID | Name | Rolle | Signatur | Python-Ziel | Beschreibung |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for spec in cls_cmds:
                sig = spec.signature_qodely().replace("|", "\\|")
                tmpl = spec.python_template.replace("\n", " \\n ").replace("|", "\\|")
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
                lines.append(f"- **Python-Vorlage:** `{spec.python_template.replace(chr(10), ' / ')}`")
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
                    py_one_line = ex["python"].replace("\n", " ; ")
                    lines.append(f"- **Beispiel (Python):** `{py_one_line}`")
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"


DEFAULT_REGISTRY = CommandRegistry()


def get_default_registry() -> CommandRegistry:
    """Liefert die globale Standard-Instanz der Python-CommandRegistry."""
    return DEFAULT_REGISTRY
