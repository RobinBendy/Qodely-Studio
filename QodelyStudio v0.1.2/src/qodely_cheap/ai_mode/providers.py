"""KI-Provider für den Qodely-Cheap AI Mode (Mock, lokales Ollama, OpenAI-kompatible Cloud-/Free-APIs).

Alle Netzwerk-Provider nutzen ausschließlich die Python-Standardbibliothek (`urllib.request`),
behandeln Verbindungsfehler mit klaren deutschen Meldungen und maskieren sämtliche
potenziellen Geheimnisse mit `redact_secrets`.
"""

from __future__ import annotations

import json
import os
import re
import socket
from typing import Any, Protocol, runtime_checkable
from urllib import error as urllib_error
from urllib import request as urllib_request

from qodely_cheap.security.policy import redact_secrets

from .config import (
    AIConfig,
    DEFAULT_API_BASE_URL,
    DEFAULT_API_KEY_ENV,
    DEFAULT_API_MODEL,
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    get_provider_preset,
    resolve_api_key,
)
from .context_builder import (
    ALLOW_QUESTIONS_MARKER,
    CURRENT_CODE_END_MARKER,
    CURRENT_CODE_START_MARKER,
    QUESTIONS_END_MARKER,
    QUESTIONS_START_MARKER,
)

_OPENAI_COMPATIBLE_PROVIDERS: tuple[str, ...] = (
    "groq",
    "freellm",
    "openrouter",
    "gemini",
    "deepseek",
    "mistral",
    "api",
)


class AIProviderError(RuntimeError):
    """Fehler bei der Kommunikation mit einem KI-Provider oder dessen Konfiguration."""


@runtime_checkable
class AIProvider(Protocol):
    """Gemeinsames Protokoll für alle Qodely-Cheap AI-Mode-Provider."""

    name: str

    def generate_qodely_code(
        self,
        prompt: str,
        system_context: str,
        *,
        model: str | None = None,
    ) -> str:
        """Erzeugt Qodely-Cheap-Code für eine natürliche Aufgabenbeschreibung."""
        ...

    def check_connection(self) -> tuple[bool, str]:
        """Prüft die Erreichbarkeit und Einsatzbereitschaft des Providers."""
        ...


def _extract_numbers(text: str) -> list[str]:
    """Extrahiert numerische Literale aus einer Aufgabenbeschreibung."""
    return re.findall(r"(?<![A-Za-z_])-?\d+(?:\.\d+)?", text)


def _sanitize_comment_line(text: str, max_len: int = 72) -> str:
    """Bereinigt eine Aufgabe für eine sichere einzeilige Qodely-Kommentarzeile."""
    single_line = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    if len(single_line) > max_len:
        return single_line[: max_len - 3].rstrip() + "..."
    return single_line


def _mask_message(message: str, secret: str | None = None) -> str:
    """Maskiert bekannte Secret-Muster und optional einen konkreten Laufzeitschlüssel."""
    masked = message
    if secret:
        masked = masked.replace(secret, "[REDACTED_API_KEY]")
    return redact_secrets(masked)


def _detect_mode_from_context(system_context: str) -> str:
    """Erkennt den Zielmodus (`python`, `javascript` oder `java`) aus dem System-Kontext."""
    if not system_context:
        return "python"
    lower_ctx = system_context.lower()
    if "modus: javascript" in lower_ctx or "javascript-modus" in lower_ctx:
        return "javascript"
    if re.search(r"modus:\s*java\b", lower_ctx) or "java-modus" in lower_ctx:
        return "java"
    return "python"


def _detect_ui_language_from_context(system_context: str) -> str:
    """Erkennt die gewünschte UI-Sprache (`en` oder `de`) aus dem System-Kontext."""
    if not system_context:
        return "en"
    if "<<<UI_LANG:de>>>" in system_context:
        return "de"
    if "<<<UI_LANG:en>>>" in system_context:
        return "en"
    return "en"


_SPECIFIC_TASK_KEYWORDS: tuple[str, ...] = (
    "try",
    "except",
    "catch",
    "fehlerbehandlung",
    "ausnahme",
    "exception",
    "division",
    "zerodivision",
    "konto",
    "bank",
    "account",
    "einzahl",
    "abheb",
    "auto",
    "fahrzeug",
    "car",
    "geschwindigkeit",
    "klasse",
    "class",
    "rechner",
    "calculator",
    "objekt",
    "oop",
    "primzahl",
    "prime",
    "fibonacci",
    "fib",
    "fakultät",
    "fakultaet",
    "factorial",
    "wörterbuch",
    "woerterbuch",
    "dict",
    "dictionary",
    "json",
    "datensatz",
    "datensätze",
    "datensaetze",
    "schlüssel",
    "schluessel",
    "hashmap",
    "liste",
    "list",
    "array",
    "sortier",
    "sort",
    "filter",
    "durchschnitt",
    "mittelwert",
    "statistik",
    "average",
    "mean",
    "wurzel",
    "sqrt",
    "potenz",
    "pow",
    "mathematik",
    "math",
    "betrag",
    "gerade",
    "ungerade",
    "even",
    "odd",
    "bedingung",
    "if-else",
    "if else",
    "schleife",
    "loop",
    "zähl",
    "zaehl",
    "count",
    "1..",
    "1 bis",
    "1 to",
    "while",
    "funktion",
    "function",
    "definiere",
    "define",
    "addier",
    "addition",
    "subtrah",
    "minus",
    "multipliz",
    "produkt",
    "divid",
    "geteilt",
    "zwei zahlen",
    "two numbers",
    "plus",
    "summe",
    "berechne",
    "hallo",
    "hello",
    "begrüß",
    "begruess",
    "greet",
    "willkommen",
    "welcome",
)

_VAGUE_EN_RE = re.compile(
    r"^(?:please\s+|can\s+you\s+|could\s+you\s+|help\s+me\s+)?"
    r"(?:build|make|write|create|code|develop)\s+(?:me\s+)?"
    r"(?:a\s+|an\s+|some\s+)?(?:simple\s+|small\s+|new\s+|cool\s+)?"
    r"(?:app|application|tool|program|script|game|project|something|code)$"
)
_VAGUE_DE_RE = re.compile(
    r"^(?:bitte\s+|kannst\s+du\s+|hilf\s+mir\s+)?"
    r"(?:schreib|schreibe|erstelle|erstell|mach|mache|bau|baue|programmier|programmiere)\s+"
    r"(?:mir\s+)?(?:ein\s+|eine\s+|einen\s+)?"
    r"(?:einfaches?\s+|kleines?\s+|neues?\s+|cooles?\s+)?"
    r"(?:programm|app|anwendung|tool|werkzeug|skript|spiel|projekt|was|etwas|code)$"
)


