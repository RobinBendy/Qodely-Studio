"""Eigenständiger JavaScript-Sprachmodus (MVP, v0.1.1) für Qodely-Cheap.

Bietet eine eigenständige Befehls-Registry (JSCommandRegistry), semantische
Validierung (JSValidator), deterministische ES2022+ Codegenerierung (JSTranspiler)
sowie die vollständige JavaScriptMode-Pipeline gemäß DEC-001 & DEC-013.
"""

from __future__ import annotations

from .pipeline import (
    JavaScriptMode,
    parse_js,
    transpile_javascript,
    validate_javascript,
)
from .registry import (
    DEFAULT_JS_REGISTRY,
    REGISTRY_VERSION,
    JSCommandRegistry,
    JSCommandSpec,
    JSParamSpec,
    get_default_js_registry,
)
from .transpiler import JSTranspiler, transpile_js_ast
from .validator import JSValidator, validate_js

__all__ = [
    "DEFAULT_JS_REGISTRY",
    "JSCommandRegistry",
    "JSCommandSpec",
    "JSParamSpec",
    "JSTranspiler",
    "JSValidator",
    "JavaScriptMode",
    "REGISTRY_VERSION",
    "get_default_js_registry",
    "parse_js",
    "transpile_javascript",
    "transpile_js_ast",
    "validate_javascript",
    "validate_js",
]
