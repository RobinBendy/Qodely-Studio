"""FastAPI-Backend für Qodely Studio (Human Mode, AI Mode, Doku, Sandbox, Export)."""

from __future__ import annotations

from datetime import datetime, timezone
import inspect
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import sys

from qodely_cheap import __version__
from qodely_cheap.common.exporter import export_python_file
from qodely_cheap.common.mode_interface import SUPPORTED_MODES
from qodely_cheap.mcp import QodelyMCPServer
from qodely_cheap.modes.python.pipeline import transpile_python, validate_python
from qodely_cheap.modes.python.registry import DEFAULT_REGISTRY
from qodely_cheap.security.sandbox import run_code_sandboxed, run_python_sandboxed


def _normalize_lang(lang: str | None, default: str = "en") -> str:
    cleaned = (lang or "").strip().lower()
    if cleaned.startswith("de"):
        return "de"
    if cleaned.startswith("en"):
        return "en"
    return default


def _resolve_static_dir() -> Path:
    """Ermittelt das statische Frontend-Verzeichnis für Source- und PyInstaller-.exe-Betrieb."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        bundled = Path(meipass) / "qodely_cheap" / "studio" / "static"
        if bundled.is_dir():
            return bundled
    return Path(__file__).resolve().parent / "static"


def _resolve_default_export_dir() -> Path:
    """Ermittelt das Standard-Exportverzeichnis (neben der .exe im Frozen-Modus)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "exports"
    return Path("exports")


_LEGAL_DOC_SPECS: tuple[dict[str, str], ...] = (
    {
        "id": "license",
        "title": "Proprietary License",
        "title_de": "Proprietäre Lizenz",
        "filename": "LICENSE",
        "repo_rel": "LICENSE",
        "frozen_rel": "legal/LICENSE",
    },
    {
        "id": "eula",
        "title": "EULA",
        "title_de": "EULA (Nutzungsvertrag)",
        "filename": "docs/policies/EULA.md",
        "repo_rel": "docs/policies/EULA.md",
        "frozen_rel": "legal/policies/EULA.md",
    },
    {
        "id": "privacy",
        "title": "Privacy Policy",
        "title_de": "Datenschutz (DSGVO/CCPA)",
        "filename": "docs/policies/PRIVACY_POLICY.md",
        "repo_rel": "docs/policies/PRIVACY_POLICY.md",
        "frozen_rel": "legal/policies/PRIVACY_POLICY.md",
    },
    {
        "id": "ai_security",
        "title": "AI & Security",
        "title_de": "KI & Sicherheit",
        "filename": "docs/policies/AI_AND_SECURITY_POLICY.md",
        "repo_rel": "docs/policies/AI_AND_SECURITY_POLICY.md",
        "frozen_rel": "legal/policies/AI_AND_SECURITY_POLICY.md",
    },
    {
        "id": "nda",
        "title": "NDA & Contributor IP",
        "title_de": "NDA & Urheberrecht",
        "filename": "docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
        "repo_rel": "docs/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
        "frozen_rel": "legal/policies/NDA_AND_CONTRIBUTOR_POLICY.md",
    },
    {
        "id": "third_party",
        "title": "Third-Party Notices",
        "title_de": "Drittanbieter-Lizenzen",
        "filename": "THIRD_PARTY_NOTICES.md",
        "repo_rel": "THIRD_PARTY_NOTICES.md",
        "frozen_rel": "legal/THIRD_PARTY_NOTICES.md",
    },
)


def _load_legal_documents() -> list[dict[str, str]]:
    """Lädt Lizenz- und Richtliniendokumente aus dem Repo oder dem Frozen-PyInstaller-Bundle."""
    project_root = Path(__file__).resolve().parents[3]
    meipass = getattr(sys, "_MEIPASS", None)
    docs: list[dict[str, str]] = []
    for spec in _LEGAL_DOC_SPECS:
        candidates: list[Path] = []
        if getattr(sys, "frozen", False) and meipass:
            candidates.append(Path(meipass) / spec["frozen_rel"])
            candidates.append(Path(sys.executable).resolve().parent / spec["repo_rel"])
        candidates.append(project_root / spec["repo_rel"])
        candidates.append(Path.cwd() / spec["repo_rel"])

        content = ""
        for path in candidates:
            if path.is_file():
                try:
                    content = path.read_text(encoding="utf-8")
                    break
                except OSError:
                    continue
        docs.append(
            {
                "id": spec["id"],
                "title": spec["title"],
                "title_de": spec["title_de"],
                "filename": spec["filename"],
                "content": content or f"{spec['filename']} not found.",
            }
        )
    return docs


_STATIC_DIR = _resolve_static_dir()
_DEFAULT_EXPORT_DIR = _resolve_default_export_dir()
_ALLOWED_PROVIDERS = (
    "mock",
    "ollama",
    "groq",
    "freellm",
    "openrouter",
    "gemini",
    "deepseek",
    "mistral",
    "api",
)


# =============================================================================
# Lokalisierung (EN / DE) für Modi, Befehlsdokumentation & Beispiele
# =============================================================================

_MODES_I18N_EN: dict[str, dict[str, str]] = {
    "python": {
        "status_label": "Active (v0.1.2)",
        "description": "Fully implemented deterministic Python transpiler (Classes N and A–M).",
    },
    "javascript": {
        "status_label": "Active (v0.1.2 MVP)",
        "description": "Deterministic JavaScript transpiler (ES2022+, Classes N and A–M, Node.js-validated).",
    },
    "java": {
        "status_label": "Active (v0.1.2 MVP)",
        "description": "Deterministic Java transpiler (Java 17+, Classes N and A–M, javac-validated).",
    },
    "csharp": {
        "status_label": "Planned (not implemented)",
        "description": "Architecturally planned; not yet implemented.",
    },
    "cpp": {
        "status_label": "Planned (not implemented)",
        "description": "Architecturally planned; not yet implemented.",
    },
}

_DOCS_CLASSES_EN: dict[str, dict[str, tuple[str, str]]] = {
    "python": {
        "N": (
            "Names and Text",
            'Special class for identifier and text literals in the form N"...". N is exclusively for names and strings, never for numbers.',
        ),
        "A": (
            "Program Control & Runtime",
            "Control over program execution, context managers, scope declarations, and object metadata.",
        ),
        "B": (
            "Variables, Type Conversion & String Operations",
            "Variable assignments, compound arithmetic assignments, type conversions, and string methods.",
        ),
        "C": (
            "Conditions & Branching",
            "Conditional execution with if/elif/else blocks and conditional (ternary) expressions.",
        ),
        "D": (
            "Loops & Iteration",
            "for and while loops, loop control statements, and Python iteration helpers.",
        ),
        "E": (
            "Functions, Lambdas & Functional Helpers",
            "Function definitions, return values, generators, calls, keyword arguments, and map/filter.",
        ),
        "F": (
            "Input/Output & Formatting",
            "Standard output, user input, error output, and string/value formatting.",
        ),
        "G": (
            "Data Structures & Collections",
            "Lists, dictionaries, sets, tuples, indexing, slicing, list methods, and comprehensions.",
        ),
        "H": (
            "File & Directory Operations",
            "Reading, writing, appending, reading lines, and directory management via pathlib/open.",
        ),
        "I": (
            "Error Handling (Exceptions)",
            "Structured try/except/else/finally chains and raising exceptions with raise.",
        ),
        "J": (
            "Modules, Imports & Module Calls",
            "Importing modules and symbols as well as calling and accessing module members.",
        ),
        "K": (
            "Mathematics & Arithmetic",
            "Basic arithmetic, powers, rounding, math functions, and min/max/sum.",
        ),
        "L": (
            "Comparisons & Logic",
            "Comparison, logical, membership, and identity operators as well as all/any.",
        ),
        "M": (
            "Classes & Object-Oriented Programming (OOP)",
            "Class definitions, instantiation, attribute/method access, super(), and introspection.",
        ),
    },
    "javascript": {
        "N": (
            "Names and Text",
            'Special class for identifier and text literals in the form N"...". N is exclusively for names and strings, never for numbers. {expr} interpolation deterministically generates JS template literals (`...${expr}...`).',
        ),
        "A": (
            "General & Runtime",
            "Asynchronous delay, no-op placeholder, type checks (typeof), and JSON serialization/deserialization.",
        ),
        "B": (
            "Variables, Type Conversion & String Operations",
            "let/const bindings, compound assignments, type conversions, and ES2022 string methods.",
        ),
        "C": (
            "Conditions & Branching",
            "if / else if / else blocks and conditional ternary expression (cond ? t : f).",
        ),
        "D": (
            "Loops & Iteration",
            "for..of and while loops, compact array range expressions, and break/continue.",
        ),
        "E": (
            "Functions & Async/Await",
            "Function and method definitions, return, calls, arrow functions, and async/await.",
        ),
        "F": (
            "Input/Output (Console)",
            "Standard, error, and warning output via console.log, console.error, and console.warn.",
        ),
        "G": (
            "Arrays, Objects & Sets",
            "Array/object/set literals, index access, length, array transformations, and Object.keys/values.",
        ),
        "H": (
            "Files (Node.js fs)",
            "Synchronous reading, writing, and existence checks for files via node:fs.",
        ),
        "I": (
            "Error Handling (try/catch/finally/throw)",
            "Structured try/catch/finally chains and throwing Error instances with throw.",
        ),
        "J": (
            "ES Modules (import/export)",
            "Default imports, named imports, and named exports using the ES module standard.",
        ),
        "K": (
            "Mathematics & Arithmetic",
            "Basic arithmetic, modulo, power, and Math functions (abs, round, floor, ceil, sqrt, min, max).",
        ),
        "L": (
            "Logic & Comparisons",
            "Strict equality (=== / !==), ordering comparisons, and logical AND, OR, and NOT.",
        ),
        "M": (
            "Classes & Object-Oriented Programming",
            "ES2022 classes with optional auto-constructor, new instantiation, property/method access, and instanceof.",
        ),
    },
    "java": {
        "N": (
            "Names and Text",
            'Special class for identifier and text literals in the form N"...". N is exclusively for names and strings, never for numbers. {expr} interpolation deterministically generates Java string concatenation ("..." + (expr)).',
        ),
        "A": (
            "Packages, Imports & Runtime",
            "Package declarations, regular and static imports, placeholders, Thread.sleep, System.exit, assert, and type names.",
        ),
        "B": (
            "Variables, Constants, Assignments & Casts",
            "Local variables (var), constants (final var), explicit reassignments, compound operators (+=, -=, *=, /=, %=), type casts, and null fallback.",
        ),
        "C": (
            "Conditions & Branching",
            "if / else if / else blocks, ternary expressions, and Java 17 switch blocks with arrow cases (case ... -> { ... }).",
        ),
        "D": (
            "Loops & Iteration",
            "Counting for-range loops, for-each over collections, while, do-while, break, and continue.",
        ),
        "E": (
            "Methods, Calls & Lambdas",
            "Static methods (or class methods inside M1), return, direct/explicit calls, and 1- or 2-parameter lambdas.",
        ),
        "F": (
            "Input/Output (Console & Scanner)",
            "Output via System.out.println/print/printf, error output via System.err.println, and line input via Scanner.",
        ),
        "G": (
            "Collections & Streams (ArrayList, LinkedHashMap, LinkedHashSet)",
            "Mutable lists, maps, and sets, element access, sorting, and Stream transformations (map, filter).",
        ),
        "H": (
            "String Operations",
            "Java String methods: length, toUpperCase, toLowerCase, trim, split, join, replace, contains, startsWith, endsWith, substring, and format.",
        ),
        "I": (
            "Error Handling (try/catch/finally/throw)",
            "Structured try/catch/finally chains and throwing RuntimeException or typed exceptions with throw.",
        ),
        "J": (
            "Files & NIO.2 (java.nio.file.Files)",
            "Reading, writing, reading lines, existence checks, and deleting files via Files and Path.of.",
        ),
        "K": (
            "Mathematics (java.lang.Math)",
            "Standard Math functions (abs, round, floor, ceil, sqrt, pow, min, max, random) and Math.PI.",
        ),
        "L": (
            "Date/Time, UUID & Type Conversion",
            "java.time (LocalDate, LocalTime, LocalDateTime, Instant), UUID, String.valueOf, Integer.parseInt, Double.parseDouble, and Boolean.parseBoolean.",
        ),
        "M": (
            "Classes & Object-Oriented Programming",
            "Classes with auto-constructor and single inheritance (extends), new instantiation, field/super access, instanceof, and field assignment.",
        ),
    },
}

