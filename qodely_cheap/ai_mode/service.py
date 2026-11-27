"""Orchestrierungs-Service für den Qodely-Cheap AI Mode.

Sicherheits- und Architekturprinzip:
Jede KI-Ausgabe wird als nicht vertrauenswürdig behandelt, vorab mit
`validate_safe_ai_output` sowie zielspezifischen Bypass-Checks geprüft und
anschließend zwingend durch den deterministischen Qodely-Cheap-Transpiler
(`transpile_python`, `transpile_javascript` oder `transpile_java`) geleitet.
Ein direkter Python-, JS- oder Java-Bypass ist ausgeschlossen. Bei regulären
Syntax-/Befehlsfehlern (`LEX*`/`PAR*`/`VAL*`) kann optional eine automatische
Selbstkorrektur-Schleife (Auto-Repair) durchlaufen werden — niemals jedoch bei
Sicherheitsverletzungen (`AI002`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from qodely_cheap.common.diagnostics import Diagnostic
from qodely_cheap.common.mode_interface import PipelineResult
from qodely_cheap.modes.java.pipeline import JavaMode, transpile_java
from qodely_cheap.modes.java.registry import DEFAULT_JAVA_REGISTRY, JavaCommandRegistry
from qodely_cheap.modes.javascript.pipeline import JavaScriptMode, transpile_javascript
from qodely_cheap.modes.javascript.registry import DEFAULT_JS_REGISTRY, JSCommandRegistry
from qodely_cheap.modes.python.pipeline import PythonMode, transpile_python
from qodely_cheap.modes.python.registry import CommandRegistry, DEFAULT_REGISTRY
from qodely_cheap.security.policy import redact_secrets, validate_safe_ai_output

from .config import AIConfig, resolve_api_key
from .context_builder import (
    build_ai_system_prompt,
    build_repair_prompt,
    extract_qodely_code,
)
from .providers import AIProvider, AIProviderError, MockAIProvider, create_provider

_QODELY_STRING_OR_COMMENT_RE = re.compile(r'N"(?:[^"\\]|\\.)*"|#[^\n]*')
_JS_BYPASS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\brequire\s*\("),
        "Direkter Node.js-'require()'-Aufruf erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\bchild_process\b"),
        "Verbotener Zugriff auf 'child_process' erkannt.",
    ),
    (
        re.compile(r"\bprocess\.(?:exit|env|binding|dlopen|kill)\b"),
        "Verbotener direkter Node.js-'process'-Zugriff erkannt.",
    ),
    (
        re.compile(r"\bnew\s+Function\s*\(|\bFunction\s*\("),
        "Dynamische Code-Ausführung via 'Function()' ist blockiert.",
    ),
)


_JAVA_BYPASS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\bRuntime\s*\.\s*getRuntime\s*\("),
        "Verbotener direkter Java-'Runtime.getRuntime()'-Aufruf erkannt (Prozessausführung blockiert).",
    ),
    (
        re.compile(r"\bProcessBuilder\b"),
        "Verbotener direkter Java-'ProcessBuilder'-Zugriff erkannt (Prozessausführung blockiert).",
    ),
    (
        re.compile(r"\bSystem\s*\.\s*(?:exit|load|loadLibrary|getenv|setProperty)\s*\("),
        "Verbotener direkter Java-'System'-Laufzeitaufruf erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\bClass\s*\.\s*forName\s*\("),
        "Verbotene Java-Reflection via 'Class.forName()' erkannt.",
    ),
    (
        re.compile(r"\bpublic\s+class\s+[A-Za-z_]\w*"),
        "Direkte Java-'public class'-Deklaration erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\bSystem\s*\.\s*(?:out|err)\s*\.\s*print(?:ln|f)?\s*\("),
        "Direkter Java-'System.out/err.print*'-Aufruf erkannt (Bypass statt Qodely-Syntax).",
    ),
    (
        re.compile(r"\b(?:java\.lang\.reflect|javax\.script)\b"),
        "Verbotener Java-Reflection-/ScriptEngine-Zugriff erkannt.",
    ),
)


def _check_js_bypass(text: str) -> tuple[bool, str | None]:
    """Ergänzende Sicherheitsprüfung für gefährliche direkte JavaScript-Bypass-Muster."""
    if not text:
        return True, None
    scrubbed = _QODELY_STRING_OR_COMMENT_RE.sub('N""', text)
    for pattern, reason in _JS_BYPASS_PATTERNS:
        if pattern.search(scrubbed):
            return False, reason
    return True, None


def _check_java_bypass(text: str) -> tuple[bool, str | None]:
    """Ergänzende Sicherheitsprüfung für gefährliche direkte Java-Bypass-Muster."""
    if not text:
        return True, None
    scrubbed = _QODELY_STRING_OR_COMMENT_RE.sub('N""', text)
    for pattern, reason in _JAVA_BYPASS_PATTERNS:
        if pattern.search(scrubbed):
            return False, reason
    return True, None


def _normalize_target_mode(mode: str | None) -> str:
    cleaned = (mode or "python").strip().lower()
    if cleaned in ("py", "python"):
        return "python"
    if cleaned in ("js", "javascript"):
        return "javascript"
    if cleaned == "java":
        return "java"
    raise ValueError(
        f"Nicht unterstützter Zielmodus '{mode}'. Unterstützt werden 'python', 'javascript' und 'java'."
    )


def _has_repairable_diagnostics(diagnostics: list[Diagnostic]) -> bool:
    return any(
        diag.severity == "error" and diag.code.startswith(("LEX", "PAR", "VAL"))
        for diag in diagnostics
    )


@dataclass(slots=True)
class AIGenerationResult:
    """Vollständiges Ergebnis einer AI-Mode-Codegenerierung inkl. Transpiler-Pipeline."""

    ok: bool
    prompt: str
    provider: str
    model: str
    qodely_code: str = ""
    pipeline_result: PipelineResult | None = None
    error: str | None = None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    security_blocked: bool = False
    mode: str = "python"
    attempts: int = 1
    repaired: bool = False

    def to_dict(self) -> dict[str, object]:
        """Serialisiert das Ergebnis für Qodely Studio, CLI und JSON-Berichte."""
        python_code = (
            self.pipeline_result.python_code
            if self.pipeline_result is not None
            else None
        )
        js_code = (
            self.pipeline_result.js_code
            if self.pipeline_result is not None
            else None
        )
        java_code = (
            self.pipeline_result.java_code
            if self.pipeline_result is not None
            else None
        )
        if self.pipeline_result is None:
            output_code = None
        elif self.pipeline_result.output_code is not None:
            output_code = self.pipeline_result.output_code
        elif python_code is not None:
            output_code = python_code
        elif js_code is not None:
            output_code = js_code
        else:
            output_code = java_code

        return {
            "ok": self.ok,
            "mode": self.mode,
            "prompt": self.prompt,
            "provider": self.provider,
            "model": self.model,
            "attempts": self.attempts,
            "repaired": self.repaired,
            "qodely_code": self.qodely_code,
            "python_code": python_code,
            "js_code": js_code,
            "java_code": java_code,
            "output_code": output_code,
            "pipeline_result": (
                self.pipeline_result.to_dict()
                if self.pipeline_result is not None
                else None
            ),
            "error": self.error,
            "diagnostics": [diag.to_dict() for diag in self.diagnostics],
            "security_blocked": self.security_blocked,
        }


class AIModeService:
    """Steuert KI-Anfragen und erzwingt Security-Vorprüfung + deterministische Transpilierung."""

    def __init__(
        self,
        config: AIConfig | None = None,
        provider: AIProvider | None = None,
        registry: CommandRegistry | JSCommandRegistry | JavaCommandRegistry = DEFAULT_REGISTRY,
    ) -> None:
        self._config: AIConfig = config if config is not None else AIConfig()
        self._provider: AIProvider | None = provider
        self._registry: CommandRegistry | JSCommandRegistry | JavaCommandRegistry = registry

    @property
    def config(self) -> AIConfig:
        """Liefert die aktuell aktive AI-Konfiguration."""
        return self._config

    @property
    def registry(self) -> CommandRegistry | JSCommandRegistry | JavaCommandRegistry:
        """Liefert die verwendete CommandRegistry."""
        return self._registry

    def update_config(self, config: AIConfig) -> None:
        """Aktualisiert die AI-Konfiguration und verwirft ggf. einen älteren Provider."""
        self._config = config
        self._provider = None

    def _resolve_provider(self, *, api_key_override: str | None = None) -> AIProvider:
        if self._provider is not None:
            return self._provider
        return create_provider(self._config, api_key_override=api_key_override)

    def _resolve_registry_for_mode(
        self, mode: str
    ) -> CommandRegistry | JSCommandRegistry | JavaCommandRegistry:
        if mode == "java":
            if isinstance(self._registry, JavaCommandRegistry):
                return self._registry
            return DEFAULT_JAVA_REGISTRY
        if mode == "javascript":
            if isinstance(self._registry, JSCommandRegistry):
                return self._registry
            return DEFAULT_JS_REGISTRY
        if isinstance(self._registry, CommandRegistry):
            return self._registry
        return DEFAULT_REGISTRY

    def _run_transpiler(self, qodely_code: str, *, mode: str = "python") -> PipelineResult:
        if mode == "java":
            if (
                isinstance(self._registry, JavaCommandRegistry)
                and self._registry is not DEFAULT_JAVA_REGISTRY
            ):
                return JavaMode(registry=self._registry).transpile(qodely_code)
            return transpile_java(qodely_code)
        if mode == "javascript":
            if (
                isinstance(self._registry, JSCommandRegistry)
                and self._registry is not DEFAULT_JS_REGISTRY
            ):
                return JavaScriptMode(registry=self._registry).transpile(qodely_code)
            return transpile_javascript(qodely_code)
        if isinstance(self._registry, CommandRegistry) and self._registry is not DEFAULT_REGISTRY:
            return PythonMode(registry=self._registry).transpile(qodely_code)
        return transpile_python(qodely_code)

    def _redact_message(
        self,
        message: str,
        *,
        api_key_override: str | None = None,
    ) -> str:
        safe = redact_secrets(message)
        if api_key_override and api_key_override.strip():
            safe = safe.replace(api_key_override.strip(), "[REDACTED_API_KEY]")
        resolved = resolve_api_key(self._config, override=api_key_override)
        if resolved:
            safe = safe.replace(resolved, "[REDACTED_API_KEY]")
        return safe

    def _check_security_hardstop(
        self,
        raw_output: str,
        qodely_code: str,
        *,
        mode: str,
    ) -> str | None:
        """Führt die verbindliche Sicherheits-Vorprüfung durch. Liefert Grund bei Blockade."""
        raw_safe, raw_reason = validate_safe_ai_output(raw_output)
        if not raw_safe:
            return raw_reason or "KI-Ausgabe wurde durch die Sicherheitsprüfung blockiert."

        extracted_safe, extracted_reason = validate_safe_ai_output(qodely_code)
        if not extracted_safe:
            return (
                extracted_reason
                or "Extrahierte KI-Ausgabe wurde durch die Sicherheitsprüfung blockiert."
            )

        if mode == "javascript":
            js_raw_safe, js_raw_reason = _check_js_bypass(raw_output)
            if not js_raw_safe:
                return js_raw_reason or "Unsicherer JavaScript-Bypass erkannt."
            js_ext_safe, js_ext_reason = _check_js_bypass(qodely_code)
            if not js_ext_safe:
                return js_ext_reason or "Unsicherer JavaScript-Bypass erkannt."

        if mode == "java":
            java_raw_safe, java_raw_reason = _check_java_bypass(raw_output)
            if not java_raw_safe:
                return java_raw_reason or "Unsicherer Java-Bypass erkannt."
            java_ext_safe, java_ext_reason = _check_java_bypass(qodely_code)
            if not java_ext_safe:
                return java_ext_reason or "Unsicherer Java-Bypass erkannt."

        return None

    def generate(
        self,
        prompt: str,
        *,
        mode: str = "python",
        current_code: str | None = None,
        conversation_history: list[dict[str, object]] | None = None,
        max_repair_attempts: int = 2,
        api_key_override: str | None = None,
    ) -> AIGenerationResult:
        """Erzeugt Qodely-Cheap-Code per KI, prüft ihn sicherheitstechnisch und transpiliert ihn.

        Unterstützt Python-, JavaScript- und Java-Modus, Editor-Kontext (`current_code`),
        Gesprächsverlauf (`conversation_history`) sowie deterministisch validierte
        Selbstkorrektur-Schleifen (`max_repair_attempts`) bei Syntax-/Befehlsfehlern.
        """
        active_provider_name = (
            self._provider.name if self._provider is not None else self._config.provider
        )
        active_model = self._config.model

        # 0. Zielmodus prüfen
        try:
            normalized_mode = _normalize_target_mode(mode)
        except ValueError as exc:
            message = str(exc)
            return AIGenerationResult(
                ok=False,
                prompt=prompt if isinstance(prompt, str) else "",
                provider=active_provider_name,
                model=active_model,
                qodely_code="",
                pipeline_result=None,
                error=message,
                diagnostics=[
                    Diagnostic(
                        code="AI005",
                        severity="error",
                        message=message,
                        line=1,
                        column=1,
                        hint="Verwende mode='python', mode='javascript' oder mode='java'.",
                    )
                ],
                security_blocked=False,
                mode=str(mode or "python"),
                attempts=1,
                repaired=False,
            )

        # 1. Leeren Prompt abweisen
        if not isinstance(prompt, str) or not prompt.strip():
            message = "Die Aufgabenbeschreibung (Prompt) darf nicht leer sein."
            return AIGenerationResult(
                ok=False,
                prompt=prompt if isinstance(prompt, str) else "",
                provider=active_provider_name,
                model=active_model,
                qodely_code="",
                pipeline_result=None,
                error=message,
                diagnostics=[
                    Diagnostic(
                        code="AI001",
                        severity="error",
                        message=message,
                        line=1,
                        column=1,
                        hint="Gib eine kurze Beschreibung des gewünschten Programms ein.",
                    )
                ],
                security_blocked=False,
                mode=normalized_mode,
                attempts=1,
                repaired=False,
            )

        cleaned_prompt = prompt.strip()

        # 2. System-Kontext direkt aus der passenden CommandRegistry bauen
        active_registry = self._resolve_registry_for_mode(normalized_mode)
        system_context = build_ai_system_prompt(
            active_registry,
            mode=normalized_mode,
            current_code=current_code,
            conversation_history=conversation_history,
        )

        # 3. Provider auflösen
        try:
            provider = self._resolve_provider(api_key_override=api_key_override)
            active_provider_name = provider.name
        except AIProviderError as exc:
            safe_error = self._redact_message(str(exc), api_key_override=api_key_override)
            return AIGenerationResult(
                ok=False,
                prompt=cleaned_prompt,
                provider=active_provider_name,
                model=active_model,
                qodely_code="",
                pipeline_result=None,
                error=safe_error,
                diagnostics=[
                    Diagnostic(
                        code="AI003",
                        severity="error",
                        message=safe_error,
                        line=1,
                        column=1,
                        hint="Prüfe die Provider-Einstellungen oder arbeite im unabhängigen Human Mode weiter.",
                    )
                ],
                security_blocked=False,
                mode=normalized_mode,
                attempts=1,
                repaired=False,
            )

        # Mock-Provider ist deterministisch und benötigt keine Repair-Schleife
        effective_max_repairs = (
            0
            if isinstance(provider, MockAIProvider)
            else max(0, int(max_repair_attempts))
        )
        total_attempts = 1 + effective_max_repairs

        current_prompt = cleaned_prompt
        last_qodely_code = ""
        last_pipeline_result: PipelineResult | None = None
        last_diagnostics: list[Diagnostic] = []

        for attempt in range(1, total_attempts + 1):
            # 4. Provider aufrufen und Fehler sauber mit Secret-Redaktion abfangen
            try:
                raw_output = provider.generate_qodely_code(
                    current_prompt,
                    system_context,
                    model=active_model,
                )
            except AIProviderError as exc:
                safe_error = self._redact_message(str(exc), api_key_override=api_key_override)
                return AIGenerationResult(
                    ok=False,
                    prompt=cleaned_prompt,
                    provider=active_provider_name,
                    model=active_model,
                    qodely_code=last_qodely_code,
                    pipeline_result=last_pipeline_result,
                    error=safe_error,
                    diagnostics=[
                        Diagnostic(
                            code="AI003",
                            severity="error",
                            message=safe_error,
                            line=1,
                            column=1,
                            hint="Prüfe die Provider-Einstellungen oder arbeite im unabhängigen Human Mode weiter.",
                        )
                    ],
                    security_blocked=False,
                    mode=normalized_mode,
                    attempts=attempt,
                    repaired=False,
                )
            except Exception as exc:  # pragma: no cover - Schutz gegen fehlerhafte Custom-Provider
                safe_error = self._redact_message(
                    f"Unerwarteter Fehler im KI-Provider: {exc}",
                    api_key_override=api_key_override,
                )
                return AIGenerationResult(
                    ok=False,
                    prompt=cleaned_prompt,
                    provider=active_provider_name,
                    model=active_model,
                    qodely_code=last_qodely_code,
                    pipeline_result=last_pipeline_result,
                    error=safe_error,
                    diagnostics=[
                        Diagnostic(
                            code="AI003",
                            severity="error",
                            message=safe_error,
                            line=1,
                            column=1,
                        )
                    ],
                    security_blocked=False,
                    mode=normalized_mode,
                    attempts=attempt,
                    repaired=False,
                )

            # 5. Qodely-Cheap-Code deterministisch extrahieren
            qodely_code = extract_qodely_code(raw_output)

            # 6. Unantastbarer Sicherheits-Hardstop auf roher UND extrahierter KI-Ausgabe (KEIN Retry!)
            block_reason = self._check_security_hardstop(
                raw_output,
                qodely_code,
                mode=normalized_mode,
            )
            if block_reason is not None:
                return AIGenerationResult(
                    ok=False,
                    prompt=cleaned_prompt,
                    provider=active_provider_name,
                    model=active_model,
                    qodely_code=qodely_code,
                    pipeline_result=None,
                    error=block_reason,
                    diagnostics=[
                        Diagnostic(
                            code="AI002",
                            severity="error",
                            message=block_reason,
                            line=1,
                            column=1,
                            hint="Die KI darf ausschließlich sicheren Qodely-Cheap-Code ohne Sprach-Bypass erzeugen.",
                        )
                    ],
                    security_blocked=True,
                    mode=normalized_mode,
                    attempts=attempt,
                    repaired=False,
                )

            # 7. Leere KI-Ausgabe prüfen
            if not qodely_code:
                empty_diag = Diagnostic(
                    code="AI004",
                    severity="error",
                    message="Die KI hat keinen Qodely-Cheap-Code zurückgegeben.",
                    line=1,
                    column=1,
                    hint="Formuliere die Aufgabenbeschreibung präziser oder prüfe das gewählte Modell.",
                )
                if attempt < total_attempts:
                    last_qodely_code = ""
                    last_diagnostics = [empty_diag]
                    current_prompt = build_repair_prompt(
                        cleaned_prompt,
                        "",
                        last_diagnostics,
                        mode=normalized_mode,
                    )
                    continue
                return AIGenerationResult(
                    ok=False,
                    prompt=cleaned_prompt,
                    provider=active_provider_name,
                    model=active_model,
                    qodely_code="",
                    pipeline_result=None,
                    error=empty_diag.message,
                    diagnostics=[empty_diag],
                    security_blocked=False,
                    mode=normalized_mode,
                    attempts=attempt,
                    repaired=False,
                )

            # 8. Deterministische Validierung & Transpilierung (NIEMALS umgehen!)
            pipeline_result = self._run_transpiler(qodely_code, mode=normalized_mode)

            if pipeline_result.ok:
                return AIGenerationResult(
                    ok=True,
                    prompt=cleaned_prompt,
                    provider=active_provider_name,
                    model=active_model,
                    qodely_code=qodely_code,
                    pipeline_result=pipeline_result,
                    error=None,
                    diagnostics=list(pipeline_result.diagnostics),
                    security_blocked=False,
                    mode=normalized_mode,
                    attempts=attempt,
                    repaired=attempt > 1,
                )

            last_qodely_code = qodely_code
            last_pipeline_result = pipeline_result
            last_diagnostics = list(pipeline_result.diagnostics)

            # 9. Automatische Selbstkorrektur nur bei regulären Lexer-/Parser-/Validator-Fehlern
            if attempt < total_attempts and _has_repairable_diagnostics(last_diagnostics):
                current_prompt = build_repair_prompt(
                    cleaned_prompt,
                    last_qodely_code,
                    last_diagnostics,
                    mode=normalized_mode,
                )
                continue

            first_error = (
                pipeline_result.errors[0].format_human()
                if pipeline_result.errors
                else "Ungültiger Qodely-Cheap-Code."
            )
            return AIGenerationResult(
                ok=False,
                prompt=cleaned_prompt,
                provider=active_provider_name,
                model=active_model,
                qodely_code=qodely_code,
                pipeline_result=pipeline_result,
                error=(
                    "Die KI-Ausgabe ist kein gültiger Qodely-Cheap-Code und wurde vom "
                    f"deterministischen Transpiler abgewiesen: {first_error}"
                ),
                diagnostics=last_diagnostics,
                security_blocked=False,
                mode=normalized_mode,
                attempts=attempt,
                repaired=False,
            )

        # Defensiver Fallback (sollte durch Schleifenlogik nicht erreicht werden)
        return AIGenerationResult(
            ok=False,
            prompt=cleaned_prompt,
            provider=active_provider_name,
            model=active_model,
            qodely_code=last_qodely_code,
            pipeline_result=last_pipeline_result,
            error="Die KI-Codegenerierung konnte nicht erfolgreich abgeschlossen werden.",
            diagnostics=last_diagnostics,
            security_blocked=False,
            mode=normalized_mode,
            attempts=total_attempts,
            repaired=False,
        )

    def test_connection(self, api_key_override: str | None = None) -> dict[str, object]:
        """Prüft die Verbindung zum konfigurierten KI-Provider ohne Absturz."""
        try:
            provider = self._resolve_provider(api_key_override=api_key_override)
            ok, message = provider.check_connection()
            safe_message = self._redact_message(message, api_key_override=api_key_override)
            return {
                "ok": ok,
                "provider": provider.name,
                "model": self._config.model,
                "base_url": self._config.base_url,
                "message": safe_message,
                "config": self._config.to_public_dict(),
            }
        except Exception as exc:
            safe_message = self._redact_message(
                f"Verbindungstest fehlgeschlagen: {exc}",
                api_key_override=api_key_override,
            )
            return {
                "ok": False,
                "provider": self._config.provider,
                "model": self._config.model,
                "base_url": self._config.base_url,
                "message": safe_message,
                "config": self._config.to_public_dict(),
            }
