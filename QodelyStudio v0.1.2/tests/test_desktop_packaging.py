"""Tests für Desktop-Launcher, Frozen-.exe-Pfade, Sandbox-Worker und Windows-Packaging."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

from qodely_cheap import desktop
from qodely_cheap.security.policy import BLOCKED_BUILTINS, STRICTLY_BLOCKED_MODULES
from qodely_cheap.security.sandbox import (
    SANDBOX_WORKER_FLAG,
    _SANDBOX_RUNNER_SCRIPT,
    _build_sandbox_command,
    run_sandbox_worker_main,
)
from qodely_cheap.studio import server as studio_server


def test_desktop_help_flag_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    rc = desktop.main(["--help"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "Qodely Studio Desktop" in captured.out


def test_find_free_port_returns_valid_ephemeral_port() -> None:
    port = desktop.find_free_port()
    assert 1024 <= port <= 65535


def test_sandbox_command_switches_cleanly_for_frozen_exe(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runner = tmp_path / "_runner.py"
    code = tmp_path / "_user_code.py"
    work = tmp_path / "work"

    monkeypatch.delattr(sys, "frozen", raising=False)
    cmd_source = _build_sandbox_command(
        runner_path=runner, code_path=code, work_dir=work, allow_file_ops=False
    )
    assert cmd_source[:3] == [sys.executable, "-I", "-S"]

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    cmd_frozen = _build_sandbox_command(
        runner_path=runner, code_path=code, work_dir=work, allow_file_ops=False
    )
    assert cmd_frozen[:2] == [sys.executable, SANDBOX_WORKER_FLAG]
    assert cmd_frozen[2] == str(runner)


def test_sandbox_worker_dispatch_runs_user_code_safely(tmp_path: Path) -> None:
    """Prüft den internen .exe-Sandbox-Worker-Einstieg in einem echten Subprozess."""
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    runner_path = tmp_path / "_runner.py"
    code_path = tmp_path / "_user_code.py"
    runner_path.write_text(_SANDBOX_RUNNER_SCRIPT, encoding="utf-8")
    code_path.write_text('print("frozen-worker-ok", 6 * 7)\n', encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "qodely_cheap.desktop",
            SANDBOX_WORKER_FLAG,
            str(runner_path),
            str(code_path),
            str(work_dir),
            "0",
            json.dumps(sorted(STRICTLY_BLOCKED_MODULES)),
            json.dumps(sorted(BLOCKED_BUILTINS)),
        ],
        capture_output=True,
        text=True,
        cwd=str(work_dir),
        env={
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
            "PATH": "/usr/bin:/bin",
            "PYTHONUTF8": "1",
        },
        timeout=5.0,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "frozen-worker-ok 42\n"


def test_sandbox_worker_rejects_invalid_args() -> None:
    assert run_sandbox_worker_main([]) == 2
    assert run_sandbox_worker_main(["/nonexistent/_runner.py", "a", "b", "0", "[]", "[]"]) == 2


def test_studio_static_and_export_dirs_resolve_in_frozen_mode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_meipass = tmp_path / "meipass"
    bundled_static = fake_meipass / "qodely_cheap" / "studio" / "static"
    bundled_static.mkdir(parents=True)
    fake_exe = tmp_path / "dist" / "QodelyStudio.exe"
    fake_exe.parent.mkdir(parents=True)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(fake_meipass), raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))

    assert studio_server._resolve_static_dir() == bundled_static
    assert studio_server._resolve_default_export_dir() == fake_exe.parent / "exports"


def test_windows_exe_packaging_files_exist_and_reference_valid_targets() -> None:
    root = Path(__file__).resolve().parents[1]
    spec = root / "packaging" / "qodely_studio.spec"
    bat = root / "packaging" / "build_exe.bat"
    ps1 = root / "packaging" / "build_exe.ps1"
    wf_dirs = (
        root / ".github" / "workflows",
        root.parent / ".github" / "workflows",
    )

    for path in (spec, bat, ps1):
        assert path.is_file(), f"Fehlende Packaging-Datei: {path}"
    wf_files = [
        p
        for d in wf_dirs
        if d.is_dir()
        for p in (*d.glob("*.yml"), *d.glob("*.yaml"))
        if p.is_file()
    ]
    assert wf_files, (
        f"Fehlende Workflow-Datei (*.yml/*.yaml) in {[str(d) for d in wf_dirs]}"
    )

    spec_text = spec.read_text(encoding="utf-8")
    assert 'name="QodelyStudio"' in spec_text
    assert "console=False" in spec_text
    assert "desktop.py" in spec_text
    assert "qodely_cheap/studio/static" in spec_text


def test_desktop_uvicorn_config_safe_when_stdout_stderr_are_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regressionstest: PyInstaller console=False setzt sys.stdout/sys.stderr auf None."""
    import uvicorn
    from qodely_cheap.studio.server import create_app

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    desktop._ensure_std_streams()
    opened = (sys.stdout, sys.stderr)
    try:
        assert sys.stdout is not None
        assert sys.stderr is not None

        cfg = uvicorn.Config(
            create_app(),
            host="127.0.0.1",
            port=0,
            log_config=None,
            log_level="warning",
            access_log=False,
            use_colors=False,
        )
        assert cfg.log_config is None
    finally:
        for stream in opened:
            if stream is not None and not stream.closed:
                stream.close()