_DOCS_ERROR_EN: dict[str, str] = {
    "Benötigt mindestens eine nachfolgende I2- oder I3-Klausel (VAL006).": "Requires at least one following I2 or I3 clause (VAL006).",
    "Darf nicht als eigenständiges Statement stehen (VAL002).": "Cannot be used as a standalone statement (VAL002).",
    "Darf nicht in Ausdrucksposition verwendet werden (VAL002).": "Cannot be used in expression position (VAL002).",
    "Darf nur als direktes Argument in Aufrufbefehlen (E3, J5, M2, M5, M6, F1, F3) stehen (VAL008).": "Only allowed as a direct argument inside call commands (E3, J5, M2, M5, M6, F1, F3) (VAL008).",
    "Darf nur innerhalb von D1, D2 verwendet werden (VAL007).": "Only allowed inside D1 or D2 loops (VAL007).",
    "Darf nur innerhalb von E1 verwendet werden (VAL007).": "Only allowed inside E1 function definitions (VAL007).",
    "Darf nur unmittelbar nach C1, C2 stehen (VAL006).": "Only allowed immediately after C1 or C2 (VAL006).",
    "Darf nur unmittelbar nach I1, I2 stehen (VAL006).": "Only allowed immediately after I1 or I2 (VAL006).",
    "Darf nur unmittelbar nach I1, I2, I4 stehen (VAL006).": "Only allowed immediately after I1, I2, or I4 (VAL006).",
    "Darf nur unmittelbar nach I2 stehen (VAL006).": "Only allowed immediately after I2 (VAL006).",
    "Doppelte Parameternamen sind unzulässig (VAL004).": "Duplicate parameter names are not allowed (VAL004).",
    "Erfordert eine gerade Anzahl von Schlüssel-Wert-Argumenten (VAL003).": "Requires an even number of key-value arguments (VAL003).",
    "Erfordert zwingend einen Code-Block { ... } (VAL005).": "Requires a { ... } code block (VAL005).",
    "Erlaubt keinen Code-Block { ... } (VAL005).": "Does not allow a { ... } code block (VAL005).",
    'N"..." als Divisor wird abgelehnt (VAL004).': 'N"..." as a divisor is rejected (VAL004).',
    'N"..." als Exit-Code wird abgelehnt (VAL004).': 'N"..." as an exit code is rejected (VAL004).',
    'N"..." als Index-Argument wird abgelehnt (VAL004).': 'N"..." as an index argument is rejected (VAL004).',
    'N"..." als Millisekunden-Argument wird abgelehnt (VAL004).': 'N"..." as a millisecond argument is rejected (VAL004).',
    'N"..." als Sekundenwert wird abgelehnt (VAL004).': 'N"..." as a seconds value is rejected (VAL004).',
    'N"..." als Startindex wird abgelehnt (VAL004).': 'N"..." as a start index is rejected (VAL004).',
    'N"..." als Zahlenargument wird abgelehnt (VAL004).': 'N"..." as a numeric argument is rejected (VAL004).',
    "Positionsargumente nach E6 sind im selben Aufruf nicht erlaubt (VAL008).": "Positional arguments after E6 are not allowed in the same call (VAL008).",
    "Ungerade Anzahl an Schlüssel-/Wert-Argumenten wird abgelehnt (VAL007).": "Odd number of key/value arguments is rejected (VAL007).",
}