def _has_clarifying_answers_or_history(prompt: str, system_context: str) -> bool:
    """Prüft, ob der Prompt oder der Gesprächsverlauf bereits Antworten/Klärungen enthält."""
    lower_prompt = prompt.lower()
    if any(
        marker in lower_prompt
        for marker in (
            "answers:",
            "antworten:",
            "answer:",
            "antwort:",
            "clarification:",
            "klärung:",
            "klaerung:",
            "q1:",
        )
    ):
        return True

    history_marker = "## Gesprächsverlauf"
    hist_idx = system_context.find(history_marker)
    if hist_idx >= 0:
        hist_tail = system_context[hist_idx:]
        for stop_marker in ("## Aktueller Editor-Code", "ERINNERUNG:"):
            stop_idx = hist_tail.find(stop_marker)
            if stop_idx >= 0:
                hist_tail = hist_tail[:stop_idx]
        lower_hist = hist_tail.lower()
        if (
            QUESTIONS_START_MARKER.lower() in lower_hist
            or "answers:" in lower_hist
            or "antworten:" in lower_hist
        ):
            return True
    return False


def _is_vague_prompt(prompt: str, numbers: list[str]) -> bool:
    """Erkennt bewusst vage/unterbestimmte Anfragen ohne konkrete Logik oder Zahlen."""
    if numbers:
        return False
    cleaned = re.sub(r"[?!.,:;]+$", "", " ".join(prompt.lower().split())).strip()
    if not cleaned:
        return False
    if any(kw in cleaned for kw in _SPECIFIC_TASK_KEYWORDS):
        return False
    words = cleaned.split()
    if len(words) > 8:
        return False
    if _VAGUE_EN_RE.match(cleaned) or _VAGUE_DE_RE.match(cleaned):
        return True
    return cleaned in {
        "help me build something",
        "help me code something",
        "hilf mir etwas zu bauen",
        "hilf mir was zu bauen",
        "hilf mir beim programmieren",
        "bau mir was",
        "mach mir was",
        "schreib mir was",
    }


def _extract_current_code_from_context(system_context: str) -> str | None:
    """Liest optional eingebetteten Editor-Code aus dem System-Kontext aus."""
    if not system_context:
        return None
    start_idx = system_context.find(CURRENT_CODE_START_MARKER)
    if start_idx < 0:
        return None
    after_start = start_idx + len(CURRENT_CODE_START_MARKER)
    end_idx = system_context.find(CURRENT_CODE_END_MARKER, after_start)
    if end_idx < 0:
        return None
    snippet = system_context[after_start:end_idx].strip()
    return snippet or None


def _split_leading_imports(code: str) -> tuple[list[str], list[str]]:
    """Trennt führende Modul-Imports (`J1`/`J2`) vom ausführbaren Hauptteil."""
    imports: list[str] = []
    body: list[str] = []
    in_header = True
    for line in code.splitlines():
        stripped = line.strip()
        if in_header and (stripped.startswith("J1(") or stripped.startswith("J2(")):
            imports.append(line)
        else:
            if stripped and not stripped.startswith("#"):
                in_header = False
            body.append(line)
    return imports, body


def _count_braces_outside_strings(line: str) -> tuple[int, int]:
    """Zählt `{` und `}` außerhalb von `N"..."`-Strings und `#`-Kommentaren."""
    opens = 0
    closes = 0
    in_str = False
    i = 0
    length = len(line)
    while i < length:
        ch = line[i]
        if in_str:
            if ch == "\\" and i + 1 < length:
                i += 2
                continue
            if ch == '"':
                in_str = False
        else:
            if ch == "#":
                break
            if ch == "N" and i + 1 < length and line[i + 1] == '"':
                in_str = True
                i += 2
                continue
            if ch == "{":
                opens += 1
            elif ch == "}":
                closes += 1
        i += 1
    return opens, closes


def _split_java_top_level_decls(code: str) -> tuple[list[str], list[str]]:
    """Trennt Java-Top-Level-Deklarationen (`A1`/`A2`/`A3`, `M1`, `E1`) vom `main`-Teil."""
    top_decls: list[str] = []
    body: list[str] = []
    in_top_decl = False
    brace_depth = 0
    for line in code.splitlines():
        stripped = line.strip()
        opens, closes = _count_braces_outside_strings(line)
        if in_top_decl:
            top_decls.append(line)
            brace_depth += opens - closes
            if brace_depth <= 0:
                in_top_decl = False
                brace_depth = 0
            continue
        if stripped.startswith(("A1(", "A2(", "A3(")):
            top_decls.append(line)
            continue
        if re.match(r"^(?:M1|E1)\s*\(", stripped):
            top_decls.append(line)
            brace_depth = opens - closes
            if brace_depth > 0:
                in_top_decl = True
            continue
        body.append(line)
    return top_decls, body


def _indent_lines(lines: list[str], spaces: int = 4) -> str:
    pad = " " * spaces
    return "\n".join(f"{pad}{line}" if line.strip() else "" for line in lines)


def _clamp_int(raw_numbers: list[str], *, default: int, minimum: int, maximum: int, index: int = 0) -> int:
    if not raw_numbers:
        return default
    try:
        candidate = int(float(raw_numbers[index]))
        if minimum <= candidate <= maximum:
            return candidate
    except (ValueError, IndexError):
        return default
    return default


