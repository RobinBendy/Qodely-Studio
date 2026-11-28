"""Laufzeit- und Umgebungskonfiguration für den Qodely-Cheap AI Mode.

Sicherheitsgrundsatz:
API-Schlüssel werden niemals fest im Quellcode hinterlegt. Sie werden
ausschließlich aus Umgebungsvariablen oder expliziten Laufzeit-Überschreibungen
gelesen und niemals über `to_public_dict()` preisgegeben.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Literal, cast

AIProviderName = Literal[
    "mock",
    "ollama",
    "groq",
    "freellm",
    "openrouter",
    "gemini",
    "deepseek",
    "mistral",
    "api",
]

VALID_AI_PROVIDERS: tuple[AIProviderName, ...] = (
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

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "qwen2.5-coder:7b"
DEFAULT_API_BASE_URL = "https://api.openai.com/v1"
DEFAULT_API_MODEL = "gpt-4o-mini"
DEFAULT_API_KEY_ENV = "QODELY_AI_API_KEY"

PROVIDER_PRESETS: dict[str, dict[str, object]] = {
    "mock": {
        "id": "mock",
        "provider": "mock",
        "label": "Mock Offline (deterministisch)",
        "default_model": "mock-deterministic",
        "default_base_url": "",
        "default_api_key_env": DEFAULT_API_KEY_ENV,
        "requires_api_key": False,
        "description": "Offline-Testprovider ohne Netzwerk oder API-Key.",
    },
    "ollama": {
        "id": "ollama",
        "provider": "ollama",
        "label": "Ollama Lokal",
        "default_model": DEFAULT_OLLAMA_MODEL,
        "default_base_url": DEFAULT_OLLAMA_BASE_URL,
        "default_api_key_env": DEFAULT_API_KEY_ENV,
        "requires_api_key": False,
        "description": "Lokale Modelle über Ollama.",
    },
    "groq": {
        "id": "groq",
        "provider": "groq",
        "label": "Groq Cloud",
        "default_model": "llama-3.3-70b-versatile",
        "default_base_url": "https://api.groq.com/openai/v1",
        "default_api_key_env": "GROQ_API_KEY",
        "requires_api_key": True,
        "description": "Ultraschnelle Cloud-Inferenz (Llama / Qwen, OpenAI-kompatibel).",
    },
    "freellm": {
        "id": "freellm",
        "provider": "freellm",
        "label": "FreeLLM (kostenlos, ohne Key)",
        "default_model": "openai",
        "default_base_url": "https://text.pollinations.ai/openai",
        "default_api_key_env": "FREELM_API_KEY",
        "requires_api_key": False,
        "description": "Kostenloser OpenAI-kompatibler Endpunkt ohne zwingenden API-Key (Base-URL anpassbar).",
    },
    "openrouter": {
        "id": "openrouter",
        "provider": "openrouter",
        "label": "OpenRouter",
        "default_model": "qwen/qwen-2.5-coder-32b-instruct:free",
        "default_base_url": "https://openrouter.ai/api/v1",
        "default_api_key_env": "OPENROUTER_API_KEY",
        "requires_api_key": True,
        "description": "Zugang zu freien & kommerziellen Coding-Modellen über eine API.",
    },
    "gemini": {
        "id": "gemini",
        "provider": "gemini",
        "label": "Google Gemini (OpenAI-kompatibel)",
        "default_model": "gemini-2.5-flash",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_api_key_env": "GEMINI_API_KEY",
        "requires_api_key": True,
        "description": "Google Gemini über den OpenAI-kompatiblen Endpunkt.",
    },
    "deepseek": {
        "id": "deepseek",
        "provider": "deepseek",
        "label": "DeepSeek",
        "default_model": "deepseek-coder",
        "default_base_url": "https://api.deepseek.com/v1",
        "default_api_key_env": "DEEPSEEK_API_KEY",
        "requires_api_key": True,
        "description": "Spezialisierte Coding-Modelle (DeepSeek V3 / Coder).",
    },
    "mistral": {
        "id": "mistral",
        "provider": "mistral",
        "label": "Mistral / Codestral",
        "default_model": "codestral-latest",
        "default_base_url": "https://api.mistral.ai/v1",
        "default_api_key_env": "MISTRAL_API_KEY",
        "requires_api_key": True,
        "description": "Mistral AI & Codestral für Code-Generierung.",
    },
    "api": {
        "id": "api",
        "provider": "api",
        "label": "Eigene OpenAI-kompatible API",
        "default_model": DEFAULT_API_MODEL,
        "default_base_url": DEFAULT_API_BASE_URL,
        "default_api_key_env": DEFAULT_API_KEY_ENV,
        "requires_api_key": True,
        "description": "Beliebiger OpenAI-kompatibler Endpunkt (OpenAI, LM Studio, vLLM, etc.).",
    },
}


def get_provider_preset(provider: str) -> dict[str, object]:
    """Liefert eine Kopie der Standard-Metadaten für einen unterstützten AI-Provider."""
    normalized = str(provider).strip().lower()
    if normalized not in PROVIDER_PRESETS:
        allowed = ", ".join(VALID_AI_PROVIDERS)
        raise ValueError(
            f"Ungültiger AI-Provider '{provider}'. Erlaubt sind: {allowed}."
        )
    return dict(PROVIDER_PRESETS[normalized])


def list_provider_presets() -> list[dict[str, object]]:
    """Liefert alle unterstützten AI-Provider-Presets in definierter Reihenfolge."""
    return [dict(PROVIDER_PRESETS[name]) for name in VALID_AI_PROVIDERS]


@dataclass(slots=True)
class AIConfig:
    """Konfiguration für KI-Provider im Qodely-Cheap AI Mode."""

    provider: AIProviderName = "mock"
    model: str = ""
    base_url: str = ""
    api_key_env: str = ""
    timeout_seconds: float = 30.0
    temperature: float = 0.0

    def __post_init__(self) -> None:
        normalized_provider = str(self.provider).strip().lower()
        if normalized_provider not in VALID_AI_PROVIDERS:
            allowed = ", ".join(VALID_AI_PROVIDERS)
            raise ValueError(
                f"Ungültiger AI-Provider '{self.provider}'. Erlaubt sind: {allowed}."
            )
        self.provider = cast(AIProviderName, normalized_provider)
        preset = PROVIDER_PRESETS[self.provider]

        self.model = self.model.strip() or str(preset["default_model"])
        self.base_url = self.base_url.strip() or str(preset["default_base_url"])
        self.api_key_env = (
            self.api_key_env.strip()
            or str(preset["default_api_key_env"])
            or DEFAULT_API_KEY_ENV
        )

        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds muss größer als 0 sein.")
        if self.temperature < 0.0 or self.temperature > 2.0:
            raise ValueError("temperature muss zwischen 0.0 und 2.0 liegen.")

    def to_public_dict(self) -> dict[str, object]:
        """Liefert eine sichere, JSON-kompatible Darstellung ohne API-Schlüssel."""
        preset = PROVIDER_PRESETS[self.provider]
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "api_key_configured": resolve_api_key(self) is not None,
            "requires_api_key": bool(preset["requires_api_key"]),
            "timeout_seconds": self.timeout_seconds,
            "temperature": self.temperature,
        }


def resolve_api_key(config: AIConfig, override: str | None = None) -> str | None:
    """Ermittelt den API-Schlüssel aus Laufzeit-Override oder Umgebungsvariable.

    Gibt `None` zurück, wenn kein gültiger (nicht-leerer) Schlüssel konfiguriert ist.
    """
    if override is not None:
        cleaned = override.strip()
        if cleaned:
            return cleaned

    env_name = config.api_key_env.strip()
    if not env_name:
        return None

    env_value = os.environ.get(env_name)
    if env_value is None:
        return None

    cleaned_env = env_value.strip()
    return cleaned_env if cleaned_env else None


def _parse_float_env(env_name: str, default: float) -> float:
    raw = os.environ.get(env_name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ValueError(
            f"Umgebungsvariable '{env_name}' muss eine Zahl sein (erhalten: {raw!r})."
        ) from exc


def load_config_from_env() -> AIConfig:
    """Lädt die AI-Mode-Konfiguration aus Umgebungsvariablen.

    Unterstützte Variablen:
    - `QODELY_AI_PROVIDER` (`mock`, `ollama`, `groq`, `freellm`, `openrouter`,
      `gemini`, `deepseek`, `mistral`, `api`; Standard: `mock`)
    - `QODELY_AI_MODEL`
    - `QODELY_AI_BASE_URL`
    - `QODELY_AI_API_KEY_ENV` (Name der Env-Variable für den API-Key)
    - `QODELY_AI_TIMEOUT_SECONDS` (optional)
    - `QODELY_AI_TEMPERATURE` (optional)
    """
    raw_provider = os.environ.get("QODELY_AI_PROVIDER", "mock").strip().lower() or "mock"
    if raw_provider not in VALID_AI_PROVIDERS:
        allowed = ", ".join(VALID_AI_PROVIDERS)
        raise ValueError(
            f"Ungültiger Wert für QODELY_AI_PROVIDER: '{raw_provider}'. Erlaubt sind: {allowed}."
        )
    provider = cast(AIProviderName, raw_provider)
    preset = PROVIDER_PRESETS[provider]

    default_model = str(preset["default_model"])
    default_base_url = str(preset["default_base_url"])
    default_api_key_env = str(preset["default_api_key_env"])

    model = os.environ.get("QODELY_AI_MODEL", "").strip() or default_model
    base_url = os.environ.get("QODELY_AI_BASE_URL", "").strip() or default_base_url
    api_key_env = os.environ.get("QODELY_AI_API_KEY_ENV", "").strip() or default_api_key_env
    timeout_seconds = _parse_float_env("QODELY_AI_TIMEOUT_SECONDS", 30.0)
    temperature = _parse_float_env("QODELY_AI_TEMPERATURE", 0.0)

    return AIConfig(
        provider=provider,
        model=model,
        base_url=base_url,
        api_key_env=api_key_env,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
    )