_CMD_DESC_EN_BY_NAME: dict[str, str] = {
    "abs": "Returns the absolute value of a number.",
    "add": "Adds two or more numbers (a + b + ...).",
    "add_assign": "Adds a value to a variable or attribute in place (+=).",
    "all": "Returns True if all elements of an iterable are truthy.",
    "and": "Logical AND across two or more expressions.",
    "any": "Returns True if at least one element of an iterable is truthy.",
    "arr_filter": "Filters array elements using a predicate function (Array.prototype.filter).",
    "arr_join": "Joins array elements into a string with a separator (Array.prototype.join).",
    "arr_map": "Transforms each array element with a callback function (Array.prototype.map).",
    "arr_pop": "Removes and returns the last element of an array (Array.prototype.pop).",
    "arr_push": "Appends one or more elements to the end of an array (Array.prototype.push).",
    "array": "Creates an array literal ([...]).",
    "arrow": "Creates an ES2022 arrow function expression ((params) => expr).",
    "assert": "Checks a condition and raises an AssertionError if false.",
    "assign": "Assigns a value to a variable or target attribute (=).",
    "async_function": "Defines an asynchronous function (async function).",
    "attr_get": "Reads a named attribute from an object (obj.attr).",
    "attr_set": "Sets a named attribute on an object (obj.attr = val).",
    "await": "Awaits a Promise inside an async function (await expr).",
    "bi_lambda": "Creates a two-parameter Java lambda expression ((p1, p2) -> body).",
    "break": "Exits the innermost enclosing loop immediately (break).",
    "call": "Calls a function or callable with positional arguments.",
    "call_method": "Calls a method on an object (obj.method(...)).",
    "case": "Defines a Java 17 arrow case branch inside a switch block.",
    "cast": "Performs an explicit Java type cast ((Type) expr).",
    "catch": "Catches an exception thrown in the preceding try block.",
    "ceil": "Rounds a number up to the nearest integer (ceil).",
    "class": "Defines an ES2022 class with optional auto-constructor fields.",
    "class_def": "Defines a class with optional inheritance or auto-constructor fields.",
    "class_name": "Returns the runtime simple class name of a Java object.",
    "console_error": "Writes values to standard error via console.error.",
    "console_log": "Writes one or more values to standard output via console.log.",
    "console_warn": "Writes warning values via console.warn.",
    "const_assign": "Declares an immutable constant with const.",
    "const_decl": "Declares an immutable local constant with final var.",
    "contains": "Checks whether a collection contains a given element.",
    "continue": "Skips to the next iteration of the enclosing loop (continue).",
    "date_now": "Returns the current local date (LocalDate.now()).",
    "datetime_now": "Returns the current local date and time (LocalDateTime.now()).",
    "def": "Defines a function or method (auto-injects self inside M1 classes).",
    "default_case": "Defines the default branch inside a Java switch block.",
    "del": "Deletes a variable, attribute, or indexed element (del).",
    "delete_file": "Deletes a file if it exists via Files.deleteIfExists.",
    "dict_get": "Reads a dictionary value by key with an optional default.",
    "dict_items": "Returns a view of (key, value) pairs from a dictionary.",
    "dict_keys": "Returns a view of all keys in a dictionary.",
    "dict_literal": "Creates a dictionary literal from key-value pairs ({k: v, ...}).",
    "dict_values": "Returns a view of all values in a dictionary.",
    "dir_list": "Lists all entry names inside a directory via Path.iterdir().",
    "dir_mkdir": "Creates a directory (including parent directories if needed).",
    "div": "Divides two numbers (a / b).",
    "div_assign": "Divides a variable or attribute in place (/=).",
    "do_while": "Executes a block at least once and repeats while condition holds (do ... while).",
    "elif": "Alternative conditional branch following C1 or C2 (elif).",
    "else": "Fallback branch executed when preceding conditions are false (else).",
    "else_if": "Alternative conditional branch following C1 or C2 (else if).",
    "enumerate": "Iterates over an iterable yielding (index, value) pairs.",
    "eq": "Checks equality between two expressions (== / ===).",
    "err_println": "Writes a line to standard error via System.err.println.",
    "except": "Catches a matching exception in a try/except chain.",
    "exit": "Terminates the program with an optional exit status code.",
    "export_named": "Exports named bindings from an ES module (export { ... }).",
    "field_or_super": "Reads an object field or accesses a superclass member via super.",
    "file_append": "Appends UTF-8 text to a file.",
    "file_exists": "Checks whether a file or path exists on disk.",
    "file_read": "Reads the full UTF-8 text content of a file.",
    "file_readlines": "Reads all lines of a UTF-8 file into a list of strings.",
    "file_write": "Writes UTF-8 text to a file (creating or overwriting it).",
    "filter_list": "Filters an iterable with a predicate and returns a list.",
    "finally": "Defines a cleanup block that always runs after try/except/catch.",
    "floor": "Rounds a number down to the nearest integer (floor).",
    "floordiv": "Performs integer floor division (a // b).",
    "for": "Iterates over every element of an iterable (for var in iterable).",
    "for_each": "Iterates over every element of a Java collection (for (var x : col)).",
    "for_of": "Iterates over every element of an iterable (for (const x of iter)).",
    "for_range": "Counting for loop from start (inclusive) to end (exclusive) with optional step.",
    "format_val": "Formats a single value with a Python format specification.",
    "from_import": "Imports one or more symbols from a module (from mod import ...).",
    "from_import_as": "Imports a symbol from a module under an alias (from mod import sym as alias).",
    "function": "Defines a JavaScript function or class method.",
    "ge": "Checks whether left is greater than or equal to right (>=).",
    "get": "Retrieves an element by index or key from a collection (.get()).",
    "get_attr": "Reads a property from a JavaScript object (obj.attr).",
    "getattr": "Dynamically reads an attribute by name with an optional default.",
    "global": "Declares a variable as referencing module-global scope (global).",
    "gt": "Checks whether left is strictly greater than right (>).",
    "hasattr": "Checks dynamically whether an object has a named attribute.",
    "id": "Returns the unique runtime identity integer of a Python object.",
    "if": "Executes a code block when the condition evaluates to true (if).",
    "import": "Imports a module or Java class/package.",
    "import_as": "Imports a Python module under a local alias (import mod as alias).",
    "import_default": "Imports the default export from an ES module.",
    "import_named": "Imports named symbols from an ES module.",
    "import_static": "Imports a static Java member (import static ...;).",
    "in": "Checks membership (item in container).",
    "index_get": "Reads an element by index or key (col[idx]).",
    "index_set": "Writes an element by index or key (col[idx] = val).",
    "input": "Reads a line of text from standard input with an optional prompt.",
    "input_line": "Reads a line of text from standard input using java.util.Scanner.",
    "instanceof": "Checks whether an object is an instance of a given class (instanceof).",
    "instant_now": "Returns the current UTC timestamp (Instant.now()).",
    "instantiate": "Creates a new instance of a class.",
    "is": "Checks object identity (a is b).",
    "is_not": "Checks negated object identity (a is not b).",
    "isinstance": "Checks whether an object is an instance of a class.",
    "json_parse": "Parses a JSON string into a JavaScript value (JSON.parse).",
    "json_stringify": "Serializes a JavaScript value deterministically to JSON (JSON.stringify).",
    "kwarg": "Passes a named keyword argument (name=value) inside a function call.",
    "lambda": "Creates an anonymous single-expression lambda function.",
    "le": "Checks whether left is less than or equal to right (<=).",
    "len": "Returns the number of elements in a collection or string (len).",
    "length": "Returns the length of an array or string (.length).",
    "let_assign": "Declares a mutable variable with let or reassigns an existing target.",
    "list": "Creates a mutable Java ArrayList initialized with optional elements.",
    "list_append": "Appends a single element to the end of a list (.append).",
    "list_comp": "Creates a list via a Python list comprehension ([body for var in it]).",
    "list_extend": "Appends all elements of an iterable to a list (.extend).",
    "list_literal": "Creates a Python list literal ([...]).",
    "list_pop": "Removes and returns an element from a list by optional index (.pop).",
    "list_remove": "Removes the first matching element from a list (.remove).",
    "lt": "Checks whether left is strictly less than right (<).",
    "map": "Creates a mutable Java LinkedHashMap from key-value pairs.",
    "map_keys": "Returns a list of all keys in a Java Map.",
    "map_list": "Applies a function to every element of an iterable and returns a list.",
    "map_put": "Inserts or updates a key-value entry in a Java Map (.put).",
    "map_values": "Returns a list of all values in a Java Map.",
    "math_abs": "Returns the absolute value via Math.abs.",
    "math_ceil": "Rounds up to the nearest integer via Math.ceil.",
    "math_floor": "Rounds down to the nearest integer via Math.floor.",
    "math_max": "Returns the greater of two numbers via Math.max.",
    "math_min": "Returns the smaller of two numbers via Math.min.",
    "math_pi": "Returns the mathematical constant pi (Math.PI).",
    "math_pow": "Raises base to an exponent via Math.pow.",
    "math_random": "Returns a pseudo-random double in [0.0, 1.0) via Math.random.",
    "math_round": "Rounds a number to the nearest integer via Math.round.",
    "math_sqrt": "Returns the square root of a number via Math.sqrt.",
    "max": "Returns the maximum of values or an iterable.",
    "method": "Defines a static Java method or instance method inside an M1 class.",
    "method_call": "Calls a named method on an object with optional arguments.",
    "min": "Returns the minimum of values or an iterable.",
    "mod": "Computes the remainder of division (a % b).",
    "mod_assign": "Updates a variable in place with modulo remainder (%=).",
    "module_attr": "Reads a named attribute from an imported module (mod.attr).",
    "module_call": "Calls a function on an imported module (mod.func(...)).",
    "mul": "Multiplies two or more numbers (a * b * ...).",
    "mul_assign": "Multiplies a variable or attribute in place (*=).",
    "ne": "Checks inequality between two expressions (!= / !==).",
    "neg": "Negates a numeric value (-val).",
    "new_instance": "Creates a new class instance using new Cls(...).",
    "nonlocal": "Binds a variable to the nearest enclosing function scope (nonlocal).",
    "not": "Logical negation (not a / !a).",
    "not_in": "Checks non-membership (item not in container).",
    "nullish": "Returns the value if non-null, otherwise a fallback (Objects.requireNonNullElse).",
    "object": "Creates a JavaScript object literal from key-value pairs ({ k: v }).",
    "object_keys": "Returns an array of an object's own keys (Object.keys).",
    "object_values": "Returns an array of an object's own values (Object.values).",
    "or": "Logical OR across two or more expressions.",
    "package": "Declares the Java package at the top of the file (package ...;).",
    "parse_bool": "Parses a string into a Java boolean (Boolean.parseBoolean).",
    "parse_double": "Parses a string into a Java double (Double.parseDouble).",
    "parse_int": "Parses a string into a Java int (Integer.parseInt).",
    "pass": "No-op placeholder statement.",
    "path_exists": "Checks whether a file or directory path exists via Path.exists().",
    "pow": "Raises a base number to an exponent (base ** exp).",
    "print": "Prints one or more values to standard output.",
    "printf": "Prints formatted text via System.out.printf.",
    "println": "Prints values followed by a newline via System.out.println.",
    "raise": "Raises a new exception or re-raises the active exception (raise).",
    "range": "Generates a numeric range sequence from start to stop with optional step.",
    "read_file": "Reads the full UTF-8 text content of a file.",
    "read_lines": "Reads all lines of a UTF-8 file into a List<String>.",
    "remove": "Removes an element or key from a Java collection (.remove).",
    "repr": "Returns the canonical developer representation string (repr).",
    "return": "Returns a value from the enclosing function or method (return).",
    "reversed": "Returns a reverse iterator over a sequence (reversed).",
    "round": "Rounds a number to the nearest integer or given decimal places.",
    "set": "Creates a Set collection initialized with optional unique elements.",
    "set_attr": "Sets a property on a JavaScript object (obj.attr = val).",
    "set_field": "Sets a field on a Java object (obj.field = val).",
    "set_literal": "Creates a Python set literal (set() or {items}).",
    "setattr": "Dynamically sets a named attribute on an object (setattr).",
    "size": "Returns the number of elements in a Java collection (.size()).",
    "sleep": "Pauses program execution for the given duration in seconds.",
    "sleep_ms": "Pauses execution for the given duration in milliseconds.",
    "slice": "Extracts a subsequence using start:stop[:step] slicing.",
    "sort": "Sorts a Java list in place via Collections.sort.",
    "sorted": "Returns a new sorted list from an iterable.",
    "sqrt": "Computes the square root of a number.",
    "stderr_write": "Writes a line of text to standard error (sys.stderr.write).",
    "str_contains": "Checks whether a string contains a substring (.contains).",
    "str_ends_with": "Checks whether a string ends with a given suffix (.endsWith).",
    "str_endswith": "Checks whether a string ends with a given suffix (.endswith).",
    "str_find": "Returns the lowest index of a substring, or -1 if not found (.find).",
    "str_format": "Formats a template string with argument values.",
    "str_join": "Joins an iterable of strings with a separator.",
    "str_length": "Returns the character length of a Java String (.length()).",
    "str_lower": "Converts a string to lowercase.",
    "str_replace": "Replaces occurrences of a substring with a replacement.",
    "str_replace_all": "Replaces all occurrences of a substring via String.prototype.replaceAll.",
    "str_split": "Splits a string into a list/array using a delimiter.",
    "str_starts_with": "Checks whether a string starts with a given prefix (.startsWith).",
    "str_startswith": "Checks whether a string starts with a given prefix (.startswith).",
    "str_strip": "Removes leading and trailing whitespace or specified characters (.strip).",
    "str_substring": "Extracts a substring between start (inclusive) and end (exclusive).",
    "str_trim": "Removes leading and trailing whitespace (.trim).",
    "str_upper": "Converts a string to uppercase.",
    "stream_filter": "Filters a Java collection using a Stream predicate (.stream().filter(...).toList()).",
    "stream_map": "Transforms a Java collection using a Stream mapper (.stream().map(...).toList()).",
    "sub": "Subtracts the second number from the first (a - b).",
    "sub_assign": "Subtracts a value from a variable or attribute in place (-=).",
    "sum": "Computes the sum of all elements in a numeric iterable.",
    "super_call": "Calls a superclass method via super().",
    "switch": "Evaluates a Java 17 switch block over an expression.",
    "ternary": "Evaluates a conditional ternary expression returning one of two values.",
    "throw": "Throws a RuntimeException (or typed exception) with a message.",
    "throw_error": "Throws a new JavaScript Error with the given message.",
    "time_now": "Returns the current local time (LocalTime.now()).",
    "to_bool": "Converts a value to a Python boolean (bool).",
    "to_boolean": "Converts a value to a JavaScript boolean (Boolean).",
    "to_float": "Converts a value to a floating-point number (float).",
    "to_int": "Converts a value to an integer (int).",
    "to_number": "Converts a value to a JavaScript number (Number).",
    "to_str": "Converts a value to a Python string (str).",
    "to_string": "Converts a value to a string representation.",
    "try": "Starts a try block for structured exception handling.",
    "try_else": "Runs when the preceding try block completed without raising an exception (else).",
    "tuple_literal": "Creates an immutable Python tuple literal.",
    "type": "Returns the runtime type object of a Python value (type).",
    "typed_var": "Declares a local Java variable with an explicit type.",
    "typeof": "Returns the JavaScript type name of a value as a string (typeof).",
    "uuid_random": "Generates a random UUID v4 string (UUID.randomUUID().toString()).",
    "var_decl": "Declares a local Java variable with type inference (var).",
    "while": "Repeats a block as long as the condition evaluates to true (while).",
    "with": "Opens a Python context manager block with optional alias (with ... as ...).",
    "write_file": "Writes UTF-8 text content to a file.",
    "yield": "Yields a value from a Python generator function (yield).",
    "zip": "Combines multiple iterables element-wise into tuples (zip).",
}

_CMD_DESC_EN_OVERRIDES: dict[tuple[str, str], str] = {
    ("java", "G4"): "Adds an element to a Java List or Set (.add).",
    ("java", "G6"): "Updates an element at the specified index in a Java List (.set).",
    ("java", "F2"): "Prints a value without a trailing newline via System.out.print.",
}