class MockAIProvider:
    """Deterministischer Offline-Mock-Provider für Tests, Demos und Betrieb ohne KI-Backend.

    Erzeugt ausschließlich gültigen, kompakten `v0.1.1`-Qodely-Cheap-Code für
    Python-, JavaScript- und Java-Modus inklusive kontextbewusster Folge-Aktionen.
    """

    name: str = "mock"

    def _handle_followup_on_current_code(
        self,
        lower: str,
        current_code: str,
        *,
        mode: str,
    ) -> str | None:
        """Baut bei kontextbezogenen Folgeanweisungen gezielt auf `current_code` auf."""
        is_js = mode == "javascript"
        is_java = mode == "java"

        # 1. Fehlerbehandlung um bestehenden Code legen
        if any(
            kw in lower
            for kw in (
                "fehlerbehandlung",
                "absichern",
                "try",
                "except",
                "catch",
                "exception",
                "error handling",
            )
        ):
            if is_java:
                top_decls, body = _split_java_top_level_decls(current_code)
            else:
                top_decls, body = _split_leading_imports(current_code)
            if not any(line.strip() and not line.strip().startswith("#") for line in body):
                return None
            prefix = ("\n".join(top_decls) + "\n") if top_decls else ""
            indented = _indent_lines(body)
            if is_java:
                return (
                    f"{prefix}# Bestehender Code mit Fehlerbehandlung (try / catch / finally)\n"
                    "I1{\n"
                    f"{indented}\n"
                    "} I2(err){\n"
                    '    F4(N"Fehler abgefangen: {err.getMessage()}")\n'
                    "} I3{\n"
                    '    F1(N"Ausfuehrung abgeschlossen.")\n'
                    "}"
                )
            if is_js:
                return (
                    f"{prefix}# Bestehender Code mit Fehlerbehandlung (try / catch / finally)\n"
                    "I1{\n"
                    f"{indented}\n"
                    "} I2(err){\n"
                    '    F2(N"Fehler abgefangen: {err.message}")\n'
                    "} I3{\n"
                    '    F1(N"Ausfuehrung abgeschlossen.")\n'
                    "}"
                )
            return (
                f"{prefix}# Bestehender Code mit Fehlerbehandlung (try / except / finally)\n"
                "I1{\n"
                f"{indented}\n"
                "} I2(Exception, err){\n"
                '    F1(N"Fehler abgefangen: {err}")\n'
                "} I3{\n"
                '    F1(N"Ausfuehrung abgeschlossen.")\n'
                "}"
            )

        # 2. Bestehenden Code in eine Funktion kapseln
        if any(
            kw in lower
            for kw in (
                "funktion daraus",
                "eine funktion",
                "als funktion",
                "in funktion",
                "kapsel",
                "wrap in function",
                "make a function",
            )
        ):
            if is_java:
                top_decls, body = _split_java_top_level_decls(current_code)
            else:
                top_decls, body = _split_leading_imports(current_code)
            if not any(line.strip() and not line.strip().startswith("#") for line in body):
                return None
            prefix = ("\n".join(top_decls) + "\n") if top_decls else ""
            indented = _indent_lines(body)
            return (
                f"{prefix}# Bestehender Code in Funktion gekapselt\n"
                "E1(ausfuehren){\n"
                f"{indented}\n"
                "}\n"
                "ausfuehren()"
            )

        # 3. Bestehenden Code erweitern / Logging oder Ausgabe hinzufügen
        if any(
            kw in lower
            for kw in (
                "erweitere",
                "erweitern",
                "ergänze",
                "ergaenze",
                "füge",
                "fuege",
                "hinzu",
                "extend",
                "kommentar",
                "logging",
                "statusmeldung",
            )
        ):
            cleaned_base = current_code.rstrip()
            if "kommentar" in lower:
                return (
                    "# Dokumentierter und erweiterter Qodely-Cheap-Code\n"
                    f"{cleaned_base}\n"
                    "# Abschlussstatus ausgeben\n"
                    'F1(N"Fertig.")'
                )
            return (
                f"{cleaned_base}\n"
                "# Erweiterung\n"
                'F1(N"Erweiterung erfolgreich ausgefuehrt.")'
            )

        return None

    def _build_clarifying_questions(self, lower: str, *, ui_language: str) -> str:
        """Erzeugt sprachreine Klärungsfragen (strikt EN oder strikt DE) für vage Prompts."""
        is_game = any(kw in lower for kw in ("game", "spiel"))
        if ui_language == "de":
            if is_game:
                lines = [
                    QUESTIONS_START_MARKER,
                    "1. Welche Art von Spiel soll erstellt werden? | Zahlenraten | Wissensquiz | Textabenteuer",
                    "2. Wie sollen die Runden oder Punkte ablaufen? | 3 Runden | 5 Runden | Zielpunktzahl",
                    "3. Wie soll das Ergebnis ausgegeben werden? | Konsolenausgabe | Kurze Zusammenfassung",
                    QUESTIONS_END_MARKER,
                ]
            else:
                lines = [
                    QUESTIONS_START_MARKER,
                    "1. Welche Hauptaufgabe soll das Programm erfüllen? | Zahlenrechner | Aufgabenliste | Textverarbeitung",
                    "2. Mit welchen Eingabedaten soll gearbeitet werden? | Beispielwerte | Zahlenliste | Datensätze",
                    "3. Welches Ausgabeformat soll verwendet werden? | Konsole | JSON | Übersichtstabelle",
                    QUESTIONS_END_MARKER,
                ]
            return "\n".join(lines)

        if is_game:
            lines = [
                QUESTIONS_START_MARKER,
                "1. What kind of game would you like to build? | Number guessing | Quiz | Text adventure",
                "2. How should rounds or scoring work? | 3 rounds | 5 rounds | Score target",
                "3. Which output format do you prefer? | Console text | Compact summary",
                QUESTIONS_END_MARKER,
            ]
        else:
            lines = [
                QUESTIONS_START_MARKER,
                "1. What main task should the program perform? | Data calculator | Task tracker | Text utility",
                "2. Which input data should it work with? | Sample values | Number list | Key-value records",
                "3. Which output format do you prefer? | Console | JSON | Summary table",
                QUESTIONS_END_MARKER,
            ]
        return "\n".join(lines)

    def generate_qodely_code(
        self,
        prompt: str,
        system_context: str,
        *,
        model: str | None = None,
    ) -> str:
        """Erzeugt deterministisch gültigen, kompakten v0.1.1-Code passend zu Prompt & Modus."""
        _ = model
        text = prompt.strip()
        lower = text.lower()
        numbers = _extract_numbers(text)
        mode = _detect_mode_from_context(system_context)
        is_js = mode == "javascript"
        is_java = mode == "java"
        current_code = _extract_current_code_from_context(system_context)

        # 0. Kontextbewusste Folge-Aktionen auf vorhandenem Editor-Code
        if current_code:
            followup = self._handle_followup_on_current_code(
                lower,
                current_code,
                mode=mode,
            )
            if followup is not None:
                return followup

        # 0b. Klärungsfragen bei bewusst vagen/unterbestimmten Prompts (nur wenn explizit erlaubt)
        if (
            ALLOW_QUESTIONS_MARKER in system_context
            and not _has_clarifying_answers_or_history(text, system_context)
            and _is_vague_prompt(text, numbers)
        ):
            ui_lang = _detect_ui_language_from_context(system_context)
            return self._build_clarifying_questions(lower, ui_language=ui_lang)

        # 1. Fehlerbehandlung / try-except / try-catch
        if any(
            kw in lower
            for kw in (
                "try",
                "except",
                "catch",
                "fehlerbehandlung",
                "ausnahme",
                "exception",
                "division durch null",
                "zero division",
                "zerodivision",
            )
        ):
            if is_java:
                return (
                    "# Fehlerbehandlung mit try / catch / finally\n"
                    "B2(zaehler, 10)\n"
                    "B2(nenner, 0)\n"
                    "I1{\n"
                    "    C1(nenner == 0){\n"
                    '        I4(ArithmeticException, N"Division durch Null")\n'
                    "    }\n"
                    "    B2(ergebnis, zaehler / nenner)\n"
                    '    F1(N"Ergebnis: {ergebnis}")\n'
                    "} I2(err){\n"
                    '    F4(N"Fehler abgefangen: {err.getMessage()}")\n'
                    "} I3{\n"
                    '    F1(N"Pruefung abgeschlossen.")\n'
                    "}"
                )
            if is_js:
                return (
                    "# Fehlerbehandlung mit try / catch / finally\n"
                    "B2(zaehler, 10)\n"
                    "B2(nenner, 0)\n"
                    "I1{\n"
                    "    C1(nenner == 0){\n"
                    '        I4(N"Division durch Null")\n'
                    "    }\n"
                    "    B2(ergebnis, zaehler / nenner)\n"
                    '    F1(N"Ergebnis: {ergebnis}")\n'
                    "} I2(err){\n"
                    '    F2(N"Fehler abgefangen: {err.message}")\n'
                    "} I3{\n"
                    '    F1(N"Pruefung abgeschlossen.")\n'
                    "}"
                )
            return (
                "# Fehlerbehandlung mit try / except / finally\n"
                "B1(zaehler, 10)\n"
                "B1(nenner, 0)\n"
                "I1{\n"
                "    B1(ergebnis, zaehler / nenner)\n"
                '    F1(N"Ergebnis: {ergebnis}")\n'
                "} I2(ZeroDivisionError, err){\n"
                '    F1(N"Fehler abgefangen: {err}")\n'
                "} I3{\n"
                '    F1(N"Pruefung abgeschlossen.")\n'
                "}"
            )

        # 2a. OOP — Konto / Bankkonto mit Auto-Konstruktor (M1)
        if any(kw in lower for kw in ("konto", "bank", "account", "einzahl", "abheb")):
            start = numbers[0] if len(numbers) >= 1 else "100"
            ein = numbers[1] if len(numbers) >= 2 else "50"
            aus = numbers[2] if len(numbers) >= 3 else "30"
            add_op = "B4" if is_java else ("B3" if is_js else "B2")
            sub_op = "B5" if is_java else ("B4" if is_js else "B3")
            decl = "B2" if (is_js or is_java) else "B1"
            ctor = f'M2(Konto, N"Ada", {start})' if is_java else f'Konto(N"Ada", {start})'
            return (
                "# Klasse Konto mit Auto-Konstruktor\n"
                "M1(Konto, inhaber, stand){\n"
                "    E1(einzahlen, betrag){\n"
                f"        {add_op}(self.stand, betrag)\n"
                "        E2(self.stand)\n"
                "    }\n"
                "    E1(abheben, betrag){\n"
                "        C1(betrag <= self.stand){\n"
                f"            {sub_op}(self.stand, betrag)\n"
                "        }\n"
                "        E2(self.stand)\n"
                "    }\n"
                "}\n"
                f"{decl}(k, {ctor})\n"
                f"k.einzahlen({ein})\n"
                f"k.abheben({aus})\n"
                'F1(N"{k.inhaber}: {k.stand} EUR")'
            )

        # 2b. OOP — Auto / Fahrzeug mit Auto-Konstruktor (M1)
        if any(kw in lower for kw in ("auto", "fahrzeug", "car", "geschwindigkeit")):
            add_op = "B4" if is_java else ("B3" if is_js else "B2")
            sub_op = "B5" if is_java else ("B4" if is_js else "B3")
            assign_op = "B3" if is_java else "B1"
            decl = "B2" if (is_js or is_java) else "B1"
            ctor = 'M2(Auto, N"Qodely GT", 50)' if is_java else 'Auto(N"Qodely GT", 50)'
            return (
                "# Klasse Auto mit Auto-Konstruktor\n"
                "M1(Auto, marke, tempo){\n"
                "    E1(beschleunigen, delta){\n"
                f"        {add_op}(self.tempo, delta)\n"
                "        E2(self.tempo)\n"
                "    }\n"
                "    E1(bremsen, delta){\n"
                "        C1(delta >= self.tempo){\n"
                f"            {assign_op}(self.tempo, 0)\n"
                "        } C3{\n"
                f"            {sub_op}(self.tempo, delta)\n"
                "        }\n"
                "        E2(self.tempo)\n"
                "    }\n"
                "}\n"
                f"{decl}(wagen, {ctor})\n"
                "wagen.beschleunigen(30)\n"
                "wagen.bremsen(15)\n"
                'F1(N"{wagen.marke}: {wagen.tempo} km/h")'
            )

        # 2c. OOP — Klasse / Rechner (kompakte v0.1.1-Syntax mit Auto-Konstruktor)
        if any(
            kw in lower
            for kw in ("klasse", "class", "rechner", "calculator", "objekt", "oop")
        ):
            add_op = "B4" if is_java else ("B3" if is_js else "B2")
            mul_op = "B6" if is_java else ("B5" if is_js else "B4")
            decl = "B2" if (is_js or is_java) else "B1"
            ctor = "M2(Rechner, 10)" if is_java else "Rechner(10)"
            return (
                "# Klasse Rechner mit Auto-Konstruktor und Methoden\n"
                "M1(Rechner, wert){\n"
                "    E1(addiere, betrag){\n"
                f"        {add_op}(self.wert, betrag)\n"
                "        E2(self.wert)\n"
                "    }\n"
                "    E1(multipliziere, faktor){\n"
                f"        {mul_op}(self.wert, faktor)\n"
                "        E2(self.wert)\n"
                "    }\n"
                "}\n"
                f"{decl}(rechner, {ctor})\n"
                f"{decl}(nach_plus, rechner.addiere(5))\n"
                f"{decl}(endergebnis, rechner.multipliziere(2))\n"
                'F1(N"Nach Addition: {nach_plus}")\n'
                'F1(N"Endergebnis: {endergebnis}")'
            )

        # 3. Primzahlen
        if any(kw in lower for kw in ("primzahl", "prime")):
            limit = _clamp_int(numbers, default=30, minimum=2, maximum=200)
            if is_java:
                return (
                    f"# Primzahlen bis {limit} berechnen\n"
                    "E1(ist_prim, n){\n"
                    "    C1(n < 2){\n"
                    "        E2(False)\n"
                    "    }\n"
                    "    B1(t, 2)\n"
                    "    D3(t * t <= n){\n"
                    "        C1(n % t == 0){\n"
                    "            E2(False)\n"
                    "        }\n"
                    "        B4(t, 1)\n"
                    "    }\n"
                    "    E2(True)\n"
                    "}\n"
                    "B2(primzahlen, G1())\n"
                    f"D1(x, 2, {limit + 1})" "{\n"
                    "    C1(ist_prim(x)){\n"
                    "        G4(primzahlen, x)\n"
                    "    }\n"
                    "}\n"
                    f'F1(N"Primzahlen bis {limit}: {{primzahlen}}")'
                )
            push_cmd = "G7" if is_js else "G9"
            decl = "B2" if is_js else "B1"
            return (
                f"# Primzahlen bis {limit} berechnen\n"
                "E1(ist_prim, n){\n"
                "    C1(n < 2){\n"
                "        E2(False)\n"
                "    }\n"
                "    B1(t, 2)\n"
                "    D2(t * t <= n){\n"
                "        C1(n % t == 0){\n"
                "            E2(False)\n"
                "        }\n"
                f"        {'B3' if is_js else 'B2'}(t, 1)\n"
                "    }\n"
                "    E2(True)\n"
                "}\n"
                f"{decl}(primzahlen, G1())\n"
                f"D1(x, D3(2, {limit + 1}))" "{\n"
                "    C1(ist_prim(x)){\n"
                f"        {push_cmd}(primzahlen, x)\n"
                "    }\n"
                "}\n"
                + (
                    'F1(N"Primzahlen bis ' + str(limit) + ': {A4(primzahlen)}")'
                    if is_js
                    else f'F1(N"Primzahlen bis {limit}: {{primzahlen}}")'
                )
            )

        # 4. Fibonacci
        if any(kw in lower for kw in ("fibonacci", "fib")):
            count = _clamp_int(numbers, default=10, minimum=1, maximum=30)
            if is_java:
                return (
                    f"# Erste {count} Fibonacci-Zahlen berechnen\n"
                    "E1(fibonacci, n){\n"
                    "    B1(folge, G1())\n"
                    "    B1(a, 0)\n"
                    "    B1(b, 1)\n"
                    "    D1(i, n){\n"
                    "        G4(folge, a)\n"
                    "        B1(naechste, a + b)\n"
                    "        B3(a, b)\n"
                    "        B3(b, naechste)\n"
                    "    }\n"
                    "    E2(folge)\n"
                    "}\n"
                    f"B2(werte, fibonacci({count}))\n"
                    'F1(N"Fibonacci: {werte}")'
                )
            push_cmd = "G7" if is_js else "G9"
            decl = "B2" if is_js else "B1"
            return (
                f"# Erste {count} Fibonacci-Zahlen berechnen\n"
                "E1(fibonacci, n){\n"
                "    B1(folge, G1())\n"
                "    B1(a, 0)\n"
                "    B1(b, 1)\n"
                "    D1(i, D3(n)){\n"
                f"        {push_cmd}(folge, a)\n"
                "        B1(naechste, a + b)\n"
                "        B1(a, b)\n"
                "        B1(b, naechste)\n"
                "    }\n"
                "    E2(folge)\n"
                "}\n"
                f"{decl}(werte, fibonacci({count}))\n"
                + (
                    'F1(N"Fibonacci: {A4(werte)}")'
                    if is_js
                    else 'F1(N"Fibonacci: {werte}")'
                )
            )

        # 5. Fakultät
        if any(kw in lower for kw in ("fakultät", "fakultaet", "factorial")):
            target_n = _clamp_int(numbers, default=5, minimum=0, maximum=12)
            if is_java:
                return (
                    "# Fakultaet als Funktion berechnen\n"
                    "E1(fakultaet, n){\n"
                    "    B1(ergebnis, 1)\n"
                    "    D1(i, 1, n + 1){\n"
                    "        B6(ergebnis, i)\n"
                    "    }\n"
                    "    E2(ergebnis)\n"
                    "}\n"
                    f"B2(n, {target_n})\n"
                    'F1(N"Fakultaet von {n} ist {fakultaet(n)}")'
                )
            mul_op = "B5" if is_js else "B4"
            decl = "B2" if is_js else "B1"
            return (
                "# Fakultaet als Funktion berechnen\n"
                "E1(fakultaet, n){\n"
                "    B1(ergebnis, 1)\n"
                "    D1(i, D3(1, n + 1)){\n"
                f"        {mul_op}(ergebnis, i)\n"
                "    }\n"
                "    E2(ergebnis)\n"
                "}\n"
                f"{decl}(n, {target_n})\n"
                'F1(N"Fakultaet von {n} ist {fakultaet(n)}")'
            )

        # 6. Wörterbuch / JSON / Datensatz / Map
        if any(
            kw in lower
            for kw in (
                "wörterbuch",
                "woerterbuch",
                "dict",
                "dictionary",
                "json",
                "datensatz",
                "datensätze",
                "datensaetze",
                "schlüssel",
                "schluessel",
                "hashmap",
            )
        ):
            if is_java:
                return (
                    "# Datensatz als Map erstellen und ausgeben\n"
                    'B2(datensatz, G2(N"name", N"Ada", N"sprache", N"Qodely-Cheap", N"punkte", 98))\n'
                    'F1(N"Schluessel: {G14(datensatz)}")\n'
                    'F1(N"Datensatz: {datensatz}")'
                )
            if is_js:
                return (
                    "# Datensatz als Objekt erstellen und als JSON ausgeben\n"
                    'B2(datensatz, G2(N"name", N"Ada", N"sprache", N"Qodely-Cheap", N"punkte", 98))\n'
                    'F1(N"Schluessel: {A4(G11(datensatz))}")\n'
                    'F1(N"JSON: {A4(datensatz)}")'
                )
            return (
                "# Woerterbuch erstellen und als JSON ausgeben\n"
                "J1(json)\n"
                'B1(datensatz, G2(N"name", N"Ada", N"sprache", N"Qodely-Cheap", N"punkte", 98))\n'
                'B1(besitzer, G5(datensatz, N"name"))\n'
                'F1(N"Name: {besitzer}")\n'
                'F1(N"JSON: {json.dumps(datensatz)}")'
            )

        # 7. Liste / Array / Sortieren / Filtern / Durchschnitt / Statistik
        if any(
            kw in lower
            for kw in (
                "liste",
                "list",
                "array",
                "sortier",
                "sort",
                "filter",
                "durchschnitt",
                "mittelwert",
                "statistik",
                "average",
                "mean",
            )
        ):
            items = ", ".join(numbers[:6]) if len(numbers) >= 2 else "42, 7, 19, 3, 25"
            if is_java:
                return (
                    "# ArrayList sortieren, filtern und Durchschnitt berechnen\n"
                    f"B2(zahlen, G1({items}))\n"
                    "G10(zahlen)\n"
                    "B2(gefiltert, G12(zahlen, E4(x, x >= 10)))\n"
                    "B1(summe, 0)\n"
                    "D2(z, zahlen){\n"
                    "    B4(summe, z)\n"
                    "}\n"
                    "B2(durchschnitt, B9(summe, double) / G8(zahlen))\n"
                    'F1(N"Sortiert: {zahlen}")\n'
                    'F1(N"Gefiltert (>=10): {gefiltert}")\n'
                    'F1(N"Summe: {summe}")\n'
                    'F1(N"Durchschnitt: {durchschnitt}")'
                )
            if is_js:
                return (
                    "# Array filtern, summieren und Durchschnitt berechnen\n"
                    f"B2(zahlen, G1({items}))\n"
                    "B2(gefiltert, G10(zahlen, E4(x, x >= 10)))\n"
                    "B1(summe, 0)\n"
                    "D1(z, zahlen){\n"
                    "    B3(summe, z)\n"
                    "}\n"
                    "B2(durchschnitt, K8((summe / G6(zahlen)) * 100) / 100)\n"
                    'F1(N"Gefiltert (>=10): {A4(gefiltert)}")\n'
                    'F1(N"Summe: {summe}")\n'
                    'F1(N"Durchschnitt: {durchschnitt}")'
                )
            if "filter" in lower:
                return (
                    "# Liste filtern, sortieren und Durchschnitt berechnen\n"
                    f"B1(zahlen, G1({items}))\n"
                    "B1(sortiert, G13(zahlen))\n"
                    "B1(gefiltert, G1())\n"
                    "D1(z, sortiert){\n"
                    "    C1(z >= 10){\n"
                    "        G9(gefiltert, z)\n"
                    "    }\n"
                    "}\n"
                    "B1(summe, K16(zahlen))\n"
                    "B1(durchschnitt, summe / G8(zahlen))\n"
                    'F1(N"Sortiert: {sortiert}")\n'
                    'F1(N"Gefiltert (>=10): {gefiltert}")\n'
                    'F1(N"Durchschnitt: {K10(durchschnitt, 2)}")'
                )
            return (
                "# Liste sortieren und Durchschnitt berechnen\n"
                f"B1(zahlen, G1({items}))\n"
                "B1(sortiert, G13(zahlen))\n"
                "B1(summe, K16(zahlen))\n"
                "B1(durchschnitt, summe / G8(zahlen))\n"
                'F1(N"Sortiert: {sortiert}")\n'
                'F1(N"Summe: {summe}")\n'
                'F1(N"Durchschnitt: {K10(durchschnitt, 2)}")'
            )

        # 7b. Mathematik (Wurzel, Potenz, Betrag, Math)
        if is_java and any(
            kw in lower
            for kw in ("wurzel", "sqrt", "potenz", "pow", "mathematik", "math", "betrag")
        ):
            val = numbers[0] if numbers else "16"
            return (
                "# Mathematik-Operationen mit java.lang.Math\n"
                f"B2(wert, {val})\n"
                "B2(betrag, K1(wert))\n"
                "B2(wurzel, K5(betrag))\n"
                "B2(quadrat, K6(betrag, 2))\n"
                'F1(N"Wert: {wert}, Wurzel: {wurzel}, Quadrat: {quadrat}")'
            )

        # 8. Gerade / ungerade Bedingung
        if any(
            kw in lower
            for kw in ("gerade", "ungerade", "even", "odd", "bedingung", "if-else", "if else")
        ):
            num = numbers[0] if numbers else "8"
            decl = "B2" if (is_js or is_java) else "B1"
            return (
                "# Pruefung auf gerade oder ungerade Zahl\n"
                f"{decl}(zahl, {num})\n"
                "C1(zahl % 2 == 0){\n"
                '    F1(N"{zahl} ist gerade.")\n'
                "} C3{\n"
                '    F1(N"{zahl} ist ungerade.")\n'
                "}"
            )

        # 9. Schleife / Zählen / Summe 1..n
        if any(
            kw in lower
            for kw in (
                "schleife",
                "loop",
                "zähl",
                "zaehl",
                "count",
                "1..",
                "1 bis",
                "1 to",
                "for-schleife",
                "while",
            )
        ):
            limit = _clamp_int(numbers, default=10, minimum=1, maximum=1000, index=-1)
            if is_java:
                return (
                    f"# Schleife: Zahlen 1 bis {limit} aufsummieren\n"
                    "B1(summe, 0)\n"
                    f"D1(i, 1, {limit + 1})" "{\n"
                    "    B4(summe, i)\n"
                    "}\n"
                    f'F1(N"Summe von 1 bis {limit}: {{summe}}")'
                )
            add_op = "B3" if is_js else "B2"
            return (
                f"# Schleife: Zahlen 1 bis {limit} aufsummieren\n"
                "B1(summe, 0)\n"
                f"D1(i, D3(1, {limit + 1}))" "{\n"
                f"    {add_op}(summe, i)\n"
                "}\n"
                f'F1(N"Summe von 1 bis {limit}: {{summe}}")'
            )

        # 10. Allgemeine Funktion
        if any(kw in lower for kw in ("funktion", "function", "definiere", "define")):
            a_val = numbers[0] if len(numbers) >= 1 else "6"
            b_val = numbers[1] if len(numbers) >= 2 else "4"
            decl = "B2" if (is_js or is_java) else "B1"
            return (
                "# Funktion definieren und aufrufen\n"
                "E1(berechne, a, b){\n"
                "    E2(a + b)\n"
                "}\n"
                f"{decl}(ergebnis, berechne({a_val}, {b_val}))\n"
                'F1(N"Ergebnis: {ergebnis}")'
            )

        # 11. Grundrechenarten (Addition, Subtraktion, Multiplikation, Division)
        if any(
            kw in lower
            for kw in (
                "addier",
                "add ",
                "addition",
                "subtrah",
                "minus",
                "multipliz",
                "produkt",
                "divid",
                "geteilt",
                "zwei zahlen",
                "two numbers",
                "plus",
                "summe",
                "sum ",
                "berechne",
            )
        ):
            first = numbers[0] if len(numbers) >= 1 else "12"
            second = numbers[1] if len(numbers) >= 2 else "8"
            decl = "B2" if (is_js or is_java) else "B1"
            if any(kw in lower for kw in ("subtrah", "minus", "differenz")):
                op, var_name, label = "-", "differenz", "Differenz"
            elif any(kw in lower for kw in ("multipliz", "produkt", "mal")):
                op, var_name, label = "*", "produkt", "Produkt"
            elif any(kw in lower for kw in ("divid", "geteilt", "quotient")):
                if second in ("0", "0.0"):
                    second = "2"
                op, var_name, label = "/", "quotient", "Quotient"
            else:
                op, var_name, label = "+", "summe", "Summe"
            return (
                f"# Grundrechenart: {label} berechnen\n"
                f"{decl}(a, {first})\n"
                f"{decl}(b, {second})\n"
                f"{decl}({var_name}, a {op} b)\n"
                f'F1(N"{label}: {{{var_name}}}")'
            )

        # 12. Hallo Welt / Begrüßung
        if any(
            kw in lower
            for kw in ("hallo", "hello", "begrüß", "begruess", "greet", "willkommen", "welcome")
        ):
            decl = "B2" if (is_js or is_java) else "B1"
            return (
                "# Begruessung ausgeben\n"
                f'{decl}(name, N"Welt")\n'
                'F1(N"Hallo, {name}!")'
            )

        # 13. Sauberer Standard-Fallback
        safe_summary = _sanitize_comment_line(text)
        if is_java:
            return (
                f"# Qodely-Cheap-Programm fuer: {safe_summary}\n"
                'B2(titel, N"Qodely-Cheap AI Mode")\n'
                "B2(werte, G1(1, 2, 3, 4))\n"
                "B1(gesamt, 0)\n"
                "D2(w, werte){\n"
                "    B4(gesamt, w)\n"
                "}\n"
                'F1(N"{titel}: Summe = {gesamt}")'
            )
        if is_js:
            return (
                f"# Qodely-Cheap-Programm fuer: {safe_summary}\n"
                'B2(titel, N"Qodely-Cheap AI Mode")\n'
                "B2(werte, G1(1, 2, 3, 4))\n"
                "B1(gesamt, 0)\n"
                "D1(w, werte){\n"
                "    B3(gesamt, w)\n"
                "}\n"
                'F1(N"{titel}: Summe = {gesamt}")'
            )
        return (
            f"# Qodely-Cheap-Programm fuer: {safe_summary}\n"
            'B1(titel, N"Qodely-Cheap AI Mode")\n'
            "B1(werte, G1(1, 2, 3, 4))\n"
            "B1(gesamt, K16(werte))\n"
            'F1(N"{titel}: Summe = {gesamt}")'
        )

    def check_connection(self) -> tuple[bool, str]:
        """Der Offline-Mock-Provider ist immer lokal einsatzbereit."""
        return (
            True,
            "Offline-Mock-Provider ist bereit (deterministischer Modus ohne externe KI-Verbindung).",
        )


