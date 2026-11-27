"""Deterministische Zerlegung von {expr}-Interpolation in N\"...\"-Literalen (v0.1.1)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InterpolationSegment:
    """Ein einzelnes Segment eines N\"...\"-Strings (Rohtext oder eingebetteter Ausdruck)."""

    is_expr: bool
    text: str
    offset: int


def split_n_interpolation(value: str) -> list[InterpolationSegment] | None:
    """Zerlegt einen N\"...\"-String in Text- und {expr}-Segmente.

    Liefert ``None``, falls der String keinen nicht-leeren ``{expr}``-Platzhalter
    enthält (z. B. normaler Text, ``{{...}}``-Escapes oder leeres ``{}``).
    """
    segments: list[InterpolationSegment] = []
    has_expr = False
    buf: list[str] = []
    buf_start = 0
    length = len(value)
    i = 0

    while i < length:
        ch = value[i]

        if ch == "{":
            # Escaped '{{' bleibt literaler Text
            if i + 1 < length and value[i + 1] == "{":
                if not buf:
                    buf_start = i
                buf.append("{{")
                i += 2
                continue

            # Suche das zugehörige schließende '}' unter Beachtung von N"..."-Strings
            j = i + 1
            depth = 1
            in_quote = False
            while j < length and depth > 0:
                c = value[j]
                if in_quote:
                    if c == "\\" and j + 1 < length:
                        j += 2
                        continue
                    if c == '"':
                        in_quote = False
                else:
                    if c == '"':
                        in_quote = True
                    elif c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                j += 1

            if depth != 0:
                # Ungeschlossenes '{' als normalen Text behandeln (für f-String escapen)
                if not buf:
                    buf_start = i
                buf.append("{{")
                i += 1
                continue

            inner = value[i + 1 : j - 1]
            if not inner.strip():
                # Leeres '{}' oder nur Leerzeichen wird ignoriert (Abwärtskompatibilität zu F3)
                if not buf:
                    buf_start = i
                buf.append("{{" + inner + "}}")
                i = j
                continue

            if buf:
                segments.append(
                    InterpolationSegment(is_expr=False, text="".join(buf), offset=buf_start)
                )
                buf = []

            has_expr = True
            segments.append(InterpolationSegment(is_expr=True, text=inner, offset=i + 1))
            i = j
            continue

        if ch == "}":
            if i + 1 < length and value[i + 1] == "}":
                if not buf:
                    buf_start = i
                buf.append("}}")
                i += 2
                continue
            # Einzelnes '}' in einem f-String sicher als '}}' escapen
            if not buf:
                buf_start = i
            buf.append("}}")
            i += 1
            continue

        if not buf:
            buf_start = i
        buf.append(ch)
        i += 1

    if not has_expr:
        return None

    if buf:
        segments.append(
            InterpolationSegment(is_expr=False, text="".join(buf), offset=buf_start)
        )
    return segments