_PARAM_DESC_EN_BY_NAME: dict[str, str] = {
    "Cls": "Class name.",
    "Name": "Class or symbol name.",
    "a": "First operand or expression.",
    "alias": "Local alias identifier.",
    "arg1": "First argument (value, type, or target).",
    "arg2": "Optional second identifier argument.",
    "args": "Positional arguments.",
    "arr": "Target array expression.",
    "attr": "Attribute or property name.",
    "b": "Second operand or expression.",
    "base": "Base number.",
    "base_or_fields": "Optional base class or auto-constructor field names.",
    "bases": "Optional base class names.",
    "bases_or_fields": "Optional base class or auto-constructor field names.",
    "body": "Body expression evaluated per element.",
    "chars": "Optional characters to strip.",
    "cls": "Class name.",
    "code": "Exit status code (integer).",
    "col": "Target collection or sequence.",
    "cond": "Boolean condition expression.",
    "cont": "Container expression.",
    "content": "Text content to write.",
    "ctx": "Context manager expression.",
    "d": "Target dictionary.",
    "default": "Optional default fallback value.",
    "digits": "Optional number of decimal digits.",
    "enc": "Optional character encoding (default UTF-8).",
    "end": "Exclusive end index or upper bound.",
    "err": "Caught exception variable name.",
    "exc_type": "Exception class name.",
    "exp": "Exponent number.",
    "expr": "Expression to evaluate.",
    "f": "Expression returned when condition is false.",
    "fallback": "Fallback value used when null.",
    "field": "Field name.",
    "fmt": "Format string template.",
    "fn": "Callable function or lambda.",
    "func": "Function name.",
    "i1": "First iterable.",
    "i2": "Second iterable.",
    "idx": "Element index or key.",
    "if_f": "Expression returned when condition is false.",
    "if_t": "Expression returned when condition is true.",
    "it": "Iterable expression.",
    "item": "Element value.",
    "items": "Collection elements.",
    "iter": "Iterable expression.",
    "iterable": "Iterable expression.",
    "key": "Lookup key or index.",
    "kv": "Alternating key and value expressions.",
    "kv_pairs": "Alternating key and value expressions.",
    "list": "Target list.",
    "lst": "Target list.",
    "map": "Target map.",
    "member": "Member or field name.",
    "method": "Method name.",
    "mod": "Module path or name.",
    "module": "Module name.",
    "more": "Additional operands or values.",
    "ms": "Duration in milliseconds (direct number).",
    "msg": "Message expression.",
    "name": "Identifier or symbol name.",
    "new": "Replacement substring.",
    "obj": "Target object expression.",
    "old": "Substring to replace.",
    "p1": "First lambda parameter name.",
    "p2": "Second lambda parameter name.",
    "param": "Lambda parameter name.",
    "params": "Parameter names.",
    "path": "File or directory path expression.",
    "pre": "Prefix string.",
    "pred": "Predicate function returning a boolean.",
    "prefix": "Prefix string.",
    "prompt": "Optional prompt text.",
    "rev": "Optional reverse sort flag (True/False).",
    "s": "Input string expression.",
    "seconds": "Duration in seconds (direct number).",
    "sep": "Delimiter string.",
    "spec": "Format specification string.",
    "start": "Start index or lower bound.",
    "step": "Optional step size.",
    "stop": "Exclusive stop index or upper bound.",
    "sub": "Substring to search for.",
    "suf": "Suffix string.",
    "suffix": "Suffix string.",
    "sym": "Symbol name to import.",
    "symbol": "Symbol name to import.",
    "t": "Expression returned when condition is true.",
    "target": "Target variable, field, or symbol.",
    "text": "Input text or JSON string.",
    "tmpl": "Format template string.",
    "type": "Explicit Java type name.",
    "val": "Value expression.",
    "vals": "Values to output or process.",
    "var": "Loop or target variable name.",
    "x": "Numeric input expression.",
}


def _localize_modes(lang: str) -> list[dict[str, Any]]:
    """Liefert SUPPORTED_MODES lokalisiert für 'en' oder 'de'."""
    norm_lang = _normalize_lang(lang, default="en")
    result: list[dict[str, Any]] = []
    for mode in SUPPORTED_MODES:
        item = mode.to_dict()
        if norm_lang == "en" and mode.id in _MODES_I18N_EN:
            item["status_label"] = _MODES_I18N_EN[mode.id]["status_label"]
            item["description"] = _MODES_I18N_EN[mode.id]["description"]
        result.append(item)
    return result


def _localize_docs_payload(payload: dict[str, Any], mode: str, lang: str) -> dict[str, Any]:
    """Übersetzt Klassen, Befehlsbeschreibungen, Parameter und Fehlerhinweise sauber ins Englische."""
    norm_lang = _normalize_lang(lang, default="en")
    if norm_lang == "de":
        return payload

    localized = dict(payload)

    # 1. Klassenbeschreibungen (N, A-M)
    class_map = _DOCS_CLASSES_EN.get(mode, _DOCS_CLASSES_EN["python"])
    if isinstance(localized.get("classes"), dict):
        new_classes: dict[str, Any] = {}
        for cls_id, meta in localized["classes"].items():
            entry = dict(meta)
            if cls_id in class_map:
                entry["title"], entry["description"] = class_map[cls_id]
            new_classes[cls_id] = entry
        localized["classes"] = new_classes

    # 2. Syntax-Regeln
    if isinstance(localized.get("syntax_rules"), dict):
        rules = dict(localized["syntax_rules"])
        if mode == "javascript":
            rules["target"] = "ES2022+ JavaScript (Node.js / Browser)"
            rules["name_and_text_literal"] = 'N"..." / n"..." (names and text only, never numbers; {expr} -> template literal `...${expr}...`)'
        elif mode == "java":
            rules["target"] = "Java 17 / Java 21 (standard language features, no preview flags)"
            rules["name_and_text_literal"] = 'N"..." / n"..." (names and text only, never numbers; {expr} -> "..." + (expr))'
        else:
            rules["name_and_text_literal"] = 'N"..." / n"..." (names and text only, never numbers; supports {expr} interpolation)'
        if "direct_identifiers" in rules:
            rules["direct_identifiers"] = 'Identifiers can be passed directly (e.g. B1(x, 10), M1(Account, ...)) or as N"..."'
        if "dot_notation_and_calls" in rules:
            rules["dot_notation_and_calls"] = "obj.attr, fn(args), obj.method(args) (also valid as statements)"
        if "class_shorthands" in rules:
            rules["class_shorthands"] = "M1(Name, field1, field2){...} generates auto __init__; E1 inside M1 auto-injects self"
        if "forbidden" in rules:
            rules["forbidden"] = [
                'N(123) or N"123" in numeric parameters',
                "Zero-indexed commands (e.g. A0, B0)",
                "Raw string literals without the N prefix",
            ]
        localized["syntax_rules"] = rules

    # 3. Befehle, Parameter und Fehlerbedingungen
    new_cmds: list[dict[str, Any]] = []
    for raw_cmd in localized.get("commands", []):
        cmd = dict(raw_cmd)
        cmd_id = str(cmd.get("id", ""))
        cmd_name = str(cmd.get("name", ""))
        en_desc = _CMD_DESC_EN_OVERRIDES.get((mode, cmd_id)) or _CMD_DESC_EN_BY_NAME.get(cmd_name)
        if en_desc:
            cmd["description"] = en_desc
            if "summary" in cmd:
                cmd["summary"] = en_desc

        if isinstance(cmd.get("params"), list):
            new_params: list[dict[str, Any]] = []
            for raw_p in cmd["params"]:
                p = dict(raw_p)
                pname = str(p.get("name", ""))
                ptype = str(p.get("param_type", "expr"))
                if pname == "name" and ptype == "package_name":
                    p["description"] = "Dotted Java package name, e.g. com.example."
                elif pname == "target" and ptype == "package_name":
                    p["description"] = "Fully qualified Java class, package, or static member."
                elif pname in _PARAM_DESC_EN_BY_NAME:
                    p["description"] = _PARAM_DESC_EN_BY_NAME[pname]
                else:
                    p["description"] = f"Parameter {pname} ({ptype})."
                new_params.append(p)
            cmd["params"] = new_params

        if isinstance(cmd.get("error_conditions"), list):
            cmd["error_conditions"] = [
                _DOCS_ERROR_EN.get(str(err), str(err)) for err in cmd["error_conditions"]
            ]

        new_cmds.append(cmd)

    localized["commands"] = new_cmds
    return localized


# =============================================================================
# Beispielprogramme (alle deterministisch validiert — zweisprachig EN & DE)
# =============================================================================

STUDIO_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "hallo_welt",
        "title": "Hallo Welt (Ultra-Kompakt)",
        "title_en": "Hello World (Ultra-Compact)",
        "category": "Einstieg",
        "category_en": "Getting Started",
        "description": "Direkte Zuweisung, 1-Buchstaben-Kürzel (F, D), Range 1..4 und {expr}-Interpolation — kürzer als Python!",
        "description_en": "Direct assignment, 1-letter shorthands (F, D), 1..4 range, and {expr} interpolation — shorter than Python!",
        "source": (
            "# Ultra-kompaktes Begrüßungsprogramm (kürzer als Python)\n"
            'name=N"Qodely Studio"\n'
            'F N"Hallo, {name}!"\n'
            'D i,1..4{F N"Schritt {i}"}\n'
        ),
        "source_en": (
            "# Ultra-compact greeting (shorter than Python)\n"
            'name=N"Qodely Studio"\n'
            'F N"Hello, {name}!"\n'
            'D i,1..4{F N"Step {i}"}\n'
        ),
    },
    {
        "id": "addition_bedingungen",
        "title": "Addition & Bedingungen",
        "title_en": "Addition & Conditions",
        "category": "Grundlagen",
        "category_en": "Basics",
        "description": "Direkte Zuweisungen, if/elif/else-Kürzel (C/Q/O) und Ternär-Operator (? :) — ~24% kürzer als Python!",
        "description_en": "Direct assignments, if/elif/else shorthands (C/Q/O), and ternary operator (? :) — ~24% shorter than Python!",
        "source": (
            "# Variablen, Arithmetik, C/Q/O-Verzweigung & Ternär\n"
            "a=14;b=28;s=a+b\n"
            'F N"{a} + {b} = {s}"\n'
            'C s>50{F N"Größer als 50"}Q s==42{F N"Exakt 42!"}O{F N"Kleiner als 50"}\n'
            'st=s>=0?N"positiv":N"negativ"\n'
            'F N"Status: {st}"\n'
        ),
        "source_en": (
            "# Variables, arithmetic, C/Q/O branching & ternary\n"
            "a=14;b=28;s=a+b\n"
            'F N"{a} + {b} = {s}"\n'
            'C s>50{F N"Greater than 50"}Q s==42{F N"Exact 42!"}O{F N"Less than 50"}\n'
            'st=s>=0?N"positive":N"negative"\n'
            'F N"Status: {st}"\n'
        ),
    },
    {
        "id": "schleifen_listen",
        "title": "Schleifen & Listen",
        "title_en": "Loops & Lists",
        "category": "Datenstrukturen",
        "category_en": "Data Structures",
        "description": "Listen-Literal [...], Range 1..6, List Comprehension (G18), Slicing und for-Kürzel D.",
        "description_en": "List literal [...], 1..6 range, list comprehension (G18), slicing, and for shorthand D.",
        "source": (
            "# Listen-Literal, Slicing, Comprehension & Range\n"
            "xs=[4,1,9,2,7];xs.append(5)\n"
            'F N"Sortiert:",G13(xs)\n'
            "q=G18(x,1..6,x*x)\n"
            'F N"Quadrate 1..5: {q} | Top 3: {q[:3]} | Summe: {K16(q)}"\n'
            'D i,1..4{F N"Schritt {i}"}\n'
        ),
        "source_en": (
            "# List literal, slicing, comprehension & range\n"
            "xs=[4,1,9,2,7];xs.append(5)\n"
            'F N"Sorted:",G13(xs)\n'
            "q=G18(x,1..6,x*x)\n"
            'F N"Squares 1..5: {q} | Top 3: {q[:3]} | Sum: {K16(q)}"\n'
            'D i,1..4{F N"Step {i}"}\n'
        ),
    },
    {
        "id": "funktionen_mathe",
        "title": "Funktionen & Mathematik",
        "title_en": "Functions & Math",
        "category": "Funktionen",
        "category_en": "Functions",
        "description": "Arrow-Funktion (E name,a,b=>expr), Auto-Import math (K11) und Runden (K10) — ~27% kürzer als Python!",
        "description_en": "Arrow function (E name,a,b=>expr), automatic math import (K11), and rounding (K10) — ~27% shorter than Python!",
        "source": (
            "# Arrow-Funktion mit automatischem math-Import\n"
            "E hyp,a,b=>K10(K11(a**2+b**2),2)\n"
            'F N"Hypotenuse (3, 4) = {hyp(3,4)}"\n'
            'F N"Hypotenuse (5, 12) = {hyp(5,12)}"\n'
        ),
        "source_en": (
            "# Arrow function with automatic math import\n"
            "E hyp,a,b=>K10(K11(a**2+b**2),2)\n"
            'F N"Hypotenuse (3, 4) = {hyp(3,4)}"\n'
            'F N"Hypotenuse (5, 12) = {hyp(5,12)}"\n'
        ),
    },
    {
        "id": "klassen_fehlerbehandlung",
        "title": "Klassen & Fehlerbehandlung (Ultra-Kompakt)",
        "title_en": "Classes & Error Handling (Ultra-Compact)",
        "category": "OOP & Exceptions",
        "category_en": "OOP & Exceptions",
        "description": "1-Buchstaben-Kürzel (M, E, C, R, I, F), Auto-Konstruktor, Auto-self und -= — ~32% kürzer als Python!",
        "description_en": "1-letter shorthands (M, E, C, R, I, F), auto-constructor, auto-self, and -= — ~32% shorter than Python!",
        "source": (
            "# OOP + try/except/finally (~32% kürzer als Python!)\n"
            "M Konto,inhaber,stand{\n"
            "  E abheben,betrag{\n"
            '    C betrag>self.stand{I5 ValueError,N"Guthaben reicht nicht aus"}\n'
            "    self.stand-=betrag;R self.stand\n"
            "  }\n"
            "}\n"
            'k=Konto(N"Ada",100)\n'
            'F N"Neuer Stand: {k.abheben(35)} EUR"\n'
            'I{k.abheben(200)}I2 ValueError,e{F N"Abgefangen:",e}I3{F N"Endstand für {k.inhaber}: {k.stand} EUR"}\n'
        ),
        "source_en": (
            "# OOP + try/except/finally (~32% shorter than Python!)\n"
            "M Account,owner,balance{\n"
            "  E withdraw,amount{\n"
            '    C amount>self.balance{I5 ValueError,N"Insufficient funds"}\n'
            "    self.balance-=amount;R self.balance\n"
            "  }\n"
            "}\n"
            'a=Account(N"Ada",100)\n'
            'F N"New balance: {a.withdraw(35)} EUR"\n'
            'I{a.withdraw(200)}I2 ValueError,e{F N"Caught:",e}I3{F N"Final balance for {a.owner}: {a.balance} EUR"}\n'
        ),
    },
)

