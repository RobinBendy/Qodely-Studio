"""Sicherer UTF-8 Datei-Exporter für generierten Python-Code (.py)."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

_UNSAFE_NAME_RE = re.compile(r"[^\w\-.]")


@dataclass(frozen=True, slots=True)
class ExportResult:
    """Ergebnis eines Python-Dateiexports."""

    ok: bool
    path: Path | None = None
    bytes_written: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "path": str(self.path) if self.path is not None else None,
            "bytes_written": self.bytes_written,
            "error": self.error,
        }


def _normalize_filename(filename: str) -> str:
    """Bereinigt Dateinamen und erzwingt die Endung .py."""
    cleaned = filename.strip()
    if not cleaned:
        raise ValueError("Dateiname darf nicht leer sein.")
    # Verhindere Path Traversal über Dateinamen-Argumente
    if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(
            "Ungültiger Dateiname: Pfadtrenner ('/', '\\') und '..' sind im Dateinamen nicht erlaubt."
        )
    if not cleaned.endswith(".py"):
        cleaned = f"{cleaned}.py"
    stem = cleaned[:-3]
    if not stem or _UNSAFE_NAME_RE.search(stem):
        raise ValueError(
            f"Ungültiger Dateiname '{filename}': Nur Buchstaben, Ziffern, '_', '-' und '.' sind zulässig."
        )
    return cleaned


def export_python_file(
    python_code: str,
    target_path: str | Path,
    *,
    overwrite: bool = False,
    base_dir: str | Path | None = None,
    ensure_valid_syntax: bool = True,
) -> ExportResult:
    """Speichert validierten Python-Code als UTF-8 .py-Datei.

    Schützt standardmäßig vor unbeabsichtigtem Überschreiben (overwrite=False)
    und optional vor Pfadausbrüchen außerhalb von base_dir.
    """
    if not isinstance(python_code, str):
        return ExportResult(ok=False, error="Python-Code muss ein String sein.")

    if ensure_valid_syntax:
        try:
            ast.parse(python_code)
        except SyntaxError as exc:
            return ExportResult(
                ok=False,
                error=f"Export abgebrochen: Generierter Python-Code enthält einen Syntaxfehler ({exc.msg} in Zeile {exc.lineno}).",
            )

    raw_path = Path(target_path)
    try:
        if base_dir is not None:
            base = Path(base_dir).resolve()
            safe_name = _normalize_filename(raw_path.name)
            # Falls Unterpfad relativ angegeben wurde, zusätzlich auflösen und prüfen
            candidate = (base / raw_path.parent / safe_name).resolve()
            try:
                candidate.relative_to(base)
            except ValueError:
                return ExportResult(
                    ok=False,
                    error=f"Sicherheitsfehler: Zielpfad '{target_path}' liegt außerhalb des erlaubten Verzeichnisses '{base}'.",
                )
            resolved_path = candidate
        else:
            if raw_path.suffix != ".py":
                raw_path = raw_path.with_suffix(".py")
            if not raw_path.stem:
                return ExportResult(ok=False, error="Dateiname darf nicht leer sein.")
            resolved_path = raw_path.resolve()
    except ValueError as exc:
        return ExportResult(ok=False, error=str(exc))

    if resolved_path.exists() and not overwrite:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=(
                f"Datei '{resolved_path}' existiert bereits. "
                "Überschreiben wurde aus Sicherheitsgründen verhindert (overwrite=True explizit setzen)."
            ),
        )

    try:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        content = python_code if python_code.endswith("\n") else f"{python_code}\n"
        encoded = content.encode("utf-8")
        resolved_path.write_bytes(encoded)
    except OSError as exc:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=f"Fehler beim Schreiben der Datei '{resolved_path}': {exc}",
        )

    return ExportResult(ok=True, path=resolved_path, bytes_written=len(encoded))


def export_js_file(
    js_code: str,
    target_path: str | Path,
    *,
    overwrite: bool = False,
    base_dir: str | Path | None = None,
) -> ExportResult:
    """Speichert validierten JavaScript-Code sicher als UTF-8 .js-Datei."""
    if not isinstance(js_code, str):
        return ExportResult(ok=False, error="JavaScript-Code muss ein String sein.")

    raw_path = Path(target_path)
    try:
        if base_dir is not None:
            base = Path(base_dir).resolve()
            cleaned = raw_path.name.strip()
            if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
                raise ValueError(
                    "Ungültiger Dateiname: Pfadtrenner und '..' sind nicht erlaubt."
                )
            if not cleaned.endswith(".js"):
                cleaned = f"{cleaned}.js"
            stem = cleaned[:-3]
            if not stem or _UNSAFE_NAME_RE.search(stem):
                raise ValueError(f"Ungültiger Dateiname '{raw_path.name}'.")
            candidate = (base / raw_path.parent / cleaned).resolve()
            try:
                candidate.relative_to(base)
            except ValueError:
                return ExportResult(
                    ok=False,
                    error=f"Sicherheitsfehler: Zielpfad '{target_path}' liegt außerhalb von '{base}'.",
                )
            resolved_path = candidate
        else:
            if raw_path.suffix != ".js":
                raw_path = raw_path.with_suffix(".js")
            if not raw_path.stem:
                return ExportResult(ok=False, error="Dateiname darf nicht leer sein.")
            resolved_path = raw_path.resolve()
    except ValueError as exc:
        return ExportResult(ok=False, error=str(exc))

    if resolved_path.exists() and not overwrite:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=(
                f"Datei '{resolved_path}' existiert bereits. "
                "Überschreiben wurde aus Sicherheitsgründen verhindert (overwrite=True explizit setzen)."
            ),
        )

    try:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        content = js_code if js_code.endswith("\n") else f"{js_code}\n"
        encoded = content.encode("utf-8")
        resolved_path.write_bytes(encoded)
    except OSError as exc:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=f"Fehler beim Schreiben der Datei '{resolved_path}': {exc}",
        )

    return ExportResult(ok=True, path=resolved_path, bytes_written=len(encoded))


def export_java_file(
    java_code: str,
    target_path: str | Path,
    *,
    overwrite: bool = False,
    base_dir: str | Path | None = None,
) -> ExportResult:
    """Speichert validierten Java-Code sicher als UTF-8 .java-Datei."""
    if not isinstance(java_code, str):
        return ExportResult(ok=False, error="Java-Code muss ein String sein.")

    raw_path = Path(target_path)
    try:
        if base_dir is not None:
            base = Path(base_dir).resolve()
            cleaned = raw_path.name.strip()
            if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
                raise ValueError(
                    "Ungültiger Dateiname: Pfadtrenner und '..' sind nicht erlaubt."
                )
            if not cleaned.endswith(".java"):
                cleaned = f"{cleaned}.java"
            stem = cleaned[:-5]
            if not stem or _UNSAFE_NAME_RE.search(stem):
                raise ValueError(f"Ungültiger Dateiname '{raw_path.name}'.")
            candidate = (base / raw_path.parent / cleaned).resolve()
            try:
                candidate.relative_to(base)
            except ValueError:
                return ExportResult(
                    ok=False,
                    error=f"Sicherheitsfehler: Zielpfad '{target_path}' liegt außerhalb von '{base}'.",
                )
            resolved_path = candidate
        else:
            if raw_path.suffix != ".java":
                raw_path = raw_path.with_suffix(".java")
            if not raw_path.stem:
                return ExportResult(ok=False, error="Dateiname darf nicht leer sein.")
            resolved_path = raw_path.resolve()
    except ValueError as exc:
        return ExportResult(ok=False, error=str(exc))

    if resolved_path.exists() and not overwrite:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=(
                f"Datei '{resolved_path}' existiert bereits. "
                "Überschreiben wurde aus Sicherheitsgründen verhindert (overwrite=True explizit setzen)."
            ),
        )

    try:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        content = java_code if java_code.endswith("\n") else f"{java_code}\n"
        encoded = content.encode("utf-8")
        resolved_path.write_bytes(encoded)
    except OSError as exc:
        return ExportResult(
            ok=False,
            path=resolved_path,
            error=f"Fehler beim Schreiben der Datei '{resolved_path}': {exc}",
        )

    return ExportResult(ok=True, path=resolved_path, bytes_written=len(encoded))


