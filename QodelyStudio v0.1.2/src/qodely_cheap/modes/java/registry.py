"""Zentrale Befehls-Registry (Single Source of Truth) für Qodely-Cheap (Java-Modus).

Definiert alle eigenständigen Java-17/21-Befehle der Klassen A–M sowie die
Klassenmetadaten inklusive Sonderklasse N (Namen und Text) und stellt
deterministische JSON- und Markdown-Exporte bereit.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

ParamType = Literal[
    "identifier",
    "type_name",
    "package_name",
    "text",
    "number",
    "bool",
    "expr",
]
CommandRole = Literal["statement", "expression", "both"]

REGISTRY_VERSION = "0.1.2-java"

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
            'Mit {expr}-Interpolation wird deterministisch Java-String-Verkettung ("..." + (expr)) erzeugt.'
        ),
    },
    "A": {
        "title": "Pakete, Importe & Laufzeit",
        "description": "Paketdeklarationen, Importe (normal & statisch), Platzhalter, Thread.sleep, System.exit, assert und Typname.",
    },
    "B": {
        "title": "Variablen, Konstanten, Zuweisungen & Casts",
        "description": "Lokale Variablen (var), Konstanten (final var), explizite Zuweisungen, Verbundoperatoren (+=, -=, *=, /=, %=), Typ-Casts und Null-Fallback.",
    },
    "C": {
        "title": "Bedingungen & Verzweigungen",
        "description": "if / else if / else-Blöcke, Ternär-Ausdruck sowie Java-17-Switch-Blöcke mit Pfeil-Cases (case ... -> { ... }).",
    },
    "D": {
        "title": "Schleifen & Iteration",
        "description": "Zählende for-Range-Schleifen, for-each über Collections, while, do-while sowie break und continue.",
    },
    "E": {
        "title": "Methoden, Aufrufe & Lambdas",
        "description": "Statische Methoden (oder Klassenmethoden in M1), return, direkte/explizite Aufrufe sowie Ein- und Zweiparameter-Lambdas.",
    },
    "F": {
        "title": "Ein- und Ausgabe (Console & Scanner)",
        "description": "Ausgaben über System.out.println/print/printf, Fehlerausgabe über System.err.println sowie Zeileneingabe per Scanner.",
    },
    "G": {
        "title": "Collections & Streams (ArrayList, LinkedHashMap, LinkedHashSet)",
        "description": "Veränderliche Listen, Maps und Sets, Elementzugriffe, Sortierung sowie Stream-Transformationen (map, filter).",
    },
    "H": {
        "title": "String-Operationen",
        "description": "Java-String-Methoden: length, toUpperCase, toLowerCase, trim, split, join, replace, contains, startsWith, endsWith, substring und format.",
    },
    "I": {
        "title": "Fehlerbehandlung (try/catch/finally/throw)",
        "description": "Strukturierte try/catch/finally-Ketten sowie das Auslösen von RuntimeException oder typisierten Exceptions mit throw.",
    },
    "J": {
        "title": "Dateien & NIO.2 (java.nio.file.Files)",
        "description": "Lesen, Schreiben, Zeilenlesen, Existenzprüfung und Löschen von Dateien über Files und Path.of.",
    },
    "K": {
        "title": "Mathematik (java.lang.Math)",
        "description": "Standard-Math-Funktionen (abs, round, floor, ceil, sqrt, pow, min, max, random) sowie Math.PI.",
    },
    "L": {
        "title": "Datum/Zeit, UUID & Typkonvertierung",
        "description": "java.time (LocalDate, LocalTime, LocalDateTime, Instant), UUID sowie String.valueOf, Integer.parseInt, Double.parseDouble und Boolean.parseBoolean.",
    },
    "M": {
        "title": "Klassen & Objektorientierung",
        "description": "Klassen mit Auto-Konstruktor und Einfachvererbung (extends), new-Instanziierung, Feld-/super-Zugriff, instanceof und Feldzuweisung.",
    },
}

SYNTAX_RULES_SUMMARY: dict[str, Any] = {
    "version": REGISTRY_VERSION,
    "mode": "java",
    "target": "Java 17 / Java 21 (Standard-Sprachfeatures, ohne Preview-Flags)",
    "command_pattern": "[A-Ma-m][1-9][0-9]*",
    "name_and_text_literal": 'N"..." / n"..." (ausschließlich Namen/Text, niemals für Zahlen; {expr} -> "..." + (expr))',
    "numbers": "-?[0-9]+(\\.[0-9]+)?",
    "booleans": {"True": "true", "False": "false"},
    "null_literal": {"None": "null"},
    "self_reference": {"self": "this"},
    "direct_identifiers": 'Bezeichner direkt (z. B. B1(x, 10), M1(Account, owner, balance)) oder als N"..."',
    "dot_notation_and_calls": "obj.attr, fn(args), obj.methode(args) (auch als Statement)",
    "infix_operators": {
        "+": "+",
        "-": "-",
        "*": "*",
        "/": "/",
        "//": "Math.floorDiv",
        "%": "%",
        "**": "Math.pow",
        "==": "== / Objects.equals",
        "!=": "!= / !Objects.equals",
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
        'N(123) oder N"123" in numerischen Parametern',
        "0er-Befehle (z. B. A0, B0)",
        "Rohstrings ohne N-Präfix",
    ],
}


@dataclass(frozen=True, slots=True)
class JavaParamSpec:
    """Spezifikation eines einzelnen Befehlsparameters im Java-Modus."""

    name: str
    param_type: ParamType
    required: bool = True
    variadic: bool = False
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialisiert die Parameterspezifikation als Dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class JavaCommandSpec:
    """Vollständige, deterministische Spezifikation eines Qodely-Cheap-Java-Befehls."""

    id: str
    command_class: str
    number: int
    name: str
    summary: str
    role: CommandRole
    params: tuple[JavaParamSpec, ...] = ()
    has_block: bool = False
    chain_after: tuple[str, ...] = ()
    require_inside: tuple[str, ...] = ()
    auto_imports: tuple[str, ...] = ()
    java_output: str = ""
    examples: tuple[str, ...] = ()
    error_conditions: tuple[str, ...] = ()

    @property
    def description(self) -> str:
        """Kompatibilitätsalias für ``summary``."""
        return self.summary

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
            "command_class": self.command_class,
            "number": self.number,
            "name": self.name,
            "signature": self.signature_qodely(),
            "summary": self.summary,
            "description": self.summary,
            "role": self.role,
            "params": [p.to_dict() for p in self.params],
            "min_args": self.min_args,
            "max_args": self.max_args,
            "has_block": self.has_block,
            "chain_after": list(self.chain_after),
            "require_inside": list(self.require_inside),
            "auto_imports": list(self.auto_imports),
            "java_output": self.java_output,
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
) -> JavaParamSpec:
    return JavaParamSpec(
        name=name,
        param_type=param_type,
        required=required,
        variadic=variadic,
        description=description,
    )


def _cmd(
    cmd_id: str,
    name: str,
    summary: str,
    role: CommandRole,
    params: list[JavaParamSpec],
    java_output: str,
    examples: list[str],
    *,
    has_block: bool = False,
    chain_after: tuple[str, ...] = (),
    require_inside: tuple[str, ...] = (),
    auto_imports: tuple[str, ...] = (),
    error_conditions: list[str] | None = None,
) -> JavaCommandSpec:
    command_class = cmd_id[0]
    number = int(cmd_id[1:])
    return JavaCommandSpec(
        id=cmd_id,
        command_class=command_class,
        number=number,
        name=name,
        summary=summary,
        role=role,
        params=tuple(params),
        has_block=has_block,
        chain_after=chain_after,
        require_inside=require_inside,
        auto_imports=auto_imports,
        java_output=java_output,
        examples=tuple(examples),
        error_conditions=tuple(error_conditions or ()),
    )


def _build_default_java_commands() -> list[JavaCommandSpec]:
    """Erstellt alle eigenständigen Java-Befehle (Klassen A–M)."""
    return [
        # =====================================================================
        # Klasse A — Pakete, Importe & Laufzeit (8 Befehle)
        # =====================================================================
        _cmd(
            "A1",
            "package",
            "Deklariert das Java-Paket am Dateianfang (package ...;).",
            "statement",
            [_p("name", "package_name", description="Gepunkteter Paketname, z. B. com.example.")],
            "package {name};",
            ["A1(demo.app) F1(N\"ok\")"],
        ),
        _cmd(
            "A2",
            "import",
            "Importiert eine Java-Klasse oder ein Paket (import ...;).",
            "statement",
            [_p("target", "package_name", description='Klassen- oder Paketpfad, z. B. java.util.List oder N"java.util.*".')],
            "import {target};",
            ['A2(java.util.Locale) F1(N"ok")'],
        ),
        _cmd(
            "A3",
            "import_static",
            "Importiert ein statisches Mitglied oder alle statischen Mitglieder (import static ...;).",
            "statement",
            [_p("target", "package_name", description='Statisches Ziel, z. B. java.lang.Math.PI oder N"java.lang.Math.*".')],
            "import static {target};",
            ['A3(java.lang.Math.PI) F1(PI)'],
        ),
        _cmd(
            "A4",
            "pass",
            "No-Op-Platzhalteranweisung (/* pass */).",
            "statement",
            [],
            "/* pass */",
            ["C1(True) { A4() }"],
        ),
        _cmd(
            "A5",
            "sleep_ms",
            "Pausiert den aktuellen Thread für die angegebene Dauer in Millisekunden (Thread.sleep).",
            "statement",
            [_p("ms", "number", description="Wartezeit in Millisekunden.")],
            "try { Thread.sleep({ms}); } catch (InterruptedException _e) { Thread.currentThread().interrupt(); }",
            ["A5(10)"],
            error_conditions=['N"..." als Millisekunden-Argument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "A6",
            "exit",
            "Beendet die JVM mit einem optionalen Exit-Code (Standard: 0).",
            "statement",
            [_p("code", "number", required=False, description="Optionaler Ganzzahl-Exit-Code.")],
            "System.exit({code});",
            ["C1(False) { A6(0) }"],
            error_conditions=['N"..." als Exit-Code wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "A7",
            "assert",
            "Prüft eine Java-Zusicherung (assert cond [: msg];).",
            "statement",
            [
                _p("cond", "expr", description="Zu prüfende boolesche Bedingung."),
                _p("msg", "expr", required=False, description="Optionale Fehlermeldung."),
            ],
            "assert {cond} : {msg};",
            ['B1(x, 5) A7(x > 0, N"x muss positiv sein")'],
        ),
        _cmd(
            "A8",
            "class_name",
            "Liefert den einfachen Java-Klassennamen eines Werts zur Laufzeit.",
            "expression",
            [_p("val", "expr", description="Beliebiger Ausdruck.")],
            "((Object) ({val})).getClass().getSimpleName()",
            ['B1(t, A8(42)) F1(t)'],
        ),
        # =====================================================================
        # Klasse B — Variablen, Konstanten, Zuweisungen & Casts (11 Befehle)
        # =====================================================================
        _cmd(
            "B1",
            "var_decl",
            "Deklariert eine lokale Variable mit var (bzw. Object bei None) oder weist einer bestehenden Variable/einem Feld zu.",
            "statement",
            [
                _p("name", "identifier", description="Variablenname oder Feldziel (z. B. self.balance)."),
                _p("val", "expr", description="Initial- oder Zuweisungswert."),
            ],
            "var {name} = {val};",
            ["B1(x, 10) F1(x)", "B1(empty, None) F1(empty)"],
        ),
        _cmd(
            "B2",
            "const_decl",
            "Deklariert eine unveränderliche lokale Konstante mit final var.",
            "statement",
            [
                _p("name", "identifier", description="Konstantenname."),
                _p("val", "expr", description="Konstanter Wert."),
            ],
            "final var {name} = {val};",
            ["B2(PI, 3.14159) F1(PI)"],
        ),
        _cmd(
            "B3",
            "assign",
            "Weist einer bereits deklarierten Variable oder einem Objektfeld einen neuen Wert zu (=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld (z. B. self.balance)."),
                _p("val", "expr", description="Neuer Wert."),
            ],
            "{target} = {val};",
            ["B1(x, 1) B3(x, 42) F1(x)"],
        ),
        _cmd(
            "B4",
            "add_assign",
            "Addiert oder konkateniert einen Wert direkt auf eine Variable oder ein Feld (+=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld."),
                _p("val", "expr", description="Summand oder anzuhängender Wert."),
            ],
            "{target} += {val};",
            ["B1(s, 10) B4(s, 5) F1(s)"],
        ),
        _cmd(
            "B5",
            "sub_assign",
            "Subtrahiert einen numerischen Wert direkt von einer Variable oder einem Feld (-=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld."),
                _p("val", "number", description="Subtrahend."),
            ],
            "{target} -= {val};",
            ["B1(s, 10) B5(s, 3) F1(s)"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B6",
            "mul_assign",
            "Multipliziert eine Variable oder ein Feld direkt mit einem Faktor (*=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld."),
                _p("val", "number", description="Faktor."),
            ],
            "{target} *= {val};",
            ["B1(s, 4) B6(s, 3) F1(s)"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B7",
            "div_assign",
            "Dividiert eine Variable oder ein Feld direkt durch einen Divisor (/=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld."),
                _p("val", "number", description="Divisor."),
            ],
            "{target} /= {val};",
            ["B1(s, 20) B7(s, 4) F1(s)"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B8",
            "mod_assign",
            "Berechnet den Divisionsrest direkt auf eine Variable oder ein Feld (%=).",
            "statement",
            [
                _p("target", "identifier", description="Zielvariable oder Feld."),
                _p("val", "number", description="Modulus."),
            ],
            "{target} %= {val};",
            ["B1(s, 10) B8(s, 3) F1(s)"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "B9",
            "cast",
            "Führt einen expliziten Java-Typ-Cast aus (((Type) (expr))).",
            "expression",
            [
                _p("expr", "expr", description="Zu konvertierender Ausdruck."),
                _p("type", "type_name", description="Zieltyp (z. B. int, double, String)."),
            ],
            "(({type}) ({expr}))",
            ["B1(n, B9(3.7, int)) F1(n)"],
        ),
        _cmd(
            "B10",
            "nullish",
            "Liefert einen Ersatzwert, falls der erste Ausdruck null ist (Objects.requireNonNullElse).",
            "expression",
            [
                _p("val", "expr", description="Möglicherweise null-wertiger Ausdruck."),
                _p("fallback", "expr", description="Nicht-null Ersatzwert."),
            ],
            "Objects.requireNonNullElse({val}, {fallback})",
            ['B1(label, B10(None, N"Standard")) F1(label)'],
            auto_imports=("import java.util.Objects;",),
        ),
        _cmd(
            "B11",
            "typed_var",
            "Deklariert eine explizit typisierte lokale Variable (Type name = val;).",
            "statement",
            [
                _p("type", "type_name", description="Java-Typ (z. B. int, double, String)."),
                _p("name", "identifier", description="Variablenname."),
                _p("val", "expr", description="Initialwert."),
            ],
            "{type} {name} = {val};",
            ["B11(double, ratio, 0.5) F1(ratio)"],
        ),
        # =====================================================================
        # Klasse C — Bedingungen & Verzweigungen (7 Befehle)
        # =====================================================================
        _cmd(
            "C1",
            "if",
            "Startet eine bedingte Verzweigung (if).",
            "statement",
            [_p("cond", "expr", description="Boolesche Bedingung.")],
            "if ({cond}) {\n    ...\n}",
            ['B1(x, 5) C1(x > 0) { F1(N"positiv") }'],
            has_block=True,
        ),
        _cmd(
            "C2",
            "else_if",
            "Fügt eine weitere Bedingungsklausel (else if) an C1 oder C2 an.",
            "statement",
            [_p("cond", "expr", description="Weitere boolesche Bedingung.")],
            "else if ({cond}) {\n    ...\n}",
            ['B1(x, 0) C1(x > 0) { F1(N"+") } C2(x == 0) { F1(N"0") }'],
            has_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C3",
            "else",
            "Fügt einen abschließenden Alternativzweig (else) an C1 oder C2 an.",
            "statement",
            [],
            "else {\n    ...\n}",
            ['B1(x, -1) C1(x > 0) { F1(N"+") } C3 { F1(N"-") }'],
            has_block=True,
            chain_after=("C1", "C2"),
        ),
        _cmd(
            "C4",
            "ternary",
            "Bedingter Ternär-Ausdruck ((cond ? t : f)).",
            "expression",
            [
                _p("cond", "expr", description="Boolesche Bedingung."),
                _p("t", "expr", description="Wert bei Wahr."),
                _p("f", "expr", description="Wert bei Falsch."),
            ],
            "({cond} ? {t} : {f})",
            ['B1(tag, C4(True, N"ja", N"nein")) F1(tag)'],
        ),
        _cmd(
            "C5",
            "switch",
            "Startet eine Java-17-Switch-Anweisung mit C6/C7-Zweigen.",
            "statement",
            [_p("expr", "expr", description="Selektor-Ausdruck (z. B. int oder String).")],
            "switch ({expr}) {\n    ...\n}",
            ['B1(day, 1) C5(day) { C6(1) { F1(N"Mon") } C7 { F1(N"Other") } }'],
            has_block=True,
        ),
        _cmd(
            "C6",
            "case",
            "Definiert einen Pfeil-Case-Zweig (case val -> { ... }) innerhalb von C5.",
            "statement",
            [_p("val", "expr", description="Konstanter Case-Wert.")],
            "case {val} -> {\n    ...\n}",
            ['B1(code, N"A") C5(code) { C6(N"A") { F1(N"Alpha") } C7 { F1(N"Other") } }'],
            has_block=True,
            require_inside=("C5",),
        ),
        _cmd(
            "C7",
            "default_case",
            "Definiert den Standardzweig (default -> { ... }) innerhalb von C5.",
            "statement",
            [],
            "default -> {\n    ...\n}",
            ['B1(n, 9) C5(n) { C6(1) { F1(N"eins") } C7 { F1(N"sonst") } }'],
            has_block=True,
            require_inside=("C5",),
        ),
        # =====================================================================
        # Klasse D — Schleifen & Iteration (6 Befehle)
        # =====================================================================
        _cmd(
            "D1",
            "for_range",
            "Zählende for-Schleife über (stop), (start, stop) oder (start, stop, step).",
            "statement",
            [
                _p("var", "identifier", description="Name der int-Laufvariable."),
                _p("start", "number", description="Endwert (bei 2 Arg.) oder Startwert (bei 3–4 Arg.)."),
                _p("stop", "number", required=False, description="Exklusiver Endwert."),
                _p("step", "number", required=False, description="Schrittweite (ungleich 0)."),
            ],
            "for (int {var} = {start}; {var} < {stop}; {var} += {step}) {\n    ...\n}",
            ["D1(i, 3) { F1(i) }", "D1(i, 0, 6, 2) { F1(i) }"],
            has_block=True,
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "D2",
            "for_each",
            "Iteriert mit Enhanced-for (for (var x : col)) über Liste, Set, Map oder String.",
            "statement",
            [
                _p("var", "identifier", description="Name der Elementvariable."),
                _p("iterable", "expr", description="Collection, Map oder String."),
            ],
            "for (var {var} : {iterable}) {\n    ...\n}",
            ["D2(x, G1(10, 20, 30)) { F1(x) }"],
            has_block=True,
        ),
        _cmd(
            "D3",
            "while",
            "Wiederholt einen Block, solange die Bedingung erfüllt ist (while).",
            "statement",
            [_p("cond", "expr", description="Boolesche Schleifenbedingung.")],
            "while ({cond}) {\n    ...\n}",
            ["B1(n, 3) D3(n > 0) { B5(n, 1) }"],
            has_block=True,
        ),
        _cmd(
            "D4",
            "do_while",
            "Fußgesteuerte Schleife (do { ... } while (cond);).",
            "statement",
            [_p("cond", "expr", description="Boolesche Fortsetzungsbedingung.")],
            "do {\n    ...\n} while ({cond});",
            ["B1(n, 0) D4(n < 2) { B4(n, 1) }"],
            has_block=True,
        ),
        _cmd(
            "D5",
            "break",
            "Bricht die unmittelbar umschließende Schleife ab (break;).",
            "statement",
            [],
            "break;",
            ["D1(i, 5) { C1(i == 2) { D5() } }"],
            require_inside=("D1", "D2", "D3", "D4"),
        ),
        _cmd(
            "D6",
            "continue",
            "Springt unmittelbar zur nächsten Iteration der umschließenden Schleife (continue;).",
            "statement",
            [],
            "continue;",
            ["D1(i, 5) { C1(i == 2) { D6() } F1(i) }"],
            require_inside=("D1", "D2", "D3", "D4"),
        ),
        # =====================================================================
        # Klasse E — Methoden, Aufrufe & Lambdas (6 Befehle)
        # =====================================================================
        _cmd(
            "E1",
            "method",
            "Definiert eine statische Methode in Main oder eine Instanzmethode innerhalb einer M1-Klasse (Typen werden deterministisch inferiert).",
            "statement",
            [
                _p("name", "identifier", description="Methodenname."),
                _p("params", "identifier", required=False, variadic=True, description="Parameternamen."),
            ],
            "static <Ret> {name}(<Params>) {\n    ...\n}",
            ["E1(add, a, b) { E2(a + b) } F1(add(3, 4))"],
            has_block=True,
        ),
        _cmd(
            "E2",
            "return",
            "Gibt optional einen Wert aus einer E1-Methode zurück (return [val];).",
            "statement",
            [_p("val", "expr", required=False, description="Optionaler Rückgabewert.")],
            "return {val};",
            ["E1(square, x) { E2(x * x) } F1(square(5))"],
            require_inside=("E1",),
        ),
        _cmd(
            "E3",
            "call",
            "Ruft eine statische oder lokale Methode explizit mit Argumenten auf.",
            "both",
            [
                _p("name", "identifier", description="Methodenname."),
                _p("args", "expr", required=False, variadic=True, description="Aufrufargumente."),
            ],
            "{name}({args})",
            ["E1(dbl, x) { E2(x * 2) } F1(E3(dbl, 21))"],
        ),
        _cmd(
            "E4",
            "lambda",
            "Erzeugt einen Java-Lambda-Ausdruck mit einem Parameter ((param -> body)).",
            "expression",
            [
                _p("param", "identifier", description="Lambda-Parametername."),
                _p("body", "expr", description="Ausdrucksrumpf."),
            ],
            "({param} -> {body})",
            ["B1(ys, G11(G1(1, 2, 3), E4(x, x * 2))) F1(ys)"],
        ),
        _cmd(
            "E5",
            "method_call",
            "Ruft eine Methode auf einem Objekt auf (obj.method(args...)).",
            "both",
            [
                _p("obj", "expr", description="Zielobjekt."),
                _p("method", "identifier", description="Methodenname."),
                _p("args", "expr", required=False, variadic=True, description="Methodenargumente."),
            ],
            "{obj}.{method}({args})",
            ['B1(u, E5(N"hallo", toUpperCase)) F1(u)'],
        ),
        _cmd(
            "E6",
            "bi_lambda",
            "Erzeugt einen Java-Lambda-Ausdruck mit zwei Parametern (((p1, p2) -> body)).",
            "expression",
            [
                _p("p1", "identifier", description="Erster Parametername."),
                _p("p2", "identifier", description="Zweiter Parametername."),
                _p("body", "expr", description="Ausdrucksrumpf."),
            ],
            "(({p1}, {p2}) -> {body})",
            ["B1(adder, E6(a, b, a + b)) F1(adder.apply(2, 3))"],
        ),
        # =====================================================================
        # Klasse F — Ein- und Ausgabe (5 Befehle)
        # =====================================================================
        _cmd(
            "F1",
            "println",
            "Gibt null, einen oder mehrere Werte mit Zeilenumbruch auf System.out aus.",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Auszugebende Werte.")],
            "System.out.println({vals});",
            ['F1(N"Hallo Java")', 'F1(N"Summe:", 42)'],
        ),
        _cmd(
            "F2",
            "print",
            "Gibt einen Wert ohne Zeilenumbruch auf System.out aus.",
            "statement",
            [_p("val", "expr", description="Auszugebender Wert.")],
            "System.out.print({val});",
            ['F2(N"Hallo ") F1(N"Welt")'],
        ),
        _cmd(
            "F3",
            "printf",
            "Gibt formatierten Text über System.out.printf aus.",
            "statement",
            [
                _p("fmt", "expr", description="Format-Zeichenkette (z. B. N\"%s: %d\\n\")."),
                _p("args", "expr", required=False, variadic=True, description="Format-Argumente."),
            ],
            "System.out.printf({fmt}, {args});",
            ['F3(N"%s=%d\\n", N"x", 7)'],
        ),
        _cmd(
            "F4",
            "err_println",
            "Gibt eine Fehlermeldung mit Zeilenumbruch auf System.err aus.",
            "statement",
            [_p("vals", "expr", required=False, variadic=True, description="Fehlerwerte.")],
            "System.err.println({vals});",
            ['F4(N"Fehler aufgetreten")'],
        ),
        _cmd(
            "F5",
            "input_line",
            "Liest eine Textzeile von System.in mittels Scanner (optional mit Prompt).",
            "expression",
            [_p("prompt", "expr", required=False, description="Optionaler Eingabe-Prompt.")],
            "_readLine({prompt})",
            ['C1(False) { B1(line, F5(N"Name: ")) F1(line) }'],
            auto_imports=("import java.util.Scanner;",),
        ),
        # =====================================================================
        # Klasse G — Collections & Streams (15 Befehle)
        # =====================================================================
        _cmd(
            "G1",
            "list",
            "Erstellt eine veränderliche ArrayList aus null oder mehr Elementen.",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Listenelemente.")],
            "new ArrayList<>(List.of({items}))",
            ["B1(xs, G1(1, 2, 3)) F1(xs)"],
            auto_imports=("import java.util.ArrayList;",),
        ),
        _cmd(
            "G2",
            "map",
            "Erstellt eine veränderliche LinkedHashMap aus abwechselnden Schlüssel-Wert-Paaren.",
            "expression",
            [_p("kv", "expr", required=False, variadic=True, description="Gerade Anzahl an Schlüssel-/Wert-Paaren.")],
            "new LinkedHashMap<>(Map.of({kv}))",
            ['B1(m, G2(N"a", 1, N"b", 2)) F1(m)'],
            auto_imports=("import java.util.LinkedHashMap;",),
            error_conditions=["Ungerade Anzahl an Schlüssel-/Wert-Argumenten wird abgelehnt (VAL007)."],
        ),
        _cmd(
            "G3",
            "set",
            "Erstellt ein veränderliches LinkedHashSet (erhält Einfügereihenfolge, dedupliziert sicher).",
            "expression",
            [_p("items", "expr", required=False, variadic=True, description="Set-Elemente.")],
            "new LinkedHashSet<>(List.of({items}))",
            ["B1(s, G3(1, 2, 2, 3)) F1(s)"],
            auto_imports=("import java.util.LinkedHashSet;",),
        ),
        _cmd(
            "G4",
            "add",
            "Fügt einer Liste oder einem Set ein Element hinzu (col.add(item);).",
            "statement",
            [
                _p("col", "expr", description="ArrayList oder LinkedHashSet."),
                _p("item", "expr", description="Hinzuzufügendes Element."),
            ],
            "{col}.add({item});",
            ["B1(xs, G1(1, 2)) G4(xs, 3) F1(xs)"],
        ),
        _cmd(
            "G5",
            "get",
            "Liest ein Element per Index aus einer Liste oder per Schlüssel aus einer Map (col.get(key)).",
            "expression",
            [
                _p("col", "expr", description="List oder Map."),
                _p("key", "expr", description="Index (int) oder Map-Schlüssel."),
            ],
            "{col}.get({key})",
            ["B1(xs, G1(10, 20)) F1(G5(xs, 1))"],
        ),
        _cmd(
            "G6",
            "set",
            "Aktualisiert ein Element in einer Liste (col.set(idx, val)) oder Map (col.put(k, val)).",
            "statement",
            [
                _p("col", "expr", description="List oder Map."),
                _p("key", "expr", description="Index oder Schlüssel."),
                _p("val", "expr", description="Neuer Wert."),
            ],
            "{col}.set({key}, {val});",
            ["B1(xs, G1(1, 2)) G6(xs, 0, 99) F1(xs)"],
        ),
        _cmd(
            "G7",
            "remove",
            "Entfernt ein Element per Index/Schlüssel/Wert aus List, Map oder Set (col.remove(arg)).",
            "both",
            [
                _p("col", "expr", description="List, Map oder Set."),
                _p("key", "expr", description="Index, Schlüssel oder Element."),
            ],
            "{col}.remove({key})",
            ["B1(xs, G1(10, 20, 30)) G7(xs, 1) F1(xs)"],
        ),
        _cmd(
            "G8",
            "size",
            "Liefert die Anzahl der Elemente einer Collection oder Map (col.size()).",
            "expression",
            [_p("col", "expr", description="List, Map oder Set.")],
            "{col}.size()",
            ["B1(n, G8(G1(1, 2, 3))) F1(n)"],
        ),
        _cmd(
            "G9",
            "contains",
            "Prüft, ob ein Element in List/Set (contains) oder ein Schlüssel in Map (containsKey) enthalten ist.",
            "expression",
            [
                _p("col", "expr", description="List, Set oder Map."),
                _p("item", "expr", description="Gesuchtes Element oder Schlüssel."),
            ],
            "{col}.contains({item})",
            ["B1(ok, G9(G1(1, 2, 3), 2)) F1(ok)"],
        ),
        _cmd(
            "G10",
            "sort",
            "Sortiert eine veränderliche Liste in-place in natürlicher Ordnung (Collections.sort).",
            "statement",
            [_p("list", "expr", description="Zu sortierende Liste.")],
            "Collections.sort({list});",
            ["B1(xs, G1(3, 1, 2)) G10(xs) F1(xs)"],
            auto_imports=("import java.util.Collections;",),
        ),
        _cmd(
            "G11",
            "stream_map",
            "Transformiert jedes Element einer Collection per Java Stream API (.stream().map(fn).toList()).",
            "expression",
            [
                _p("col", "expr", description="Quell-Collection."),
                _p("fn", "expr", description="Transformations-Lambda (z. B. E4(x, x * 2))."),
            ],
            "{col}.stream().map({fn}).toList()",
            ["B1(doubled, G11(G1(1, 2, 3), E4(x, x * 2))) F1(doubled)"],
        ),
        _cmd(
            "G12",
            "stream_filter",
            "Filtert Elemente einer Collection per Java Stream API (.stream().filter(pred).toList()).",
            "expression",
            [
                _p("col", "expr", description="Quell-Collection."),
                _p("pred", "expr", description="Prädikat-Lambda (z. B. E4(x, x > 1))."),
            ],
            "{col}.stream().filter({pred}).toList()",
            ["B1(big, G12(G1(1, 2, 3, 4), E4(x, x > 2))) F1(big)"],
        ),
        _cmd(
            "G13",
            "map_put",
            "Setzt einen Schlüssel-Wert-Eintrag in einer Map (map.put(key, val);).",
            "statement",
            [
                _p("map", "expr", description="Ziel-Map."),
                _p("key", "expr", description="Schlüssel."),
                _p("val", "expr", description="Wert."),
            ],
            "{map}.put({key}, {val});",
            ['B1(m, G2(N"a", 1)) G13(m, N"b", 2) F1(m)'],
        ),
        _cmd(
            "G14",
            "map_keys",
            "Liefert alle Schlüssel einer Map als neue ArrayList.",
            "expression",
            [_p("map", "expr", description="Quell-Map.")],
            "new ArrayList<>({map}.keySet())",
            ['B1(m, G2(N"a", 1, N"b", 2)) F1(G14(m))'],
            auto_imports=("import java.util.ArrayList;",),
        ),
        _cmd(
            "G15",
            "map_values",
            "Liefert alle Werte einer Map als neue ArrayList.",
            "expression",
            [_p("map", "expr", description="Quell-Map.")],
            "new ArrayList<>({map}.values())",
            ['B1(m, G2(N"a", 1, N"b", 2)) F1(G15(m))'],
            auto_imports=("import java.util.ArrayList;",),
        ),
        # =====================================================================
        # Klasse H — String-Operationen (12 Befehle)
        # =====================================================================
        _cmd(
            "H1",
            "str_length",
            "Liefert die Zeichenanzahl eines Strings (s.length()).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.length()",
            ['F1(H1(N"Qodely"))'],
        ),
        _cmd(
            "H2",
            "str_upper",
            "Wandelt eine Zeichenkette in Großbuchstaben um (s.toUpperCase()).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.toUpperCase()",
            ['F1(H2(N"hallo"))'],
        ),
        _cmd(
            "H3",
            "str_lower",
            "Wandelt eine Zeichenkette in Kleinbuchstaben um (s.toLowerCase()).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.toLowerCase()",
            ['F1(H3(N"HALLO"))'],
        ),
        _cmd(
            "H4",
            "str_trim",
            "Entfernt führende und abschließende Leerzeichen (s.trim()).",
            "expression",
            [_p("s", "expr", description="Zeichenkette.")],
            "{s}.trim()",
            ['F1(H4(N"  hi  "))'],
        ),
        _cmd(
            "H5",
            "str_split",
            "Teilt eine Zeichenkette anhand eines literalen Trennzeichens in eine List<String>.",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("sep", "expr", description="Literales Trennzeichen."),
            ],
            "new ArrayList<>(Arrays.asList({s}.split(Pattern.quote({sep}))))",
            ['B1(parts, H5(N"a,b,c", N",")) F1(parts)'],
            auto_imports=(
                "import java.util.ArrayList;",
                "import java.util.Arrays;",
                "import java.util.regex.Pattern;",
            ),
        ),
        _cmd(
            "H6",
            "str_join",
            "Verbindet eine Liste von Strings mit einem Trennzeichen (String.join(sep, items)).",
            "expression",
            [
                _p("sep", "expr", description="Trennzeichen."),
                _p("items", "expr", description="Iterable von Strings."),
            ],
            "String.join({sep}, {items})",
            ['F1(H6(N"-", G1(N"a", N"b", N"c")))'],
        ),
        _cmd(
            "H7",
            "str_replace",
            "Ersetzt alle literalen Vorkommen eines Teilstrings (s.replace(old, new)).",
            "expression",
            [
                _p("s", "expr", description="Ausgangs-String."),
                _p("old", "expr", description="Zu ersetzender Teilstring."),
                _p("new", "expr", description="Ersatz-Teilstring."),
            ],
            "{s}.replace({old}, {new})",
            ['F1(H7(N"a-b-c", N"-", N"_"))'],
        ),
        _cmd(
            "H8",
            "str_contains",
            "Prüft, ob ein Teilstring enthalten ist (s.contains(sub)).",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("sub", "expr", description="Gesuchter Teilstring."),
            ],
            "{s}.contains({sub})",
            ['F1(H8(N"Qodely-Cheap", N"Cheap"))'],
        ),
        _cmd(
            "H9",
            "str_starts_with",
            "Prüft, ob ein String mit einem Präfix beginnt (s.startsWith(prefix)).",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("prefix", "expr", description="Präfix."),
            ],
            "{s}.startsWith({prefix})",
            ['F1(H9(N"Java21", N"Java"))'],
        ),
        _cmd(
            "H10",
            "str_ends_with",
            "Prüft, ob ein String mit einem Suffix endet (s.endsWith(suffix)).",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("suffix", "expr", description="Suffix."),
            ],
            "{s}.endsWith({suffix})",
            ['F1(H10(N"Main.java", N".java"))'],
        ),
        _cmd(
            "H11",
            "str_substring",
            "Extrahiert einen Teilstring per Start- und optionalem Endindex (s.substring(start[, end])).",
            "expression",
            [
                _p("s", "expr", description="Zeichenkette."),
                _p("start", "number", description="Inklusiver Startindex."),
                _p("end", "number", required=False, description="Optionaler exklusiver Endindex."),
            ],
            "{s}.substring({start}, {end})",
            ['F1(H11(N"Qodely", 0, 4))'],
            error_conditions=['N"..." als Index-Argument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "H12",
            "str_format",
            "Formatiert eine Zeichenkette mittels String.format(fmt, args...).",
            "expression",
            [
                _p("fmt", "expr", description="Format-Vorlage."),
                _p("args", "expr", required=False, variadic=True, description="Format-Argumente."),
            ],
            "String.format({fmt}, {args})",
            ['F1(H12(N"%s=%d", N"ok", 1))'],
        ),
        # =====================================================================
        # Klasse I — Fehlerbehandlung (4 Befehle)
        # =====================================================================
        _cmd(
            "I1",
            "try",
            "Startet einen try-Block (erfordert mindestens ein anschließendes I2 oder I3).",
            "statement",
            [],
            "try {\n    ...\n}",
            ['I1 { I4(N"boom") } I2(err) { F1(err.getMessage()) }'],
            has_block=True,
        ),
        _cmd(
            "I2",
            "catch",
            "Fängt eine Exception nach I1 (I2(err) -> catch (Exception err), I2(ExcType, err) -> catch (ExcType err)).",
            "statement",
            [
                _p("arg1", "type_name", required=False, description="Fehlervariable (bei 1 Arg.) oder Exception-Typ (bei 2 Arg.)."),
                _p("arg2", "identifier", required=False, description="Fehlervariable bei explizitem Exception-Typ."),
            ],
            "catch ({type} {var}) {\n    ...\n}",
            ['I1 { I4(IllegalArgumentException, N"bad") } I2(IllegalArgumentException, err) { F1(err.getMessage()) }'],
            has_block=True,
            chain_after=("I1", "I2"),
        ),
        _cmd(
            "I3",
            "finally",
            "Definiert einen abschließenden finally-Block nach I1 oder I2.",
            "statement",
            [],
            "finally {\n    ...\n}",
            ['I1 { F1(N"try") } I3 { F1(N"done") }'],
            has_block=True,
            chain_after=("I1", "I2"),
        ),
        _cmd(
            "I4",
            "throw",
            "Löst eine RuntimeException (1 Arg.) oder eine angegebene Exception-Klasse (2 Arg.) aus.",
            "statement",
            [
                _p("arg1", "expr", description="Fehlermeldung (1 Arg.) oder Exception-Klassenname (2 Arg.)."),
                _p("msg", "expr", required=False, description="Fehlermeldung bei 2 Argumenten."),
            ],
            "throw new RuntimeException({msg});",
            ['I1 { I4(N"boom") } I2(err) { F1(err.getMessage()) }'],
        ),
        # =====================================================================
        # Klasse J — Dateien & NIO.2 (5 Befehle)
        # =====================================================================
        _cmd(
            "J1",
            "read_file",
            "Liest den gesamten Inhalt einer UTF-8-Datei als String (Files.readString(Path.of(path))).",
            "expression",
            [_p("path", "expr", description="Dateipfad als String.")],
            "Files.readString(Path.of({path}))",
            ['C1(False) { B1(txt, J1(N"demo.txt")) F1(txt) }'],
            auto_imports=(
                "import java.nio.file.Files;",
                "import java.nio.file.Path;",
            ),
        ),
        _cmd(
            "J2",
            "write_file",
            "Schreibt Text als UTF-8 in eine Datei (Files.writeString(Path.of(path), ...)).",
            "statement",
            [
                _p("path", "expr", description="Dateipfad als String."),
                _p("content", "expr", description="Zu schreibender Inhalt."),
            ],
            "Files.writeString(Path.of({path}), String.valueOf({content}));",
            ['C1(False) { J2(N"out.txt", N"Hallo") }'],
            auto_imports=(
                "import java.nio.file.Files;",
                "import java.nio.file.Path;",
            ),
        ),
        _cmd(
            "J3",
            "file_exists",
            "Prüft, ob eine Datei oder ein Verzeichnis existiert (Files.exists(Path.of(path))).",
            "expression",
            [_p("path", "expr", description="Zu prüfender Pfad.")],
            "Files.exists(Path.of({path}))",
            ['B1(ex, J3(N"README.md")) F1(ex)'],
            auto_imports=(
                "import java.nio.file.Files;",
                "import java.nio.file.Path;",
            ),
        ),
        _cmd(
            "J4",
            "read_lines",
            "Liest alle Zeilen einer Datei als List<String> (Files.readAllLines(Path.of(path))).",
            "expression",
            [_p("path", "expr", description="Dateipfad.")],
            "Files.readAllLines(Path.of({path}))",
            ['C1(False) { B1(lines, J4(N"demo.txt")) F1(lines) }'],
            auto_imports=(
                "import java.nio.file.Files;",
                "import java.nio.file.Path;",
            ),
        ),
        _cmd(
            "J5",
            "delete_file",
            "Löscht eine Datei, falls sie existiert (Files.deleteIfExists(Path.of(path))).",
            "statement",
            [_p("path", "expr", description="Zu löschender Dateipfad.")],
            "Files.deleteIfExists(Path.of({path}));",
            ['C1(False) { J5(N"temp.txt") }'],
            auto_imports=(
                "import java.nio.file.Files;",
                "import java.nio.file.Path;",
            ),
        ),
        # =====================================================================
        # Klasse K — Mathematik (10 Befehle)
        # =====================================================================
        _cmd(
            "K1",
            "math_abs",
            "Berechnet den Absolutbetrag einer Zahl (Math.abs).",
            "expression",
            [_p("x", "number", description="Numerischer Wert.")],
            "Math.abs({x})",
            ["F1(K1(-42))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K2",
            "math_round",
            "Rundet eine Gleitkommazahl auf die nächste Ganzzahl (Math.round).",
            "expression",
            [_p("x", "number", description="Gleitkommazahl.")],
            "Math.round({x})",
            ["F1(K2(3.6))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K3",
            "math_floor",
            "Rundet eine Zahl ab (Math.floor).",
            "expression",
            [_p("x", "number", description="Numerischer Wert.")],
            "Math.floor({x})",
            ["F1(K3(3.9))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K4",
            "math_ceil",
            "Rundet eine Zahl auf (Math.ceil).",
            "expression",
            [_p("x", "number", description="Numerischer Wert.")],
            "Math.ceil({x})",
            ["F1(K4(3.1))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K5",
            "math_sqrt",
            "Berechnet die Quadratwurzel einer Zahl (Math.sqrt).",
            "expression",
            [_p("x", "number", description="Nicht-negative Zahl.")],
            "Math.sqrt({x})",
            ["F1(K5(16))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K6",
            "math_pow",
            "Berechnet die Potenz base^exp (Math.pow).",
            "expression",
            [
                _p("base", "number", description="Basis."),
                _p("exp", "number", description="Exponent."),
            ],
            "Math.pow({base}, {exp})",
            ["F1(K6(2, 10))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K7",
            "math_min",
            "Liefert das Minimum zweier Zahlen (Math.min).",
            "expression",
            [
                _p("a", "number", description="Erste Zahl."),
                _p("b", "number", description="Zweite Zahl."),
            ],
            "Math.min({a}, {b})",
            ["F1(K7(7, 3))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K8",
            "math_max",
            "Liefert das Maximum zweier Zahlen (Math.max).",
            "expression",
            [
                _p("a", "number", description="Erste Zahl."),
                _p("b", "number", description="Zweite Zahl."),
            ],
            "Math.max({a}, {b})",
            ["F1(K8(7, 3))"],
            error_conditions=['N"..." als Zahlenargument wird abgelehnt (VAL004).'],
        ),
        _cmd(
            "K9",
            "math_random",
            "Liefert eine zufällige double-Zahl in [0.0, 1.0) (Math.random()).",
            "expression",
            [],
            "Math.random()",
            ["B1(r, K9()) F1(r)"],
        ),
        _cmd(
            "K10",
            "math_pi",
            "Liefert die Kreiszahl Pi (Math.PI).",
            "expression",
            [],
            "Math.PI",
            ["F1(K10())"],
        ),
        # =====================================================================
        # Klasse L — Datum/Zeit, UUID & Typkonvertierung (9 Befehle)
        # =====================================================================
        _cmd(
            "L1",
            "date_now",
            "Liefert das aktuelle lokale Datum (LocalDate.now()).",
            "expression",
            [],
            "LocalDate.now()",
            ["B1(d, L1()) F1(d)"],
            auto_imports=("import java.time.LocalDate;",),
        ),
        _cmd(
            "L2",
            "time_now",
            "Liefert die aktuelle lokale Uhrzeit (LocalTime.now()).",
            "expression",
            [],
            "LocalTime.now()",
            ["B1(t, L2()) F1(t)"],
            auto_imports=("import java.time.LocalTime;",),
        ),
        _cmd(
            "L3",
            "datetime_now",
            "Liefert das aktuelle lokale Datum mit Uhrzeit (LocalDateTime.now()).",
            "expression",
            [],
            "LocalDateTime.now()",
            ["B1(dt, L3()) F1(dt)"],
            auto_imports=("import java.time.LocalDateTime;",),
        ),
        _cmd(
            "L4",
            "instant_now",
            "Liefert den aktuellen UTC-Zeitstempel (Instant.now()).",
            "expression",
            [],
            "Instant.now()",
            ["B1(ts, L4()) F1(ts)"],
            auto_imports=("import java.time.Instant;",),
        ),
        _cmd(
            "L5",
            "uuid_random",
            "Erzeugt eine zufällige UUID v4 als String (UUID.randomUUID().toString()).",
            "expression",
            [],
            "UUID.randomUUID().toString()",
            ["B1(id, L5()) F1(id)"],
            auto_imports=("import java.util.UUID;",),
        ),
        _cmd(
            "L6",
            "to_string",
            "Konvertiert einen beliebigen Wert in eine Zeichenkette (String.valueOf).",
            "expression",
            [_p("val", "expr", description="Zu konvertierender Wert.")],
            "String.valueOf({val})",
            ["B1(s, L6(42)) F1(s)"],
        ),
        _cmd(
            "L7",
            "parse_int",
            "Parst eine Zeichenkette als int (Integer.parseInt).",
            "expression",
            [_p("text", "expr", description="Zahlen-String.")],
            "Integer.parseInt({text})",
            ['B1(n, L7(N"42")) F1(n)'],
        ),
        _cmd(
            "L8",
            "parse_double",
            "Parst eine Zeichenkette als double (Double.parseDouble).",
            "expression",
            [_p("text", "expr", description="Gleitkomma-String.")],
            "Double.parseDouble({text})",
            ['B1(d, L8(N"3.14")) F1(d)'],
        ),
        _cmd(
            "L9",
            "parse_bool",
            "Parst eine Zeichenkette als boolean (Boolean.parseBoolean).",
            "expression",
            [_p("text", "expr", description="Boolescher String.")],
            "Boolean.parseBoolean({text})",
            ['B1(ok, L9(N"true")) F1(ok)'],
        ),
        # =====================================================================
        # Klasse M — Klassen & Objektorientierung (5 Befehle)
        # =====================================================================
        _cmd(
            "M1",
            "class_def",
            "Definiert eine Java-Klasse mit optionaler Basisklasse (Großbuchstabe) und Auto-Konstruktorfeldern (Kleinbuchstaben).",
            "statement",
            [
                _p("Name", "identifier", description="Klassenname (UpperCamelCase)."),
                _p("base_or_fields", "identifier", required=False, variadic=True, description="Optional eine Basisklasse (Großbuchstabe) sowie Konstruktorfelder (Kleinbuchstaben)."),
            ],
            "static class {Name} [extends {Base}] {\n    ...\n}",
            [
                'M1(Account, owner, balance) { E1(deposit, amount) { B4(self.balance, amount) } E1(summary) { E2(N"{self.owner}: {self.balance}") } } B1(acc, M2(Account, N"Ada", 100)) acc.deposit(50) F1(acc.summary())',
                'M1(Animal, name) { E1(speak) { E2(self.name) } } M1(Dog, Animal, breed) { E1(info) { E2(N"{self.name} ({self.breed})") } } B1(d, M2(Dog, N"Rex", N"Collie")) F1(d.info())',
            ],
            has_block=True,
        ),
        _cmd(
            "M2",
            "new_instance",
            "Erzeugt eine neue Klasseninstanz mit new Cls(args...).",
            "expression",
            [
                _p("Cls", "identifier", description="Klassenname."),
                _p("args", "expr", required=False, variadic=True, description="Konstruktorargumente."),
            ],
            "new {Cls}({args})",
            ['M1(Point, x, y) { A4() } B1(p, M2(Point, 3, 4)) F1(p.x)'],
        ),
        _cmd(
            "M3",
            "field_or_super",
            "Greift auf ein Objektfeld zu (M3(obj, field) -> obj.field) oder ruft eine Superklassen-Methode auf (M3(super, method, args...)).",
            "both",
            [
                _p("target", "expr", description="Objekt oder Schlüsselwort super."),
                _p("member", "identifier", required=False, description="Feld- oder Super-Methodenname."),
                _p("args", "expr", required=False, variadic=True, description="Optionale Argumente bei super-Methodenaufruf."),
            ],
            "{target}.{member} / super.{member}({args})",
            [
                'M1(Box, value) { A4() } B1(b, M2(Box, 42)) F1(M3(b, value))',
                'M1(Base, label) { E1(tag) { E2(self.label) } } M1(Sub, Base) { E1(tag) { E2(N"[{M3(super, tag)}]") } } B1(s, M2(Sub, N"ok")) F1(s.tag())',
            ],
        ),
        _cmd(
            "M4",
            "instanceof",
            "Prüft, ob ein Objekt eine Instanz einer Klasse ist ((obj instanceof Cls)).",
            "expression",
            [
                _p("obj", "expr", description="Zu prüfendes Objekt."),
                _p("Cls", "type_name", description="Klassenname."),
            ],
            "({obj} instanceof {Cls})",
            ["M1(Box) { A4() } B1(b, M2(Box)) F1(M4(b, Box))"],
        ),
        _cmd(
            "M5",
            "set_field",
            "Setzt den Wert eines Objektfelds (obj.field = val;).",
            "statement",
            [
                _p("obj", "expr", description="Zielobjekt."),
                _p("field", "identifier", description="Feldname."),
                _p("val", "expr", description="Neuer Feldwert."),
            ],
            "{obj}.{field} = {val};",
            ["M1(Counter, n) { A4() } B1(c, M2(Counter, 1)) M5(c, n, 9) F1(c.n)"],
        ),
    ]


class JavaCommandRegistry:
    """Deterministische Befehls-Registry für den eigenständigen Java-Modus."""

    def __init__(self, commands: list[JavaCommandSpec] | None = None) -> None:
        specs = _build_default_java_commands() if commands is None else commands
        self._commands: dict[str, JavaCommandSpec] = {}
        for spec in specs:
            if spec.id in self._commands:
                raise ValueError(f"Doppelte Java-Befehls-ID in Registry: {spec.id}")
            self._commands[spec.id] = spec

    def get(self, command_id: str) -> JavaCommandSpec | None:
        """Liefert die Spezifikation für eine Befehls-ID (Groß-/Kleinschreibung egal) oder None."""
        return self._commands.get(command_id.upper())

    def __contains__(self, command_id: str) -> bool:
        return isinstance(command_id, str) and command_id.upper() in self._commands

    def __len__(self) -> int:
        return len(self._commands)

    def list_all(self) -> list[JavaCommandSpec]:
        """Liefert alle Java-Befehle in deterministischer Klassen- und Nummernreihenfolge."""
        return sorted(
            self._commands.values(),
            key=lambda s: (s.command_class, s.number),
        )

    def list_by_class(self, command_class: str) -> list[JavaCommandSpec]:
        """Liefert alle Java-Befehle einer bestimmten Klasse in numerischer Reihenfolge."""
        return sorted(
            (s for s in self._commands.values() if s.command_class == command_class),
            key=lambda s: s.number,
        )

    def count_by_class(self) -> dict[str, int]:
        """Zählt alle registrierten Java-Befehle je Klasse A–M."""
        counts: dict[str, int] = {}
        for cls in CLASS_ORDER:
            if cls == "N":
                continue
            counts[cls] = len(self.list_by_class(cls))
        return counts

    def to_json_dict(self) -> dict[str, Any]:
        """Exportiert die vollständige maschinenlesbare Java-Befehlsreferenz als Dictionary."""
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
            "mode": "java",
            "command_count": len(all_cmds),
            "total_commands": len(all_cmds),
            "syntax_rules": dict(SYNTAX_RULES_SUMMARY),
            "classes": classes_payload,
            "commands": [spec.to_dict() for spec in all_cmds],
        }

    def to_markdown(self) -> str:
        """Exportiert eine vollständige, deterministische Markdown-Referenz für den Java-Modus."""
        all_cmds = self.list_all()
        lines: list[str] = [
            "# Qodely-Cheap — Java-Befehlsreferenz (`COMMAND_REFERENCE_JAVA.md`)",
            "",
            "> **Modus:** Java (`java`, Java 17 / Java 21, ohne Preview-Features)  ",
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
                '- Gültig: `N"mein_name"`, `N"Hallo Welt"`, `N"{self.owner}: {self.balance}"`',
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
                    "| ID | Name | Rolle | Signatur | Java-Ausgabe | Beschreibung |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for spec in cls_cmds:
                sig = spec.signature_qodely().replace("|", "\\|")
                tmpl = spec.java_output.replace("\n", " \\n ").replace("|", "\\|")
                desc = spec.summary.replace("|", "\\|")
                lines.append(
                    f"| `{spec.id}` | `{spec.name}` | `{spec.role}` | `{sig}` | `{tmpl}` | {desc} |"
                )

            lines.append("")
            for spec in cls_cmds:
                lines.append(f"### `{spec.id}` — `{spec.name}`")
                lines.append("")
                lines.append(spec.summary)
                lines.append("")
                lines.append(f"- **Rolle:** `{spec.role}`")
                lines.append(f"- **Signatur:** `{spec.signature_qodely()}`")
                lines.append(f"- **Java-Ausgabe:** `{spec.java_output.replace(chr(10), ' / ')}`")
                if spec.auto_imports:
                    imports_str = ", ".join(f"`{imp}`" for imp in spec.auto_imports)
                    lines.append(f"- **Auto-Imports:** {imports_str}")
                if spec.chain_after:
                    lines.append(
                        f"- **Kette nach:** {', '.join(f'`{c}`' for c in spec.chain_after)}"
                    )
                if spec.require_inside:
                    lines.append(
                        f"- **Nur innerhalb von:** {', '.join(f'`{c}`' for c in spec.require_inside)}"
                    )
                if spec.examples:
                    for idx, ex in enumerate(spec.examples, start=1):
                        label = "Beispiel (`.qc`)" if len(spec.examples) == 1 else f"Beispiel {idx} (`.qc`)"
                        lines.append(f"- **{label}:** `{ex}`")
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"


DEFAULT_JAVA_REGISTRY = JavaCommandRegistry()


def get_default_java_registry() -> JavaCommandRegistry:
    """Liefert die globale Standard-Instanz der Java-CommandRegistry."""
    return DEFAULT_JAVA_REGISTRY
