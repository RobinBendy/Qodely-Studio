"""AI Mode für Qodely-Cheap (Kontext-Builder, Provider, Konfiguration und Service).

Der AI Mode übersetzt natürliche Aufgabenbeschreibungen ausschließlich in
Qodely-Cheap-Code (Python- und JavaScript-Modus) und leitet jede KI-Ausgabe
durch die Sicherheits-Vorprüfung sowie den deterministischen Qodely-Cheap-Transpiler.
"""

from .config import (
    AIConfig,
    AIProviderName,
    DEFAULT_API_BASE_URL,
    DEFAULT_API_KEY_ENV,
    DEFAULT_API_MODEL,
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    PROVIDER_PRESETS,
    VALID_AI_PROVIDERS,
    get_provider_preset,
    list_provider_presets,
    load_config_from_env,
    resolve_api_key,
)
from .context_builder import (
    ALLOW_QUESTIONS_MARKER,
    QUESTIONS_END_MARKER,
    QUESTIONS_START_MARKER,
    STRICT_JAVA_OUTPUT_INSTRUCTION,
    STRICT_JS_OUTPUT_INSTRUCTION,
    STRICT_OUTPUT_INSTRUCTION,
    build_ai_system_prompt,
    build_repair_prompt,
    extract_qodely_code,
    parse_ai_questions,
)
from .providers import (
    AIProvider,
    AIProviderError,
    MockAIProvider,
    OllamaProvider,
    OpenAICompatibleAPIProvider,
    create_provider,
)
from .service import AIGenerationResult, AIModeService

__all__ = [
    "AIConfig",
    "AIProviderName",
    "VALID_AI_PROVIDERS",
    "PROVIDER_PRESETS",
    "get_provider_preset",
    "list_provider_presets",
    "DEFAULT_OLLAMA_BASE_URL",
    "DEFAULT_OLLAMA_MODEL",
    "DEFAULT_API_BASE_URL",
    "DEFAULT_API_MODEL",
    "DEFAULT_API_KEY_ENV",
    "resolve_api_key",
    "load_config_from_env",
    "ALLOW_QUESTIONS_MARKER",
    "QUESTIONS_START_MARKER",
    "QUESTIONS_END_MARKER",
    "STRICT_OUTPUT_INSTRUCTION",
    "STRICT_JS_OUTPUT_INSTRUCTION",
    "STRICT_JAVA_OUTPUT_INSTRUCTION",
    "build_ai_system_prompt",
    "build_repair_prompt",
    "extract_qodely_code",
    "parse_ai_questions",
    "AIProvider",
    "AIProviderError",
    "MockAIProvider",
    "OllamaProvider",
    "OpenAICompatibleAPIProvider",
    "create_provider",
    "AIGenerationResult",
    "AIModeService",
]