STUDIO_JS_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "js_hallo_welt",
        "title": "Hallo Welt (Ultra-Kompakt JS)",
        "title_en": "Hello World (Ultra-Compact JS)",
        "category": "Einstieg",
        "category_en": "Getting Started",
        "description": "Direkte Zuweisung, 1-Buchstaben-Kürzel (F, D), Range 1..4 und ES2022 Template Literals — ~52% kürzer als JS!",
        "description_en": "Direct assignment, 1-letter shorthands (F, D), 1..4 range, and ES2022 template literals — ~53% shorter than JS!",
        "source": (
            "# Ultra-kompakte ES2022-Begrüßung\n"
            'name=N"Qodely Studio"\n'
            'F N"Hallo, {name}!"\n'
            'D i,1..4{F N"Schritt {i}"}\n'
        ),
        "source_en": (
            "# Ultra-compact ES2022 greeting\n"
            'name=N"Qodely Studio"\n'
            'F N"Hello, {name}!"\n'
            'D i,1..4{F N"Step {i}"}\n'
        ),
    },
    {
        "id": "js_konto_oop",
        "title": "Konto-Klasse & Fehlerbehandlung (JS)",
        "title_en": "Account Class & Error Handling (JS)",
        "category": "OOP & Exceptions",
        "category_en": "OOP & Exceptions",
        "description": "Ultra-kompakte ES2022-Klasse (M/E/C/R), Auto-constructor, -= und try/catch/finally (I/I2/I3) — ~35% kürzer als JS!",
        "description_en": "Ultra-compact ES2022 class (M/E/C/R), auto-constructor, -=, and try/catch/finally (I/I2/I3) — ~35% shorter than JS!",
        "source": (
            "# ES2022-Klasse + try/catch/finally (ultra-kompakt)\n"
            "M Konto,inhaber,stand{\n"
            "  E abheben,betrag{\n"
            '    C betrag>this.stand{I4(N"Guthaben reicht nicht aus")}\n'
            "    this.stand-=betrag;R this.stand\n"
            "  }\n"
            "}\n"
            'k=M2(Konto,N"Ada",100)\n'
            'F N"Neuer Stand: {k.abheben(35)} EUR"\n'
            'I{k.abheben(200)}I2(err){F N"Abgefangen:",err.message}I3{F N"Endstand für {k.inhaber}: {k.stand} EUR"}\n'
        ),
        "source_en": (
            "# ES2022 class + try/catch/finally (ultra-compact)\n"
            "M Account,owner,balance{\n"
            "  E withdraw,amount{\n"
            '    C amount>this.balance{I4(N"Insufficient funds")}\n'
            "    this.balance-=amount;R this.balance\n"
            "  }\n"
            "}\n"
            'k=M2(Account,N"Ada",100)\n'
            'F N"New balance: {k.withdraw(35)} EUR"\n'
            'I{k.withdraw(200)}I2(err){F N"Caught:",err.message}I3{F N"Final balance for {k.owner}: {k.balance} EUR"}\n'
        ),
    },
    {
        "id": "js_arrays_arrow",
        "title": "Arrays, Arrow & Bedingungen (JS)",
        "title_en": "Arrays, Arrows & Conditions (JS)",
        "category": "Datenstrukturen",
        "category_en": "Data Structures",
        "description": "Arrow-Kürzel (E sq,x=>x*x), Array-Literal [...], filter/map (G10/G9), JSON (A4) & C/Q/O — ~39% kürzer als JS!",
        "description_en": "Arrow shorthand (E sq,x=>x*x), array literal [...], filter/map (G10/G9), JSON (A4), and C/Q/O — ~39% shorter than JS!",
        "source": (
            "# Arrays, Arrow-Funktionen, Filter/Map & C/Q/O\n"
            "E sq,x=>x*x\n"
            "werte=[1,2,3,4,5,6]\n"
            "gerade=G10(werte,E4(x,x%2==0))\n"
            "quadrate=G9(gerade,E4(x,sq(x)))\n"
            'F N"Quadrate gerader Zahlen: {A4(quadrate)}"\n'
            "n=K13(quadrate[0],quadrate[2])\n"
            'C n>20{F N"Max > 20: {n}"}Q n==20{F N"Exakt 20"}O{F N"Max <= 20"}\n'
        ),
        "source_en": (
            "# Arrays, arrow functions, filter/map & C/Q/O\n"
            "E sq,x=>x*x\n"
            "vals=[1,2,3,4,5,6]\n"
            "evens=G10(vals,E4(x,x%2==0))\n"
            "squares=G9(evens,E4(x,sq(x)))\n"
            'F N"Even squares: {A4(squares)}"\n'
            "n=K13(squares[0],squares[2])\n"
            'C n>20{F N"Max > 20: {n}"}Q n==20{F N"Exact 20"}O{F N"Max <= 20"}\n'
        ),
    },
)


STUDIO_JAVA_EXAMPLES: tuple[dict[str, str], ...] = (
    {
        "id": "java_hallo_welt",
        "title": "Hallo Welt (Ultra-Kompakt Java)",
        "title_en": "Hello World (Ultra-Compact Java)",
        "category": "Einstieg",
        "category_en": "Getting Started",
        "description": "Direkte Zuweisung, F-Kürzel, String-Interpolation und for-Schleife (D1) — ~65% kürzer als Java 17/21!",
        "description_en": "Direct assignment, F shorthand, string interpolation, and for-range loop (D1) — ~66% shorter than Java 17/21!",
        "source": (
            "# Ultra-kompakte Java-17/21-Begrüßung\n"
            'name=N"Qodely Studio"\n'
            'F N"Hallo, {name}!"\n'
            'D1(i,1,4){F N"Schritt {i}"}\n'
        ),
        "source_en": (
            "# Ultra-compact Java 17/21 greeting\n"
            'name=N"Qodely Studio"\n'
            'F N"Hello, {name}!"\n'
            'D1(i,1,4){F N"Step {i}"}\n'
        ),
    },
    {
        "id": "java_konto_oop",
        "title": "Konto-Klasse & Try/Catch (Java)",
        "title_en": "Account Class & Try/Catch (Java)",
        "category": "OOP & Exceptions",
        "category_en": "OOP & Exceptions",
        "description": "Ultra-kompakte Java-Klasse (M/E/R), Auto-Konstruktor, self -> this, += und try/catch/finally — ~65% kürzer als Java!",
        "description_en": "Ultra-compact Java class (M/E/R), auto-constructor, self -> this, +=, and try/catch/finally — ~65% shorter than Java!",
        "source": (
            "# Java-Klasse mit Auto-Konstruktor + try/catch/finally\n"
            "M Konto,inhaber,stand{\n"
            "  E einzahlen,betrag{self.stand+=betrag}\n"
            '  E status{R N"{self.inhaber}: {self.stand} EUR"}\n'
            "}\n"
            'k=M2(Konto,N"Ada",100)\n'
            "k.einzahlen(50)\n"
            "F k.status()\n"
            'I{I4(N"Limit überschritten")}I2(err){F N"Abgefangen: {err.getMessage()}"}I3{F N"Fertig."}\n'
        ),
        "source_en": (
            "# Java class with auto-constructor + try/catch/finally\n"
            "M Account,owner,balance{\n"
            "  E deposit,amount{self.balance+=amount}\n"
            '  E summary{R N"{self.owner}: {self.balance} EUR"}\n'
            "}\n"
            'acc=M2(Account,N"Ada",100)\n'
            "acc.deposit(50)\n"
            "F acc.summary()\n"
            'I{I4(N"Limit exceeded")}I2(err){F N"Caught: {err.getMessage()}"}I3{F N"Done."}\n'
        ),
    },
    {
        "id": "java_lists_streams",
        "title": "ArrayList, Streams & Bedingungen (Java)",
        "title_en": "ArrayList, Streams & Conditions (Java)",
        "category": "Datenstrukturen",
        "category_en": "Data Structures",
        "description": "Listen-Literal [...], Stream Filter/Map (G12/G11), Math.sqrt (K5) & C/Q/O — ~67% kürzer als Java!",
        "description_en": "List literal [...], Stream filter/map (G12/G11), Math.sqrt (K5), and C/Q/O — ~68% shorter than Java!",
        "source": (
            "# ArrayList, Streams, Math & C/Q/O\n"
            "zahlen=[1,2,3,4,5,6]\n"
            "gerade=G12(zahlen,E4(x,x%2==0))\n"
            "quadrate=G11(gerade,E4(x,x*x))\n"
            'F N"Gerade Quadrate: {quadrate}"\n'
            "r=K5(81)\n"
            'F N"sqrt(81) = {r}"\n'
            'C r>8{F N"Größer als 8"}Q r==8{F N"Exakt 8"}O{F N"Höchstens 8"}\n'
        ),
        "source_en": (
            "# ArrayList, streams, Math & C/Q/O\n"
            "nums=[1,2,3,4,5,6]\n"
            "evens=G12(nums,E4(x,x%2==0))\n"
            "squares=G11(evens,E4(x,x*x))\n"
            'F N"Even squares: {squares}"\n'
            "r=K5(81)\n"
            'F N"sqrt(81) = {r}"\n'
            'C r>8{F N"Greater than 8"}Q r==8{F N"Exact 8"}O{F N"At most 8"}\n'
        ),
    },
)


