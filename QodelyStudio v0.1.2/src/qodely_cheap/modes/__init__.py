"""Sprachmodi von Qodely-Cheap (Python produktiv, JavaScript & Java MVP aktiv; C#/C++ geplant)."""

from __future__ import annotations

from qodely_cheap.common.mode_interface import LanguageMode

from .java import JavaMode, transpile_java, validate_java
from .javascript import JavaScriptMode, transpile_javascript, validate_javascript
from .python import PythonMode, transpile_python, validate_python


def get_mode(mode_id: str) -> LanguageMode:
    """Liefert eine Instanz des angeforderten Sprachmodus."""
    normalized = mode_id.strip().lower()
    if normalized == "python":
        return PythonMode()
    if normalized in ("javascript", "js"):
        return JavaScriptMode()
    if normalized == "java":
        return JavaMode()
    raise NotImplementedError(
        f"Sprachmodus '{mode_id}' ist aktuell nicht implementiert. Verfügbare Modi: 'python', 'javascript', 'java'."
    )


__all__ = [
    "JavaMode",
    "JavaScriptMode",
    "PythonMode",
    "get_mode",
    "transpile_java",
    "transpile_javascript",
    "transpile_python",
    "validate_java",
    "validate_javascript",
    "validate_python",
]
