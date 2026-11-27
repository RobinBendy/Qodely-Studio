"""Eigenständiger Java-Sprachmodus (v0.1.1-java) für Qodely-Cheap.

Bietet eine eigenständige Befehls-Registry (JavaCommandRegistry), semantische
Validierung (JavaValidator), deterministische Java-17/21-Codegenerierung
(JavaTranspiler) sowie die vollständige JavaMode-Pipeline gemäß DEC-014.
"""

from __future__ import annotations

from .pipeline import (
    JavaMode,
    parse_java,
    transpile_java,
    validate_java,
)
from .registry import (
    DEFAULT_JAVA_REGISTRY,
    REGISTRY_VERSION,
    JavaCommandRegistry,
    JavaCommandSpec,
    JavaParamSpec,
    get_default_java_registry,
)
from .transpiler import JavaTranspiler, transpile_java_ast
from .validator import JavaValidator, validate_java_ast

__all__ = [
    "DEFAULT_JAVA_REGISTRY",
    "JavaCommandRegistry",
    "JavaCommandSpec",
    "JavaMode",
    "JavaParamSpec",
    "JavaTranspiler",
    "JavaValidator",
    "REGISTRY_VERSION",
    "get_default_java_registry",
    "parse_java",
    "transpile_java",
    "transpile_java_ast",
    "validate_java",
    "validate_java_ast",
]