def _localize_examples(examples: tuple[dict[str, str], ...], lang: str) -> list[dict[str, str]]:
    """Liefert Beispiele sprachrein für 'en' oder 'de'."""
    norm_lang = _normalize_lang(lang, default="en")
    out: list[dict[str, str]] = []
    for ex in examples:
        if norm_lang == "en":
            out.append(
                {
                    "id": ex["id"],
                    "title": ex.get("title_en", ex["title"]),
                    "category": ex.get("category_en", ex["category"]),
                    "description": ex.get("description_en", ex["description"]),
                    "source": ex.get("source_en", ex["source"]),
                }
            )
        else:
            out.append(
                {
                    "id": ex["id"],
                    "title": ex["title"],
                    "category": ex["category"],
                    "description": ex["description"],
                    "source": ex["source"],
                }
            )
    return out


# =============================================================================
# Request-Modelle (Pydantic)
# =============================================================================


class SourceRequest(BaseModel):
    """Anfrage für Transpile- oder Validierungs-Endpunkte."""

    source: str = ""
    mode: str = "python"
    lang: str | None = None


class RunRequest(BaseModel):
    """Anfrage für isolierte Sandbox-Ausführung."""

    source: str = ""
    stdin: str = ""
    allow_file_ops: bool = False
    mode: str = "python"
    lang: str | None = None


class ExportRequest(BaseModel):
    """Anfrage für den sicheren .py-, .js- oder .java-Dateiexport."""

    source: str = ""
    filename: str = Field(..., min_length=1)
    overwrite: bool = False
    mode: str = "python"
    lang: str | None = None


class AIConfigUpdateRequest(BaseModel):
    """Aktualisierung der KI-Konfiguration inkl. optionaler lokaler API-Key-Speicherung."""

    provider: str | None = None
    model: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    api_key: str | None = None
    clear_saved_api_key: bool = False
    lang: str | None = None


class AITestRequest(BaseModel):
    """Optionale Sitzungs-API-Key-Übergabe für Verbindungstests."""

    api_key_override: str | None = None


class AIGenerateRequest(BaseModel):
    """Aufgabenbeschreibung für den AI Mode (mit Multi-Mode, Editor-Kontext, Chat-ID, Rückfragen & Gedächtnis)."""

    prompt: str = Field(..., min_length=1)
    mode: str = "python"
    current_code: str | None = None
    use_memory: bool = True
    chat_id: str | None = None
    api_key_override: str | None = None
    allow_questions: bool = True
    ui_language: str = "en"


class MemoryStateRequest(BaseModel):
    """Aktualisierung von Studio-Einstellungen und/oder aktuellem .qc-Entwurf."""

    preferences: dict[str, Any] | None = None
    workspace_draft: dict[str, Any] | None = None


class MemoryHistoryRequest(BaseModel):
    """Neuer Eintrag im persistenten Code-Verlauf."""

    title: str = "Untitled Draft"
    mode: str = "python"
    source: str = Field(..., min_length=1)
    output_code: str = ""
    origin: str = "human"


class ChatCreateRequest(BaseModel):
    """Erstellt eine neue Chat-/Arbeits-Session im Verlauf (auch leer erlaubt)."""

    title: str = "New Chat"
    mode: str = "python"
    source: str = ""
    output_code: str = ""
    origin: str = "human"


class ChatSaveRequest(BaseModel):
    """Auto-Save-Aktualisierung für eine bestehende oder neue Chat-Session."""

    title: str | None = None
    mode: str | None = None
    source: str | None = None
    output_code: str | None = None
    origin: str | None = None
    messages: list[dict[str, Any]] | None = None
    select: bool = True


# =============================================================================
# Hilfsfunktionen
# =============================================================================


def _ensure_python_mode(mode: str, *, lang: str | None = None) -> None:
    """Prüft den gewählten Sprachmodus und lehnt nicht implementierte / nicht unterstützte Modi mit HTTP 400 ab."""
    normalized = mode.strip().lower()
    if normalized != "python":
        by_id = {m.id: m for m in SUPPORTED_MODES}
        info = by_id.get(normalized)
        label = info.name if info is not None else mode
        is_en = _normalize_lang(lang, default="de") == "en"
        if info is not None and info.implemented:
            detail = (
                f"Mode {label} does not currently support this action."
                if is_en
                else (
                    f"Modus {label} unterstützt diese Aktion derzeit nicht. "
                    "Die Aktion ist exklusiv für Python ('python') verfügbar."
                )
            )
        else:
            detail = (
                f"Mode {label} is not implemented yet. "
                "Qodely-Cheap currently supports Python ('python'), JavaScript ('javascript'), and Java ('java')."
                if is_en
                else (
                    f"Modus {label} ist noch nicht implementiert. "
                    "Aktuell unterstützt Qodely-Cheap Python ('python'), JavaScript ('javascript') und Java ('java')."
                )
            )
        raise HTTPException(status_code=400, detail=detail)


def _load_ai_mode_classes() -> tuple[Any, Any]:
    """Importiert AIConfig und AIModeService aus qodely_cheap.ai_mode."""
    try:
        from qodely_cheap.ai_mode import AIConfig, AIModeService
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI-Mode-Modul (qodely_cheap.ai_mode) ist derzeit nicht verfügbar.",
        ) from exc
    return AIConfig, AIModeService


def _get_or_init_ai_service(fastapi_app: FastAPI) -> Any:
    """Initialisiert oder liefert die App-gebundene AIModeService-Instanz."""
    service = getattr(fastapi_app.state, "ai_service", None)
    if service is None:
        ai_config_cls, ai_service_cls = _load_ai_mode_classes()
        saved_cfg = fastapi_app.state.memory_store.get_ai_config()
        if saved_cfg:
            try:
                cfg = ai_config_cls(**saved_cfg)
            except ValueError:
                cfg = ai_config_cls()
        else:
            cfg = ai_config_cls()
        service = ai_service_cls(config=cfg)
        fastapi_app.state.ai_service = service
    return service


def _public_ai_config(fastapi_app: FastAPI, ai_service: Any) -> dict[str, Any]:
    """Erweitert `to_public_dict()` um den Status lokal gespeicherter API-Keys (niemals Klartext!)."""
    pub = ai_service.config.to_public_dict()
    creds = fastapi_app.state.credentials_store
    provider = str(pub["provider"])
    saved_masked = creds.get_masked_key(provider)
    has_saved = saved_masked is not None
    pub["saved_api_key_configured"] = has_saved
    pub["saved_api_key_masked"] = saved_masked
    pub["api_key_configured"] = bool(pub.get("api_key_configured")) or has_saved
    pub["saved_providers"] = creds.list_configured_providers()
    return pub


# =============================================================================
# FastAPI App Factory
# =============================================================================


