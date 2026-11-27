"""Qodely Studio — lokale Web-Entwicklungsumgebung für Qodely-Cheap."""

from __future__ import annotations

from .server import app, create_app

__all__ = ["create_app", "app"]
