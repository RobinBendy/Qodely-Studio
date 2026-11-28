# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller-Spezifikation für QodelyStudio.exe (Windows Desktop-Anwendung mit Frontend)."""

import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules


def _find_project_root() -> Path:
    candidates: list[Path] = []
    env_root = os.environ.get("QODELY_PROJECT_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    candidates.extend(
        [
            Path.cwd(),
            Path(SPECPATH).resolve().parent,
            Path(SPECPATH).resolve(),
        ]
    )
    for candidate in candidates:
        if (candidate / "src" / "qodely_cheap" / "desktop.py").is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Qodely-Cheap Projektordner (mit src/qodely_cheap/desktop.py) nicht gefunden. "
        "Bitte setze QODELY_PROJECT_ROOT oder starte den Build im Projektverzeichnis."
    )


PROJECT_ROOT = _find_project_root()
SRC_DIR = PROJECT_ROOT / "src"
STATIC_DIR = SRC_DIR / "qodely_cheap" / "studio" / "static"

hidden_imports = [
    *collect_submodules("uvicorn"),
    *collect_submodules("fastapi"),
    *collect_submodules("starlette"),
    *collect_submodules("pydantic"),
    *collect_submodules("anyio"),
    *collect_submodules("qodely_cheap.mcp"),
    *collect_submodules("qodely_cheap.modes.javascript"),
    *collect_submodules("qodely_cheap.modes.java"),
    "webview",
    # Stdlib-Module, die Qodely-Cheap-Programme in der Sandbox nutzen können
    "math",
    "json",
    "random",
    "datetime",
    "decimal",
    "fractions",
    "statistics",
    "collections",
    "itertools",
    "functools",
    "re",
    "string",
    "time",
    "pathlib",
]

datas = [
    (str(STATIC_DIR), "qodely_cheap/studio/static"),
]
for _legal_file in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
    _candidate = PROJECT_ROOT / _legal_file
    if _candidate.is_file():
        datas.append((str(_candidate), "legal"))
_policies_dir = PROJECT_ROOT / "docs" / "policies"
if _policies_dir.is_dir():
    datas.append((str(_policies_dir), "legal/policies"))

a = Analysis(
    [str(SRC_DIR / "qodely_cheap" / "desktop.py")],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "unittest.mock"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="QodelyStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # GUI-Anwendung ohne schwarzes Konsolenfenster
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