class OllamaProvider:
    """Lokaler Ollama-Provider über die Python-Standardbibliothek (`urllib.request`)."""

    name: str = "ollama"

    def __init__(
        self,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        model: str = DEFAULT_OLLAMA_MODEL,
        timeout_seconds: float = 30.0,
        temperature: float = 0.0,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/") or DEFAULT_OLLAMA_BASE_URL
        self.model = model.strip() or DEFAULT_OLLAMA_MODEL
        self.timeout_seconds = float(timeout_seconds)
        self.temperature = float(temperature)

    def generate_qodely_code(
        self,
        prompt: str,
        system_context: str,
        *,
        model: str | None = None,
    ) -> str:
        """Sendet eine Chat-Anfrage an `{base_url}/api/chat` und liefert die Modellantwort."""
        active_model = (model or self.model).strip() or self.model
        endpoint = f"{self.base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": active_model,
            "stream": False,
            "options": {"temperature": self.temperature},
            "messages": [
                {"role": "system", "content": system_context},
                {"role": "user", "content": prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            endpoint,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urllib_request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
        except urllib_error.HTTPError as exc:
            body_preview = exc.read().decode("utf-8", errors="replace")[:300]
            raise AIProviderError(
                _mask_message(
                    f"Ollama-Anfrage fehlgeschlagen (HTTP {exc.code}) unter {endpoint}: "
                    f"{body_preview or exc.reason}"
                )
            ) from exc
        except (urllib_error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise AIProviderError(
                _mask_message(
                    f"Ollama ist unter {self.base_url} nicht erreichbar ({reason}). "
                    "Stelle sicher, dass Ollama lokal läuft (z. B. `ollama serve`), oder nutze den Human Mode."
                )
            ) from exc

        try:
            parsed = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise AIProviderError(
                f"Ungültige JSON-Antwort von Ollama unter {endpoint}."
            ) from exc

        if not isinstance(parsed, dict):
            raise AIProviderError("Unerwartetes Antwortformat von Ollama (kein JSON-Objekt).")

        if "error" in parsed and parsed["error"]:
            raise AIProviderError(
                _mask_message(f"Ollama meldete einen Fehler: {parsed['error']}")
            )

        message_obj = parsed.get("message")
        if isinstance(message_obj, dict) and isinstance(message_obj.get("content"), str):
            return message_obj["content"]

        if isinstance(parsed.get("response"), str):
            return parsed["response"]

        raise AIProviderError(
            "Ollama-Antwort enthielt keinen gültigen Textinhalt (`message.content`)."
        )

    def check_connection(self) -> tuple[bool, str]:
        """Prüft `GET {base_url}/api/tags` und liefert eine klare Statusmeldung."""
        endpoint = f"{self.base_url}/api/tags"
        req = urllib_request.Request(
            endpoint,
            headers={"Accept": "application/json"},
            method="GET",
        )
        check_timeout = min(self.timeout_seconds, 5.0)
        try:
            with urllib_request.urlopen(req, timeout=check_timeout) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
        except urllib_error.HTTPError as exc:
            return (
                False,
                _mask_message(
                    f"Ollama antwortete mit HTTP {exc.code} unter {endpoint} ({exc.reason})."
                ),
            )
        except (urllib_error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            return (
                False,
                _mask_message(
                    f"Keine Verbindung zu Ollama unter {self.base_url} ({reason}). "
                    "Läuft der lokale Ollama-Dienst (`ollama serve`)?"
                ),
            )

        try:
            parsed = json.loads(raw_body)
        except json.JSONDecodeError:
            return (
                False,
                f"Antwort unter {endpoint} ist kein gültiges Ollama-JSON.",
            )

        models_raw = parsed.get("models", []) if isinstance(parsed, dict) else []
        model_names = [
            str(item.get("name", ""))
            for item in models_raw
            if isinstance(item, dict) and item.get("name")
        ]
        if self.model in model_names:
            return (
                True,
                f"Ollama erreichbar unter {self.base_url} (Modell '{self.model}' verfügbar, "
                f"{len(model_names)} Modelle installiert).",
            )
        return (
            True,
            f"Ollama erreichbar unter {self.base_url} ({len(model_names)} Modelle installiert; "
            f"Zielmodell '{self.model}' ggf. noch mit `ollama pull {self.model}` laden).",
        )


class OpenAICompatibleAPIProvider:
    """OpenAI-kompatibler HTTP-API-Provider über `urllib.request` ohne Hardcoded-Keys."""

    name: str = "api"

    def __init__(
        self,
        base_url: str = DEFAULT_API_BASE_URL,
        model: str = DEFAULT_API_MODEL,
        api_key: str | None = None,
        api_key_env: str = DEFAULT_API_KEY_ENV,
        timeout_seconds: float = 30.0,
        temperature: float = 0.0,
        provider_name: str = "api",
        require_api_key: bool = True,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.name = provider_name.strip().lower() or "api"
        self.base_url = base_url.strip().rstrip("/") or DEFAULT_API_BASE_URL
        self.model = model.strip() or DEFAULT_API_MODEL
        self._api_key = api_key.strip() if isinstance(api_key, str) and api_key.strip() else None
        self.api_key_env = api_key_env.strip() or DEFAULT_API_KEY_ENV
        self.timeout_seconds = float(timeout_seconds)
        self.temperature = float(temperature)
        self.require_api_key = bool(require_api_key)

        headers: dict[str, str] = {}
        if self.name == "openrouter":
            referer = (
                os.environ.get("OPENROUTER_HTTP_REFERER", "").strip()
                or "https://qodely-cheap.local"
            )
            title = os.environ.get("OPENROUTER_X_TITLE", "").strip() or "Qodely-Cheap"
            headers["HTTP-Referer"] = referer
            headers["X-Title"] = title
        if extra_headers:
            for key, value in extra_headers.items():
                cleaned_key = str(key).strip()
                cleaned_val = str(value).strip()
                if cleaned_key and cleaned_val:
                    headers[cleaned_key] = cleaned_val
        self.extra_headers: dict[str, str] = headers

    def _get_api_key(self) -> str | None:
        if self._api_key:
            return self._api_key
        raw = os.environ.get(self.api_key_env)
        if raw is None:
            return None
        cleaned = raw.strip()
        return cleaned if cleaned else None

    def _missing_key_message(self) -> str:
        return (
            f"Kein API-Schlüssel für Provider '{self.name}' konfiguriert. "
            f"Bitte setze die Umgebungsvariable '{self.api_key_env}' "
            "oder übergib den Schlüssel zur Laufzeit."
        )

    def _build_headers(
        self,
        api_key: str | None,
        *,
        include_content_type: bool = False,
    ) -> dict[str, str]:
        headers: dict[str, str] = {
            "Accept": "application/json",
            "User-Agent": "Qodely-Cheap/1.0",
        }
        if include_content_type:
            headers["Content-Type"] = "application/json"
        for key, value in self.extra_headers.items():
            if key.lower() != "authorization":
                headers[key] = value
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def generate_qodely_code(
        self,
        prompt: str,
        system_context: str,
        *,
        model: str | None = None,
    ) -> str:
        """Sendet eine Chat-Completions-Anfrage an `{base_url}/chat/completions`."""
        api_key = self._get_api_key()
        if self.require_api_key and not api_key:
            raise AIProviderError(self._missing_key_message())

        active_model = (model or self.model).strip() or self.model
        endpoint = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": active_model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system_context},
                {"role": "user", "content": prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            endpoint,
            data=data,
            headers=self._build_headers(api_key, include_content_type=True),
            method="POST",
        )

        try:
            with urllib_request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
        except urllib_error.HTTPError as exc:
            body_preview = exc.read().decode("utf-8", errors="replace")[:300]
            if exc.code in (401, 403):
                raise AIProviderError(
                    _mask_message(
                        f"API-Authentifizierung fehlgeschlagen (HTTP {exc.code}) für Provider '{self.name}'. "
                        f"Bitte prüfe den Schlüssel in '{self.api_key_env}'.",
                        api_key,
                    )
                ) from exc
            raise AIProviderError(
                _mask_message(
                    f"API-Anfrage fehlgeschlagen (HTTP {exc.code}) für Provider '{self.name}' "
                    f"unter {endpoint}: {body_preview or exc.reason}",
                    api_key,
                )
            ) from exc
        except (urllib_error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise AIProviderError(
                _mask_message(
                    f"Verbindung zur API '{self.name}' unter {self.base_url} fehlgeschlagen ({reason}). "
                    "Human Mode bleibt weiterhin vollständig offline nutzbar.",
                    api_key,
                )
            ) from exc

        try:
            parsed = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise AIProviderError(
                _mask_message(f"Ungültige JSON-Antwort von {endpoint}.", api_key)
            ) from exc

        if not isinstance(parsed, dict):
            raise AIProviderError("Unerwartetes API-Antwortformat (kein JSON-Objekt).")

        if "error" in parsed and parsed["error"]:
            raise AIProviderError(
                _mask_message(
                    f"Provider '{self.name}' meldete einen Fehler: {parsed['error']}",
                    api_key,
                )
            )

        choices = parsed.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message_obj = first.get("message")
                if isinstance(message_obj, dict):
                    content = message_obj.get("content")
                    if isinstance(content, str):
                        return content
                    if isinstance(content, list):
                        text_parts = [
                            part.get("text", "")
                            for part in content
                            if isinstance(part, dict) and isinstance(part.get("text"), str)
                        ]
                        if text_parts:
                            return "\n".join(text_parts)

        raise AIProviderError(
            "API-Antwort enthielt kein gültiges `choices[0].message.content`-Feld."
        )

    def check_connection(self) -> tuple[bool, str]:
        """Prüft API-Schlüssel (sofern erforderlich) und Erreichbarkeit über `GET {base_url}/models`."""
        api_key = self._get_api_key()
        if self.require_api_key and not api_key:
            return False, self._missing_key_message()

        endpoint = f"{self.base_url}/models"
        headers = self._build_headers(api_key, include_content_type=False)
        req = urllib_request.Request(
            endpoint,
            headers=headers,
            method="GET",
        )
        check_timeout = min(self.timeout_seconds, 5.0)
        try:
            with urllib_request.urlopen(req, timeout=check_timeout) as resp:
                _ = resp.read(2048)
            if api_key:
                return (
                    True,
                    f"API-Endpunkt '{self.name}' unter {self.base_url} ist erreichbar und authentifiziert (Modell: '{self.model}').",
                )
            return (
                True,
                f"API-Endpunkt '{self.name}' unter {self.base_url} ist ohne API-Schlüssel erreichbar (Modell: '{self.model}').",
            )
        except urllib_error.HTTPError as exc:
            if exc.code in (401, 403):
                return (
                    False,
                    _mask_message(
                        f"API-Authentifizierung fehlgeschlagen (HTTP {exc.code}) für Provider '{self.name}'. "
                        f"Bitte prüfe den Schlüssel in '{self.api_key_env}'.",
                        api_key,
                    ),
                )
            if not self.require_api_key and exc.code in (404, 405):
                # Manche kostenlosen OpenAI-kompatiblen Endpunkte (z. B. FreeLLM)
                # bieten kein GET /models, antworten aber regulär auf der Base-URL / Chat-Route.
                fallback_req = urllib_request.Request(
                    self.base_url,
                    headers=headers,
                    method="GET",
                )
                try:
                    with urllib_request.urlopen(fallback_req, timeout=check_timeout) as resp:
                        _ = resp.read(2048)
                    return (
                        True,
                        f"API-Endpunkt '{self.name}' unter {self.base_url} ist ohne API-Schlüssel erreichbar (Modell: '{self.model}').",
                    )
                except urllib_error.HTTPError as fallback_exc:
                    if fallback_exc.code in (401, 403):
                        return (
                            False,
                            _mask_message(
                                f"API-Authentifizierung fehlgeschlagen (HTTP {fallback_exc.code}) für Provider '{self.name}'. "
                                f"Bitte prüfe den Schlüssel in '{self.api_key_env}'.",
                                api_key,
                            ),
                        )
                    if fallback_exc.code in (404, 405):
                        return (
                            True,
                            f"API-Endpunkt '{self.name}' unter {self.base_url} ist erreichbar "
                            f"('/models' liefert HTTP {exc.code}; Modell: '{self.model}').",
                        )
                    return (
                        False,
                        _mask_message(
                            f"API-Verbindungstest fehlgeschlagen (HTTP {fallback_exc.code}) unter {self.base_url}: {fallback_exc.reason}",
                            api_key,
                        ),
                    )
                except (urllib_error.URLError, TimeoutError, socket.timeout, OSError) as fallback_exc:
                    reason = getattr(fallback_exc, "reason", fallback_exc)
                    return (
                        False,
                        _mask_message(
                            f"API-Endpunkt '{self.name}' unter {self.base_url} nicht erreichbar ({reason}).",
                            api_key,
                        ),
                    )
            return (
                False,
                _mask_message(
                    f"API-Verbindungstest fehlgeschlagen (HTTP {exc.code}) unter {endpoint}: {exc.reason}",
                    api_key,
                ),
            )
        except (urllib_error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            return (
                False,
                _mask_message(
                    f"API-Endpunkt '{self.name}' unter {self.base_url} nicht erreichbar ({reason}).",
                    api_key,
                ),
            )


def create_provider(
    config: AIConfig,
    *,
    api_key_override: str | None = None,
) -> AIProvider:
    """Erstellt die passende Provider-Instanz für eine `AIConfig`."""
    if config.provider == "mock":
        return MockAIProvider()
    if config.provider == "ollama":
        return OllamaProvider(
            base_url=config.base_url,
            model=config.model,
            timeout_seconds=config.timeout_seconds,
            temperature=config.temperature,
        )
    if config.provider in _OPENAI_COMPATIBLE_PROVIDERS:
        preset = get_provider_preset(config.provider)
        resolved_key = resolve_api_key(config, override=api_key_override)
        return OpenAICompatibleAPIProvider(
            base_url=config.base_url or str(preset["default_base_url"]),
            model=config.model or str(preset["default_model"]),
            api_key=resolved_key,
            api_key_env=config.api_key_env or str(preset["default_api_key_env"]),
            timeout_seconds=config.timeout_seconds,
            temperature=config.temperature,
            provider_name=config.provider,
            require_api_key=bool(preset["requires_api_key"]),
        )
    raise AIProviderError(f"Unbekannter KI-Provider: '{config.provider}'.")
