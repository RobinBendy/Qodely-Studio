"""Persistentes Projekt- und Studio-Gedächtnis sowie lokaler API-Key-Tresor.

Trennung der Speicherdateien:
- `studio_memory.json`: Einstellungen (Theme, Sprache, Secret-Status, Layout),
  AI-Konfiguration (Provider/Modell/URL/Env-Name), `.qc`-Entwurf, Verlauf und
  AI-Gesprächsgedächtnis — enthält niemals API-Schlüssel im Klartext.
- `credentials.json` (`0o600` auf POSIX): Lokaler Benutzertresor für gespeicherte
  API-Schlüssel pro Provider (niemals im Quellcode, niemals im Klartext per GET
  ausgeliefert — UI erhält ausschließlich maskierte Vorschau wie `gsk_••••1234`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import threading
from typing import Any
import uuid

from qodely_cheap.security.policy import redact_secrets

MAX_HISTORY_ENTRIES = 60
MAX_AI_MESSAGES = 40


def resolve_default_memory_path() -> Path:
    """Ermittelt den sicheren Standardspeicherort für `studio_memory.json`."""
    env_path = os.environ.get("QODELY_MEMORY_PATH", "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "qodely_memory.json"
    return Path.home() / ".qodely_cheap" / "studio_memory.json"


def resolve_default_credentials_path(memory_path: Path | None = None) -> Path:
    """Ermittelt den lokalen Speicherort für `credentials.json`."""
    env_path = os.environ.get("QODELY_CREDENTIALS_PATH", "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    if memory_path is not None:
        return Path(memory_path).parent / "qodely_credentials.json"
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "qodely_credentials.json"
    return Path.home() / ".qodely_cheap" / "credentials.json"


def mask_api_key(secret: str | None) -> str | None:
    """Erzeugt eine sichere maskierte Vorschau (niemals den vollständigen Schlüssel)."""
    if not secret:
        return None
    cleaned = secret.strip()
    if not cleaned:
        return None
    if len(cleaned) <= 8:
        return "••••" + cleaned[-2:]
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _default_state() -> dict[str, Any]:
    return {
        "version": 1,
        "updated_at": _utc_now_iso(),
        "preferences": {
            "language": "en",
            "theme": "dark",
            "aero_unlocked": False,
            "font_size": 14,
            "tab_size": 4,
            "auto_transpile": True,
            "split_layout": "vertical",
            "split_ratio": 52,
            "active_mode": "python",
            "default_filename": "program.py",
            "default_protect": True,
            "active_chat_id": None,
        },
        "ai_config": None,
        "workspace_draft": {
            "mode": "python",
            "source": "",
            "title": "Untitled Draft",
            "updated_at": _utc_now_iso(),
        },
        "history": [],
        "ai_memory": [],
    }


def _normalize_chat_entry(entry: dict[str, Any]) -> dict[str, Any]:
    """Stellt sicher, dass jeder Chat-/Verlaufseintrag das erwartete Schema besitzt."""
    now = _utc_now_iso()
    messages_raw = entry.get("messages")
    messages = (
        [m for m in messages_raw if isinstance(m, dict)][-MAX_AI_MESSAGES:]
        if isinstance(messages_raw, list)
        else []
    )
    created_at = str(entry.get("created_at") or now)
    updated_at = str(entry.get("updated_at") or created_at)
    return {
        "id": str(entry.get("id") or uuid.uuid4().hex[:10]),
        "title": str(entry.get("title") or "New Chat").strip()[:80] or "New Chat",
        "mode": str(entry.get("mode") or "python").strip().lower() or "python",
        "source": str(entry.get("source") or ""),
        "output_code": str(entry.get("output_code") or ""),
        "origin": str(entry.get("origin") or "human"),
        "messages": messages,
        "created_at": created_at,
        "updated_at": updated_at,
    }


@dataclass(slots=True)
class PersistentMemoryStore:
    """Thread-sicherer JSON-Speicher für Qodely Studio (Verlauf/Chats, Settings, Draft, AI-Config, AI-Memory)."""

    path: Path
    _lock: threading.RLock = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, Any]:
        base = _default_state()
        if not self.path.is_file():
            return base
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return base
        if not isinstance(raw, dict):
            return base

        merged = base
        if isinstance(raw.get("preferences"), dict):
            merged["preferences"].update(
                {
                    k: v
                    for k, v in raw["preferences"].items()
                    if "key" not in k.lower() and "secret" not in k.lower() and "token" not in k.lower()
                }
            )
        if isinstance(raw.get("ai_config"), dict):
            merged["ai_config"] = {
                k: v
                for k, v in raw["ai_config"].items()
                if k in ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "temperature")
            }
        if isinstance(raw.get("workspace_draft"), dict):
            merged["workspace_draft"].update(raw["workspace_draft"])
        if isinstance(raw.get("history"), list):
            merged["history"] = [
                _normalize_chat_entry(e)
                for e in raw["history"]
                if isinstance(e, dict)
            ][:MAX_HISTORY_ENTRIES]
        if isinstance(raw.get("ai_memory"), list):
            merged["ai_memory"] = [e for e in raw["ai_memory"] if isinstance(e, dict)][
                -MAX_AI_MESSAGES:
            ]

        active_id = merged["preferences"].get("active_chat_id")
        valid_ids = {e["id"] for e in merged["history"]}
        if active_id not in valid_ids:
            merged["preferences"]["active_chat_id"] = (
                merged["history"][0]["id"] if merged["history"] else None
            )

        merged["updated_at"] = str(raw.get("updated_at") or _utc_now_iso())
        return merged

    def _save_unlocked(self, data: dict[str, Any]) -> None:
        data["updated_at"] = _utc_now_iso()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        serialized = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        tmp.write_text(serialized, encoding="utf-8")
        tmp.replace(self.path)

    def get_all(self) -> dict[str, Any]:
        """Liefert den gesamten persistenten Zustand."""
        with self._lock:
            return self._load_unlocked()

    def get_ai_config(self) -> dict[str, Any] | None:
        """Liefert die zuletzt gespeicherte AI-Provider-Konfiguration (ohne API-Key)."""
        with self._lock:
            data = self._load_unlocked()
            cfg = data.get("ai_config")
            return dict(cfg) if isinstance(cfg, dict) else None

    def save_ai_config(self, config_dict: dict[str, Any]) -> dict[str, Any]:
        """Speichert die öffentliche AI-Provider-Konfiguration dauerhaft."""
        allowed = ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "temperature")
        cleaned = {k: config_dict[k] for k in allowed if k in config_dict}
        with self._lock:
            data = self._load_unlocked()
            data["ai_config"] = cleaned
            self._save_unlocked(data)
            return dict(cleaned)

    def update_state(
        self,
        *,
        preferences: dict[str, Any] | None = None,
        workspace_draft: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Aktualisiert Einstellungen und/oder aktuellen Entwurf atomar."""
        with self._lock:
            data = self._load_unlocked()
            if preferences:
                safe_prefs = {
                    k: v
                    for k, v in preferences.items()
                    if "key" not in k.lower() and "secret" not in k.lower() and "token" not in k.lower()
                }
                data["preferences"].update(safe_prefs)
            if workspace_draft:
                draft = data["workspace_draft"]
                if "mode" in workspace_draft:
                    draft["mode"] = str(workspace_draft["mode"])
                if "source" in workspace_draft:
                    draft["source"] = str(workspace_draft["source"])
                if "title" in workspace_draft:
                    draft["title"] = str(workspace_draft["title"])[:120]
                draft["updated_at"] = _utc_now_iso()
            self._save_unlocked(data)
            return data

    def create_chat(
        self,
        *,
        title: str = "New Chat",
        mode: str = "python",
        source: str = "",
        output_code: str = "",
        origin: str = "human",
        messages: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Erstellt eine neue Chat-Session (auch leer), setzt sie als aktiv und speichert sie."""
        now = _utc_now_iso()
        entry = _normalize_chat_entry(
            {
                "id": uuid.uuid4().hex[:10],
                "title": (title.strip() or "New Chat")[:80],
                "mode": mode.strip().lower() or "python",
                "source": source,
                "output_code": output_code,
                "origin": origin,
                "messages": [
                    self._sanitize_chat_message(m)
                    for m in (messages or [])
                    if isinstance(m, dict)
                ][-MAX_AI_MESSAGES:],
                "created_at": now,
                "updated_at": now,
            }
        )
        with self._lock:
            data = self._load_unlocked()
            history: list[dict[str, Any]] = data["history"]
            history.insert(0, entry)
            data["history"] = history[:MAX_HISTORY_ENTRIES]
            data["preferences"]["active_chat_id"] = entry["id"]
            data["preferences"]["active_mode"] = entry["mode"]
            data["workspace_draft"] = {
                "mode": entry["mode"],
                "source": entry["source"],
                "title": entry["title"],
                "updated_at": now,
            }
            self._save_unlocked(data)
            return dict(entry)

    def save_chat(
        self,
        chat_id: str,
        *,
        title: str | None = None,
        mode: str | None = None,
        source: str | None = None,
        output_code: str | None = None,
        origin: str | None = None,
        messages: list[dict[str, Any]] | None = None,
        append_message: dict[str, Any] | None = None,
        select: bool = True,
    ) -> dict[str, Any]:
        """Speichert/aktualisiert eine Chat-Session automatisch (legt sie bei Bedarf an)."""
        now = _utc_now_iso()
        clean_id = (chat_id or "").strip() or uuid.uuid4().hex[:10]
        with self._lock:
            data = self._load_unlocked()
            history: list[dict[str, Any]] = data["history"]
            target_idx = next(
                (idx for idx, item in enumerate(history) if item.get("id") == clean_id),
                None,
            )
            if target_idx is None:
                entry = _normalize_chat_entry(
                    {
                        "id": clean_id,
                        "title": (title or "New Chat").strip()[:80] or "New Chat",
                        "mode": (mode or data["preferences"].get("active_mode") or "python").strip().lower(),
                        "source": source if source is not None else "",
                        "output_code": output_code if output_code is not None else "",
                        "origin": origin or "human",
                        "messages": [
                            self._sanitize_chat_message(m)
                            for m in (messages or [])
                            if isinstance(m, dict)
                        ][-MAX_AI_MESSAGES:],
                        "created_at": now,
                        "updated_at": now,
                    }
                )
                history.insert(0, entry)
            else:
                entry = history[target_idx]
                if title is not None and title.strip():
                    entry["title"] = title.strip()[:80]
                if mode is not None and mode.strip():
                    entry["mode"] = mode.strip().lower()
                if source is not None:
                    entry["source"] = source
                if output_code is not None:
                    entry["output_code"] = output_code
                if origin is not None and origin.strip():
                    entry["origin"] = origin.strip()
                if messages is not None:
                    entry["messages"] = [
                        self._sanitize_chat_message(m)
                        for m in messages
                        if isinstance(m, dict)
                    ][-MAX_AI_MESSAGES:]
                entry["updated_at"] = now

            if append_message is not None and isinstance(append_message, dict):
                entry.setdefault("messages", [])
                entry["messages"].append(self._sanitize_chat_message(append_message))
                entry["messages"] = entry["messages"][-MAX_AI_MESSAGES:]
                entry["updated_at"] = now

            data["history"] = history[:MAX_HISTORY_ENTRIES]
            if select:
                data["preferences"]["active_chat_id"] = entry["id"]
                data["preferences"]["active_mode"] = entry["mode"]
                data["workspace_draft"] = {
                    "mode": entry["mode"],
                    "source": entry["source"],
                    "title": entry["title"],
                    "updated_at": now,
                }
            self._save_unlocked(data)
            return dict(entry)

    @staticmethod
    def _sanitize_chat_message(msg: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for key, value in msg.items():
            if isinstance(value, str) and key in ("prompt", "text", "content", "error"):
                cleaned[key] = redact_secrets(value)
            else:
                cleaned[key] = value
        if "created_at" not in cleaned:
            cleaned["created_at"] = _utc_now_iso()
        return cleaned

    def set_active_chat(self, chat_id: str) -> dict[str, Any] | None:
        """Markiert einen bestehenden Chat im Verlauf als aktiv."""
        with self._lock:
            data = self._load_unlocked()
            entry = next((e for e in data["history"] if e.get("id") == chat_id), None)
            if entry is None:
                return None
            data["preferences"]["active_chat_id"] = entry["id"]
            data["preferences"]["active_mode"] = entry["mode"]
            data["workspace_draft"] = {
                "mode": entry["mode"],
                "source": entry["source"],
                "title": entry["title"],
                "updated_at": _utc_now_iso(),
            }
            self._save_unlocked(data)
            return dict(entry)

    def delete_chat(self, chat_id: str) -> dict[str, Any]:
        """Löscht eine Chat-Session und wählt automatisch die nächste aktive Session aus."""
        with self._lock:
            data = self._load_unlocked()
            history = data["history"]
            idx = next((i for i, e in enumerate(history) if e.get("id") == chat_id), None)
            if idx is None:
                return {
                    "removed": False,
                    "active_chat_id": data["preferences"].get("active_chat_id"),
                    "history": history,
                }
            history.pop(idx)
            if data["preferences"].get("active_chat_id") == chat_id:
                if history:
                    next_idx = min(idx, len(history) - 1)
                    next_chat = history[next_idx]
                    data["preferences"]["active_chat_id"] = next_chat["id"]
                    data["preferences"]["active_mode"] = next_chat["mode"]
                    data["workspace_draft"] = {
                        "mode": next_chat["mode"],
                        "source": next_chat["source"],
                        "title": next_chat["title"],
                        "updated_at": _utc_now_iso(),
                    }
                else:
                    data["preferences"]["active_chat_id"] = None
                    data["workspace_draft"]["source"] = ""
                    data["workspace_draft"]["title"] = "New Chat"
                    data["workspace_draft"]["updated_at"] = _utc_now_iso()
            self._save_unlocked(data)
            return {
                "removed": True,
                "active_chat_id": data["preferences"].get("active_chat_id"),
                "history": list(history),
            }

    def get_chat_messages(self, chat_id: str | None, limit: int = 6) -> list[dict[str, Any]]:
        """Liefert die letzten `limit` AI-Nachrichten einer bestimmten Chat-Session."""
        if not chat_id:
            return []
        with self._lock:
            data = self._load_unlocked()
            entry = next((e for e in data["history"] if e.get("id") == chat_id), None)
            if entry is None:
                return []
            msgs = entry.get("messages") or []
            return list(msgs[-limit:])

    def add_history_entry(
        self,
        *,
        title: str,
        mode: str,
        source: str,
        output_code: str = "",
        origin: str = "human",
    ) -> dict[str, Any]:
        """Fügt einen neuen Verlaufseintrag am Anfang der Liste hinzu."""
        cleaned_source = source.strip()
        if not cleaned_source:
            raise ValueError("History entry requires non-empty source code.")
        now = _utc_now_iso()
        entry = _normalize_chat_entry(
            {
                "id": uuid.uuid4().hex[:10],
                "title": (title.strip() or "Untitled Draft")[:80],
                "mode": mode.strip().lower() or "python",
                "source": source,
                "output_code": output_code,
                "origin": origin,
                "messages": [],
                "created_at": now,
                "updated_at": now,
            }
        )
        with self._lock:
            data = self._load_unlocked()
            history: list[dict[str, Any]] = data["history"]
            if (
                history
                and history[0].get("source") == source
                and history[0].get("mode") == entry["mode"]
            ):
                history[0]["title"] = entry["title"]
                history[0]["output_code"] = output_code
                history[0]["created_at"] = entry["created_at"]
                history[0]["updated_at"] = now
                saved = history[0]
            else:
                history.insert(0, entry)
                data["history"] = history[:MAX_HISTORY_ENTRIES]
                saved = entry
            data["preferences"]["active_chat_id"] = saved["id"]
            self._save_unlocked(data)
            return saved

    def delete_history_entry(self, entry_id: str) -> bool:
        """Entfernt einen einzelnen Verlaufseintrag anhand seiner ID."""
        return bool(self.delete_chat(entry_id)["removed"])

    def clear_history(self) -> None:
        """Leert den gesamten Code-Verlauf."""
        with self._lock:
            data = self._load_unlocked()
            data["history"] = []
            data["preferences"]["active_chat_id"] = None
            self._save_unlocked(data)

    def append_ai_turn(
        self,
        *,
        prompt: str,
        mode: str,
        provider: str,
        model: str,
        qodely_code: str | None,
        output_code: str | None,
        ok: bool,
        attempts: int = 1,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Speichert einen AI-Mode-Durchlauf (ohne Secrets) im persistenten Gesprächsgedächtnis."""
        turn = {
            "id": uuid.uuid4().hex[:10],
            "prompt": redact_secrets(prompt),
            "mode": mode,
            "provider": provider,
            "model": model,
            "qodely_code": qodely_code,
            "output_code": output_code,
            "ok": ok,
            "attempts": attempts,
            "error": redact_secrets(error) if error else None,
            "created_at": _utc_now_iso(),
        }
        with self._lock:
            data = self._load_unlocked()
            ai_mem: list[dict[str, Any]] = data["ai_memory"]
            ai_mem.append(turn)
            data["ai_memory"] = ai_mem[-MAX_AI_MESSAGES:]
            self._save_unlocked(data)
            return turn

    def get_recent_ai_turns(self, limit: int = 6) -> list[dict[str, Any]]:
        """Liefert die letzten `limit` AI-Turns als Gesprächskontext."""
        with self._lock:
            data = self._load_unlocked()
            return list(data["ai_memory"][-limit:])

    def clear_ai_memory(self) -> None:
        """Löscht das persistente AI-Gesprächsgedächtnis."""
        with self._lock:
            data = self._load_unlocked()
            data["ai_memory"] = []
            self._save_unlocked(data)


@dataclass(slots=True)
class LocalCredentialsStore:
    """Lokaler, benutzerspezifischer Tresor für gespeicherte API-Keys pro Provider (`0o600`)."""

    path: Path
    _lock: threading.RLock = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self._lock = threading.RLock()

    def _load_unlocked(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        keys = raw.get("api_keys")
        if not isinstance(keys, dict):
            return {}
        return {
            str(k).strip().lower(): str(v).strip()
            for k, v in keys.items()
            if isinstance(k, str) and isinstance(v, str) and v.strip()
        }

    def _save_unlocked(self, keys: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        payload = {"version": 1, "updated_at": _utc_now_iso(), "api_keys": keys}
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if os.name == "posix":
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
        tmp.replace(self.path)

    def set_key(self, provider: str, api_key: str) -> None:
        """Speichert einen API-Key sicher lokal für den gewählten Provider."""
        norm = provider.strip().lower()
        cleaned = api_key.strip()
        if not norm or not cleaned:
            return
        with self._lock:
            keys = self._load_unlocked()
            keys[norm] = cleaned
            self._save_unlocked(keys)

    def get_key(self, provider: str) -> str | None:
        """Liest den lokal gespeicherten API-Key für einen Provider."""
        norm = provider.strip().lower()
        with self._lock:
            return self._load_unlocked().get(norm)

    def delete_key(self, provider: str) -> bool:
        """Löscht den gespeicherten API-Key für einen Provider."""
        norm = provider.strip().lower()
        with self._lock:
            keys = self._load_unlocked()
            if norm not in keys:
                return False
            del keys[norm]
            self._save_unlocked(keys)
            return True

    def has_key(self, provider: str) -> bool:
        return self.get_key(provider) is not None

    def get_masked_key(self, provider: str) -> str | None:
        return mask_api_key(self.get_key(provider))

    def list_configured_providers(self) -> list[str]:
        with self._lock:
            return sorted(self._load_unlocked().keys())