def create_app(
    export_dir: Path | None = None,
    memory_path: Path | None = None,
    credentials_path: Path | None = None,
) -> FastAPI:
    """Erstellt und konfiguriert die Qodely-Studio FastAPI-Anwendung."""
    from qodely_cheap.common.memory import (
        LocalCredentialsStore,
        PersistentMemoryStore,
        resolve_default_credentials_path,
        resolve_default_memory_path,
    )

    resolved_export_dir = Path(export_dir) if export_dir is not None else _DEFAULT_EXPORT_DIR
    resolved_memory_path = (
        Path(memory_path)
        if memory_path is not None
        else (resolved_export_dir / ".qodely_memory.json" if export_dir is not None else resolve_default_memory_path())
    )
    resolved_credentials_path = (
        Path(credentials_path)
        if credentials_path is not None
        else (
            resolved_export_dir / ".qodely_credentials.json"
            if export_dir is not None
            else resolve_default_credentials_path(resolved_memory_path)
        )
    )

    fastapi_app = FastAPI(
        title="Qodely Studio",
        description="Deterministic IDE for Qodely-Cheap (Python, JavaScript & Java).",
        version=__version__,
    )
    fastapi_app.state.export_dir = resolved_export_dir
    fastapi_app.state.memory_store = PersistentMemoryStore(path=resolved_memory_path)
    fastapi_app.state.credentials_store = LocalCredentialsStore(path=resolved_credentials_path)
    fastapi_app.state.mcp_server = QodelyMCPServer(export_dir=resolved_export_dir)
    fastapi_app.state.ai_service = None

    # Falls qodely_cheap.ai_mode bereits bereitsteht, direkt mit gespeicherter Konfig vorinitialisieren
    try:
        _get_or_init_ai_service(fastapi_app)
    except HTTPException:
        fastapi_app.state.ai_service = None

    if _STATIC_DIR.is_dir():
        fastapi_app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @fastapi_app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        """Liefert die Startseite von Qodely Studio aus."""
        index_path = _STATIC_DIR / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="Studio-Frontend nicht gefunden.")
        return FileResponse(index_path, media_type="text/html; charset=utf-8")

    @fastapi_app.get("/api/health")
    def api_health() -> dict[str, str]:
        """Liefert Systemstatus, Version und aktiven Sprachmodus."""
        return {
            "status": "ok",
            "version": __version__,
            "active_mode": "python",
        }

    @fastapi_app.get("/api/modes")
    def api_modes(
        lang: str = Query(default="en", description="UI language ('en' or 'de')."),
    ) -> dict[str, Any]:
        """Liefert alle architektonisch definierten Sprachmodi aus SUPPORTED_MODES lokalisiert."""
        return {
            "active_mode": "python",
            "lang": _normalize_lang(lang, default="en"),
            "modes": _localize_modes(lang),
        }

    @fastapi_app.get("/api/docs/commands")
    def api_docs_commands(
        q: str | None = Query(default=None, description="Full-text search over ID, name, and description."),
        command_class: str | None = Query(default=None, description="Filter by command class (N, A–M)."),
        mode: str = Query(default="python", description="Target language mode ('python', 'javascript', or 'java')."),
        lang: str = Query(default="en", description="Documentation language ('en' or 'de')."),
    ) -> dict[str, Any]:
        """Liefert das zentrale Befehlsregister (Single Source of Truth) mit optionalen Filtern & EN/DE-Lokalisierung."""
        normalized_mode = mode.strip().lower()
        if normalized_mode == "javascript":
            from qodely_cheap.modes.javascript import DEFAULT_JS_REGISTRY

            payload = DEFAULT_JS_REGISTRY.to_json_dict()
        elif normalized_mode == "java":
            from qodely_cheap.modes.java import DEFAULT_JAVA_REGISTRY

            payload = DEFAULT_JAVA_REGISTRY.to_json_dict()
        elif normalized_mode == "python":
            payload = DEFAULT_REGISTRY.to_json_dict()
        else:
            _ensure_python_mode(mode, lang=lang)
            payload = DEFAULT_REGISTRY.to_json_dict()

        payload = _localize_docs_payload(payload, normalized_mode, lang)
        commands: list[dict[str, Any]] = list(payload["commands"])

        if command_class is not None:
            cls_filter = command_class.strip().upper()
            if cls_filter and cls_filter != "ALL":
                commands = [
                    cmd
                    for cmd in commands
                    if cmd.get("command_class", cmd.get("class")) == cls_filter
                ]

        if q is not None:
            needle = q.strip().lower()
            if needle:
                commands = [
                    cmd
                    for cmd in commands
                    if needle in str(cmd.get("id", "")).lower()
                    or needle in str(cmd.get("name", "")).lower()
                    or needle in str(cmd.get("description", cmd.get("summary", ""))).lower()
                    or needle in str(cmd.get("signature", "")).lower()
                    or needle in str(
                        cmd.get("python_template", cmd.get("js_template", cmd.get("java_output", "")))
                    ).lower()
                ]

        payload["commands"] = commands
        payload["filtered_commands"] = len(commands)
        payload["lang"] = _normalize_lang(lang, default="en")
        return payload

    @fastapi_app.get("/api/examples")
    def api_examples(
        mode: str = Query(default="python", description="Target language mode ('python', 'javascript', or 'java')."),
        lang: str = Query(default="en", description="UI language ('en' or 'de')."),
    ) -> dict[str, Any]:
        """Liefert vorgefertigte, gültige Qodely-Cheap-Beispielprogramme lokalisiert für EN oder DE."""
        normalized = mode.strip().lower()
        norm_lang = _normalize_lang(lang, default="en")
        if normalized == "javascript":
            return {
                "mode": "javascript",
                "lang": norm_lang,
                "examples": _localize_examples(STUDIO_JS_EXAMPLES, norm_lang),
            }
        if normalized == "java":
            return {
                "mode": "java",
                "lang": norm_lang,
                "examples": _localize_examples(STUDIO_JAVA_EXAMPLES, norm_lang),
            }
        _ensure_python_mode(mode, lang=lang)
        return {
            "mode": "python",
            "lang": norm_lang,
            "examples": _localize_examples(STUDIO_EXAMPLES, norm_lang),
        }

    @fastapi_app.post("/api/transpile")
    def api_transpile(payload: SourceRequest) -> dict[str, Any]:
        """Übersetzt Qodely-Cheap-Quellcode deterministisch in Python, JavaScript oder Java."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.modes.javascript import transpile_javascript

            return transpile_javascript(payload.source).to_dict()
        if normalized == "java":
            from qodely_cheap.modes.java import transpile_java

            return transpile_java(payload.source).to_dict()
        _ensure_python_mode(payload.mode, lang=payload.lang)
        return transpile_python(payload.source).to_dict()

    @fastapi_app.post("/api/validate")
    def api_validate(payload: SourceRequest) -> dict[str, Any]:
        """Prüft Qodely-Cheap-Quellcode (Lexer, Parser, Validator) für Python, JavaScript oder Java."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.modes.javascript import validate_javascript

            return validate_javascript(payload.source).to_dict()
        if normalized == "java":
            from qodely_cheap.modes.java import validate_java

            return validate_java(payload.source).to_dict()
        _ensure_python_mode(payload.mode, lang=payload.lang)
        return validate_python(payload.source).to_dict()

    @fastapi_app.post("/api/run")
    def api_run(payload: RunRequest) -> dict[str, Any]:
        """Transpiliert Qodely-Cheap-Code und führt Python, JavaScript oder Java isoliert in der Sandbox aus."""
        normalized = payload.mode.strip().lower()
        if normalized == "javascript":
            from qodely_cheap.modes.javascript import transpile_javascript

            transpile_result = transpile_javascript(payload.source)
            if not transpile_result.ok or transpile_result.js_code is None:
                return {
                    "ok": False,
                    "mode": "javascript",
                    "transpile": transpile_result.to_dict(),
                    "sandbox": None,
                }
            sandbox_result = run_code_sandboxed(
                "javascript",
                transpile_result.js_code,
                stdin_data=payload.stdin,
                allow_file_ops=payload.allow_file_ops,
            )
            return {
                "ok": sandbox_result.ok,
                "mode": "javascript",
                "transpile": transpile_result.to_dict(),
                "sandbox": sandbox_result.to_dict(),
            }

        if normalized == "java":
            from qodely_cheap.modes.java import transpile_java

            transpile_result = transpile_java(payload.source)
            if not transpile_result.ok or transpile_result.java_code is None:
                return {
                    "ok": False,
                    "mode": "java",
                    "transpile": transpile_result.to_dict(),
                    "sandbox": None,
                }
            sandbox_result = run_code_sandboxed(
                "java",
                transpile_result.java_code,
                stdin_data=payload.stdin,
                allow_file_ops=payload.allow_file_ops,
            )
            return {
                "ok": sandbox_result.ok,
                "mode": "java",
                "transpile": transpile_result.to_dict(),
                "sandbox": sandbox_result.to_dict(),
            }

        _ensure_python_mode(payload.mode, lang=payload.lang)
        transpile_result = transpile_python(payload.source)
        if not transpile_result.ok or transpile_result.python_code is None:
            return {
                "ok": False,
                "mode": "python",
                "transpile": transpile_result.to_dict(),
                "sandbox": None,
            }

        sandbox_result = run_python_sandboxed(
            transpile_result.python_code,
            stdin_data=payload.stdin,
            allow_file_ops=payload.allow_file_ops,
        )
        return {
            "ok": sandbox_result.ok,
            "mode": "python",
            "transpile": transpile_result.to_dict(),
            "sandbox": sandbox_result.to_dict(),
        }

    @fastapi_app.post("/api/export")
    def api_export(payload: ExportRequest) -> dict[str, Any]:
        """Transpiliert Qodely-Cheap-Code und exportiert sicher als .py-, .js- oder .java-Datei."""
        normalized = payload.mode.strip().lower()
        err_msg = (
            "Export aborted: Qodely-Cheap source code contains errors."
            if _normalize_lang(payload.lang, default="de") == "en"
            else "Export abgebrochen: Qodely-Cheap-Quellcode enthält Fehler."
        )
        if normalized == "javascript":
            from qodely_cheap.common.exporter import export_js_file
            from qodely_cheap.modes.javascript import transpile_javascript

            transpile_result = transpile_javascript(payload.source)
            if not transpile_result.ok or transpile_result.js_code is None:
                return {
                    "ok": False,
                    "transpile": transpile_result.to_dict(),
                    "export": {
                        "ok": False,
                        "path": None,
                        "bytes_written": 0,
                        "error": err_msg,
                    },
                }
            export_result = export_js_file(
                transpile_result.js_code,
                payload.filename,
                overwrite=payload.overwrite,
                base_dir=fastapi_app.state.export_dir,
            )
            return {
                "ok": export_result.ok,
                "transpile": transpile_result.to_dict(),
                "export": export_result.to_dict(),
            }

        if normalized == "java":
            from qodely_cheap.common.exporter import export_java_file
            from qodely_cheap.modes.java import transpile_java

            transpile_result = transpile_java(payload.source)
            if not transpile_result.ok or transpile_result.java_code is None:
                return {
                    "ok": False,
                    "transpile": transpile_result.to_dict(),
                    "export": {
                        "ok": False,
                        "path": None,
                        "bytes_written": 0,
                        "error": err_msg,
                    },
                }
            export_result = export_java_file(
                transpile_result.java_code,
                payload.filename,
                overwrite=payload.overwrite,
                base_dir=fastapi_app.state.export_dir,
            )
            return {
                "ok": export_result.ok,
                "transpile": transpile_result.to_dict(),
                "export": export_result.to_dict(),
            }

        _ensure_python_mode(payload.mode, lang=payload.lang)
        transpile_result = transpile_python(payload.source)
        if not transpile_result.ok or transpile_result.python_code is None:
            return {
                "ok": False,
                "transpile": transpile_result.to_dict(),
                "export": {
                    "ok": False,
                    "path": None,
                    "bytes_written": 0,
                    "error": err_msg,
                },
            }

        export_result = export_python_file(
            transpile_result.python_code,
            payload.filename,
            overwrite=payload.overwrite,
            base_dir=fastapi_app.state.export_dir,
        )
        return {
            "ok": export_result.ok,
            "transpile": transpile_result.to_dict(),
            "export": export_result.to_dict(),
        }

    @fastapi_app.get("/api/ai/providers")
    def api_ai_providers() -> dict[str, Any]:
        """Liefert alle unterstützten AI-Provider inkl. Standard-URLs, Modellen & Key-Status."""
        from qodely_cheap.ai_mode import list_provider_presets

        creds = fastapi_app.state.credentials_store
        providers = []
        for preset in list_provider_presets():
            item = dict(preset)
            masked = creds.get_masked_key(str(item["id"]))
            item["has_saved_key"] = masked is not None
            item["saved_key_masked"] = masked
            providers.append(item)
        return {"providers": providers}

    @fastapi_app.get("/api/ai/config")
    def api_ai_get_config() -> dict[str, Any]:
        """Liefert die öffentliche KI-Konfiguration (niemals API-Keys im Klartext)."""
        ai_service = _get_or_init_ai_service(fastapi_app)
        return _public_ai_config(fastapi_app, ai_service)

    @fastapi_app.post("/api/ai/config")
    def api_ai_update_config(payload: AIConfigUpdateRequest) -> dict[str, Any]:
        """Aktualisiert und persistiert die KI-Konfiguration sowie optional den lokalen API-Key."""
        from qodely_cheap.ai_mode import get_provider_preset

        ai_config_cls, _ = _load_ai_mode_classes()
        ai_service = _get_or_init_ai_service(fastapi_app)
        current = ai_service.config

        provider = (payload.provider if payload.provider is not None else current.provider).strip().lower()
        if provider not in _ALLOWED_PROVIDERS:
            is_en = _normalize_lang(payload.lang, default="de") == "en"
            detail = (
                f"Unknown AI provider '{provider}'. Allowed: {', '.join(_ALLOWED_PROVIDERS)}."
                if is_en
                else f"Unbekannter KI-Provider '{provider}'. Erlaubt sind: {', '.join(_ALLOWED_PROVIDERS)}."
            )
            raise HTTPException(status_code=400, detail=detail)

        switched = provider != current.provider
        preset = get_provider_preset(provider)

        model = (
            payload.model
            if payload.model is not None
            else (str(preset["default_model"]) if switched else current.model)
        )
        base_url = (
            payload.base_url
            if payload.base_url is not None
            else (str(preset["default_base_url"]) if switched else current.base_url)
        )
        api_key_env = (
            payload.api_key_env
            if payload.api_key_env is not None
            else (str(preset["default_api_key_env"]) if switched else current.api_key_env)
        )

        new_config = ai_config_cls(
            provider=provider,
            model=model,
            base_url=base_url,
            api_key_env=api_key_env,
            timeout_seconds=(
                payload.timeout_seconds if payload.timeout_seconds is not None else current.timeout_seconds
            ),
            temperature=payload.temperature if payload.temperature is not None else current.temperature,
        )
        try:
            ai_service.update_config(new_config)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Persistente Speicherung von AI-Config (ohne Key) + lokalem API-Key-Tresor
        fastapi_app.state.memory_store.save_ai_config(ai_service.config.to_public_dict())
        creds = fastapi_app.state.credentials_store
        if payload.clear_saved_api_key:
            creds.delete_key(provider)
        elif payload.api_key is not None and payload.api_key.strip():
            creds.set_key(provider, payload.api_key.strip())

        return _public_ai_config(fastapi_app, ai_service)

    @fastapi_app.post("/api/ai/test")
    def api_ai_test(payload: AITestRequest | None = None) -> dict[str, Any]:
        """Testet die konfigurierte KI-Verbindung (nutzt Override, gespeicherten Key oder Env)."""
        ai_service = _get_or_init_ai_service(fastapi_app)
        key_override = payload.api_key_override if payload is not None else None
        if not (key_override and key_override.strip()):
            key_override = fastapi_app.state.credentials_store.get_key(ai_service.config.provider)
        return ai_service.test_connection(api_key_override=key_override)

    @fastapi_app.post("/api/ai/generate")
    def api_ai_generate(payload: AIGenerateRequest) -> dict[str, Any]:
        """Erzeugt Qodely-Cheap-Code über den AI Mode (Python/JS/Java, mit Rückfragen, Memory, Chat-Auto-Save & Auto-Repair)."""
        ui_lang = _normalize_lang(payload.ui_language, default="en")
        prompt_text = payload.prompt.strip()
        if not prompt_text:
            detail = (
                "Task description (prompt) must not be empty."
                if ui_lang == "en"
                else "Die Aufgabenbeschreibung darf nicht leer sein."
            )
            raise HTTPException(status_code=400, detail=detail)
        mode = payload.mode.strip().lower()
        if mode not in ("python", "javascript", "java"):
            _ensure_python_mode(payload.mode, lang=ui_lang)

        ai_service = _get_or_init_ai_service(fastapi_app)
        memory_store = fastapi_app.state.memory_store
        conv_history = None
        if payload.use_memory:
            chat_msgs = (
                memory_store.get_chat_messages(payload.chat_id, limit=6)
                if payload.chat_id
                else []
            )
            conv_history = chat_msgs if chat_msgs else memory_store.get_recent_ai_turns(limit=6)

        effective_key = payload.api_key_override
        if not (effective_key and effective_key.strip()):
            effective_key = fastapi_app.state.credentials_store.get_key(ai_service.config.provider)

        gen_kwargs: dict[str, Any] = {
            "mode": mode,
            "current_code": payload.current_code,
            "conversation_history": conv_history,
            "api_key_override": effective_key,
        }
        sig_params = inspect.signature(ai_service.generate).parameters
        if "allow_questions" in sig_params:
            gen_kwargs["allow_questions"] = payload.allow_questions
        if "ui_language" in sig_params:
            gen_kwargs["ui_language"] = ui_lang

        result = ai_service.generate(prompt_text, **gen_kwargs)
        res_dict = result.to_dict()

        if res_dict.get("needs_clarification"):
            clarification_turn = {
                "kind": "clarification",
                "prompt": prompt_text,
                "mode": mode,
                "provider": result.provider,
                "model": result.model,
                "ok": True,
                "needs_clarification": True,
                "questions": list(res_dict.get("questions") or []),
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            res_dict["memory_turn"] = clarification_turn
            if payload.chat_id:
                saved_chat = memory_store.save_chat(
                    payload.chat_id,
                    mode=mode,
                    origin="ai",
                    append_message=clarification_turn,
                    select=True,
                )
                res_dict["chat"] = saved_chat
            return res_dict

        turn = memory_store.append_ai_turn(
            prompt=prompt_text,
            mode=mode,
            provider=result.provider,
            model=result.model,
            qodely_code=result.qodely_code,
            output_code=res_dict.get("output_code"),
            ok=result.ok,
            attempts=getattr(result, "attempts", 1),
            error=result.error,
        )
        res_dict["memory_turn"] = turn
        if payload.chat_id:
            saved_chat = memory_store.save_chat(
                payload.chat_id,
                mode=mode,
                origin="ai",
                append_message=turn,
                select=True,
            )
            res_dict["chat"] = saved_chat
        return res_dict

    # =========================================================================
    # Persistent Memory & Chat-Session Endpunkte (Verlauf, Auto-Save, + New, Delete)
    # =========================================================================

    @fastapi_app.get("/api/memory")
    def api_memory_get() -> dict[str, Any]:
        """Liefert das gesamte persistente Studio-Gedächtnis (ohne Secrets)."""
        return fastapi_app.state.memory_store.get_all()

    @fastapi_app.post("/api/memory/state")
    def api_memory_update_state(payload: MemoryStateRequest) -> dict[str, Any]:
        """Speichert Einstellungen und/oder aktuellen .qc-Entwurf persistent."""
        return fastapi_app.state.memory_store.update_state(
            preferences=payload.preferences,
            workspace_draft=payload.workspace_draft,
        )

    @fastapi_app.post("/api/memory/chats")
    def api_memory_create_chat(payload: ChatCreateRequest | None = None) -> dict[str, Any]:
        """Erstellt eine neue Chat-Session (+ New), wählt sie aus und speichert sie sofort."""
        req = payload if payload is not None else ChatCreateRequest()
        chat = fastapi_app.state.memory_store.create_chat(
            title=req.title,
            mode=req.mode,
            source=req.source,
            output_code=req.output_code,
            origin=req.origin,
        )
        state = fastapi_app.state.memory_store.get_all()
        return {
            "ok": True,
            "chat": chat,
            "active_chat_id": state["preferences"].get("active_chat_id"),
            "history": state["history"],
        }

    @fastapi_app.put("/api/memory/chats/{chat_id}")
    @fastapi_app.post("/api/memory/chats/{chat_id}")
    def api_memory_save_chat(chat_id: str, payload: ChatSaveRequest) -> dict[str, Any]:
        """Auto-Save für eine Chat-Session (Titel, Modus, .QC-Quellcode, Output & AI-Nachrichten)."""
        chat = fastapi_app.state.memory_store.save_chat(
            chat_id,
            title=payload.title,
            mode=payload.mode,
            source=payload.source,
            output_code=payload.output_code,
            origin=payload.origin,
            messages=payload.messages,
            select=payload.select,
        )
        state = fastapi_app.state.memory_store.get_all()
        return {
            "ok": True,
            "chat": chat,
            "active_chat_id": state["preferences"].get("active_chat_id"),
            "history": state["history"],
        }

    @fastapi_app.post("/api/memory/chats/{chat_id}/select")
    def api_memory_select_chat(chat_id: str) -> dict[str, Any]:
        """Markiert einen Chat im Verlauf als aktiv."""
        chat = fastapi_app.state.memory_store.set_active_chat(chat_id)
        if chat is None:
            raise HTTPException(status_code=404, detail=f"Chat '{chat_id}' nicht gefunden.")
        return {"ok": True, "chat": chat, "active_chat_id": chat["id"]}

    @fastapi_app.delete("/api/memory/chats/{chat_id}")
    def api_memory_delete_chat(chat_id: str) -> dict[str, Any]:
        """Löscht eine Chat-Session aus dem Verlauf und liefert die nächste aktive Chat-ID."""
        outcome = fastapi_app.state.memory_store.delete_chat(chat_id)
        return {"ok": True, **outcome}

    @fastapi_app.post("/api/memory/history")
    def api_memory_add_history(payload: MemoryHistoryRequest) -> dict[str, Any]:
        """Speichert einen Code-Snapshot im persistenten Verlauf (Legacy-kompatibel)."""
        try:
            entry = fastapi_app.state.memory_store.add_history_entry(
                title=payload.title,
                mode=payload.mode,
                source=payload.source,
                output_code=payload.output_code,
                origin=payload.origin,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "entry": entry}

    @fastapi_app.delete("/api/memory/history/{entry_id}")
    def api_memory_delete_history_entry(entry_id: str) -> dict[str, Any]:
        """Entfernt einen einzelnen Verlaufseintrag."""
        outcome = fastapi_app.state.memory_store.delete_chat(entry_id)
        return {"ok": True, **outcome}

    @fastapi_app.delete("/api/memory/history")
    def api_memory_clear_history() -> dict[str, Any]:
        """Leert den gesamten persistenten Code-Verlauf."""
        fastapi_app.state.memory_store.clear_history()
        return {"ok": True, "active_chat_id": None, "history": []}

    @fastapi_app.delete("/api/memory/ai")
    def api_memory_clear_ai() -> dict[str, Any]:
        """Löscht das persistente AI-Gesprächsgedächtnis."""
        fastapi_app.state.memory_store.clear_ai_memory()
        return {"ok": True}

    @fastapi_app.get("/api/legal/documents")
    def api_legal_documents(
        lang: str = Query(default="en", description="UI language ('en' or 'de')."),
    ) -> dict[str, Any]:
        """Liefert die Closed-Source-Lizenz, Richtlinien (EULA, Datenschutz, AI/Security, NDA) & Drittanbieter-Hinweise."""
        norm_lang = _normalize_lang(lang, default="en")
        docs = _load_legal_documents()
        if norm_lang == "de":
            for doc in docs:
                doc["display_title"] = doc["title_de"]
        else:
            for doc in docs:
                doc["display_title"] = doc["title"]
        license_type = (
            "Proprietär (Geschlossener Quellcode · Alle Rechte vorbehalten)"
            if norm_lang == "de"
            else "Closed-Source Proprietary (All Rights Reserved)"
        )
        return {
            "lang": norm_lang,
            "license_type": license_type,
            "documents": docs,
        }

    # =========================================================================
    # Model Context Protocol (MCP) Endpunkte (JSON-RPC 2.0 + Client-Konfig)
    # =========================================================================

    @fastapi_app.get("/api/mcp/info")
    def api_mcp_info(request: Request) -> dict[str, Any]:
        """Liefert MCP-Server-Status, Tools/Resources/Prompts und kopierfertige Client-Konfiguration."""
        base_url = str(request.base_url).rstrip("/")
        return fastapi_app.state.mcp_server.get_server_info(studio_url=base_url)

    @fastapi_app.post("/api/mcp")
    def api_mcp_rpc(payload: Any = Body(...)) -> Response:
        """Verarbeitet MCP JSON-RPC-2.0-Anfragen (Einzelnachrichten & Batches)."""
        mcp_server: QodelyMCPServer = fastapi_app.state.mcp_server
        if isinstance(payload, list):
            if not payload:
                return JSONResponse(
                    mcp_server._jsonrpc_error(None, -32600, "Invalid Request: Leerer JSON-RPC-Batch.")
                )
            responses = []
            for item in payload:
                resp = mcp_server.handle_message(item)
                if resp is not None:
                    responses.append(resp)
            if not responses:
                return Response(status_code=204)
            return JSONResponse(responses)

        response = mcp_server.handle_message(payload)
        if response is None:
            return Response(status_code=204)
        return JSONResponse(response)

    return fastapi_app


app = create_app()
