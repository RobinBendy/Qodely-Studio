"""Isolierte Python-Sandbox mit AST-Vorprüfung, Subprozess-Isolation und Ressourcenlimits."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

try:
    import resource
except ImportError:  # pragma: no cover - nur auf Nicht-POSIX-Plattformen
    resource = None  # type: ignore[assignment]

from .policy import (
    BLOCKED_BUILTINS,
    STRICTLY_BLOCKED_MODULES,
    SecurityFinding,
    audit_python_code,
    redact_secrets,
)

# Standard-Ressourcenlimits auf Linux
DEFAULT_MEMORY_LIMIT_BYTES: int = 512 * 1024 * 1024  # 512 MiB
DEFAULT_FILE_SIZE_LIMIT_BYTES: int = 1 * 1024 * 1024  # 1 MiB
DEFAULT_MAX_OPEN_FILES: int = 64

# Minimaler, sicherer Runner, der im isolierten Subprozess vor dem Benutzer-Code
# einen CPython-Audit-Hook und gehärtete Builtins aktiviert.
_SANDBOX_RUNNER_SCRIPT = r'''
import builtins
import json
import os
import pathlib
from pathlib import Path
import sys

_FSDECODE = os.fsdecode
_ISABS = os.path.isabs
_JOIN = os.path.join
_REALPATH = os.path.realpath
_COMMONPATH = os.path.commonpath


def _is_within(path_str: str, root_str: str) -> bool:
    try:
        return _COMMONPATH([path_str, root_str]) == root_str
    except ValueError:
        return False


def _resolve_target(raw_path: object, work_dir_str: str) -> str | None:
    if isinstance(raw_path, int):
        return None
    if isinstance(raw_path, (str, bytes, os.PathLike)):
        decoded = _FSDECODE(raw_path)
        if not decoded:
            return None
        candidate = decoded if _ISABS(decoded) else _JOIN(work_dir_str, decoded)
        return _REALPATH(candidate)
    return None


def _harden_pathlib(work_dir_str: str, allow_file_ops: bool) -> None:
    """Sichert pathlib.Path zur Laufzeit gegen Metadaten-Leaks und Pfadausbrüche ab."""

    def _assert_allowed(raw_path: object, method_name: str) -> str:
        if not allow_file_ops:
            raise PermissionError(
                f"Dateisystem-/Metadatenzugriff via Path.{method_name}() ist in der Sandbox blockiert."
            )
        resolved = _resolve_target(raw_path, work_dir_str)
        if resolved is None or not _is_within(resolved, work_dir_str):
            raise PermissionError(
                f"Dateizugriff außerhalb des Sandbox-Verzeichnisses via Path.{method_name}() ist blockiert."
            )
        return resolved

    single_path_methods = (
        "exists",
        "is_file",
        "is_dir",
        "is_symlink",
        "is_mount",
        "is_socket",
        "is_fifo",
        "is_block_device",
        "is_char_device",
        "is_junction",
        "stat",
        "lstat",
        "resolve",
        "absolute",
        "open",
        "read_text",
        "read_bytes",
        "write_text",
        "write_bytes",
        "mkdir",
        "rmdir",
        "unlink",
        "touch",
        "iterdir",
        "glob",
        "rglob",
        "walk",
        "chmod",
        "lchmod",
        "owner",
        "group",
        "readlink",
    )

    for method_name in single_path_methods:
        orig = getattr(Path, method_name, None)
        if orig is None:
            continue

        def _make_single_guard(fn, name: str):
            def _guarded(self, *args, **kwargs):
                _assert_allowed(self, name)
                if name in ("glob", "rglob") and args:
                    pat = str(args[0]).replace("\\", "/")
                    if pat.startswith("/") or ".." in pat.split("/"):
                        raise PermissionError(
                            f"Unsicheres Glob-Muster in Path.{name}() ist blockiert."
                        )
                return fn(self, *args, **kwargs)

            return _guarded

        setattr(Path, method_name, _make_single_guard(orig, method_name))

    for method_name in ("rename", "replace", "samefile"):
        orig = getattr(Path, method_name, None)
        if orig is None:
            continue

        def _make_dual_guard(fn, name: str):
            def _guarded(self, target, *args, **kwargs):
                _assert_allowed(self, name)
                _assert_allowed(target, name)
                return fn(self, target, *args, **kwargs)

            return _guarded

        setattr(Path, method_name, _make_dual_guard(orig, method_name))

    for blocked_name in ("symlink_to", "hardlink_to", "expanduser"):
        if hasattr(Path, blocked_name):
            def _make_blocked(name: str):
                def _blocked(self, *args, **kwargs):
                    raise PermissionError(
                        f"Path.{name}() ist in der Sandbox strikt blockiert."
                    )

                return _blocked

            setattr(Path, blocked_name, _make_blocked(blocked_name))

    @classmethod
    def _blocked_home(cls):
        raise PermissionError("Path.home() ist in der Sandbox strikt blockiert.")

    setattr(Path, "home", _blocked_home)

    orig_cwd = Path.cwd

    @classmethod
    def _guarded_cwd(cls):
        if not allow_file_ops:
            raise PermissionError("Path.cwd() ist bei allow_file_ops=False blockiert.")
        result = orig_cwd()
        resolved = _resolve_target(result, work_dir_str)
        if resolved is None or not _is_within(resolved, work_dir_str):
            raise PermissionError("Path.cwd() liegt außerhalb des Sandbox-Verzeichnisses.")
        return result

    setattr(Path, "cwd", _guarded_cwd)


def main() -> None:
    code_path = Path(sys.argv[1])
    work_dir_str = _REALPATH(sys.argv[2])
    allow_file_ops = sys.argv[3] == "1"
    blocked_modules = frozenset(json.loads(sys.argv[4]))
    blocked_builtins = frozenset(json.loads(sys.argv[5]))

    source = code_path.read_text(encoding="utf-8")
    compiled = compile(source, "<qodely_sandbox>", "exec")

    stdlib_roots: tuple[str, ...] = tuple(
        dict.fromkeys(
            _REALPATH(p)
            for p in (
                sys.prefix,
                sys.base_prefix,
                sys.exec_prefix,
                sys.base_exec_prefix,
                *sys.path,
            )
            if p
        )
    )
    allowed_readonly_devices = frozenset({"/dev/urandom", "/dev/null"})
    write_flags = (
        getattr(os, "O_WRONLY", 1)
        | getattr(os, "O_RDWR", 2)
        | getattr(os, "O_CREAT", 64)
        | getattr(os, "O_TRUNC", 512)
        | getattr(os, "O_APPEND", 1024)
    )

    real_import = builtins.__import__
    real_open = builtins.open

    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level and level > 0:
            raise ImportError("Relative Imports sind in der Sandbox blockiert.")
        root = str(name).split(".")[0]
        if root == "sys" or root in blocked_modules or (not allow_file_ops and root == "pathlib"):
            raise ImportError(f"Import von '{name}' ist in der Sandbox blockiert.")
        return real_import(name, globals, locals, fromlist, level)

    def safe_open(file, *args, **kwargs):
        if not allow_file_ops:
            raise PermissionError("Dateizugriff ist in der Sandbox blockiert.")
        resolved = _resolve_target(file, work_dir_str)
        if resolved is None or not _is_within(resolved, work_dir_str):
            raise PermissionError(
                "Dateizugriff außerhalb des Sandbox-Verzeichnisses ist blockiert."
            )
        return real_open(resolved, *args, **kwargs)

    blocked_exact_events = frozenset(
        {
            "subprocess.Popen",
            "os.system",
            "os.posix_spawn",
            "os.fork",
            "os.forkpty",
            "os.exec",
            "os.spawn",
            "os.kill",
            "os.killpg",
            "os.symlink",
            "os.link",
            "os.putenv",
            "os.unsetenv",
            "shutil.rmtree",
            "shutil.copyfile",
            "shutil.move",
            "shutil.chown",
        }
    )
    blocked_prefixes = (
        "socket.",
        "urllib.",
        "http.",
        "ftplib.",
        "smtplib.",
        "telnetlib.",
        "webbrowser.",
        "ctypes.",
    )
    fs_mutation_events = frozenset(
        {
            "os.mkdir",
            "os.remove",
            "os.rmdir",
            "os.rename",
            "os.chmod",
            "os.truncate",
            "os.utime",
        }
    )
    fs_query_events = frozenset(
        {
            "os.stat",
            "os.lstat",
            "os.listdir",
            "os.scandir",
            "os.access",
            "os.readlink",
        }
    )

    def is_stdlib_path(resolved: str) -> bool:
        return any(_is_within(resolved, root) for root in stdlib_roots)

    active = False

    def audit_hook(event: str, args: tuple[object, ...]) -> None:
        if not active:
            return
        if event in blocked_exact_events or event.startswith(blocked_prefixes):
            raise PermissionError(f"Sicherheitsrichtlinie blockiert Ereignis '{event}'.")

        if event == "open":
            raw_path = args[0] if len(args) > 0 else None
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 else 0

            if isinstance(raw_path, int):
                if raw_path not in (0, 1, 2):
                    raise PermissionError("Direkter Zugriff auf Dateideskriptoren ist blockiert.")
                return

            resolved = _resolve_target(raw_path, work_dir_str)
            if resolved is None:
                raise PermissionError("Ungültiger Dateipfad in der Sandbox blockiert.")

            is_write = (
                isinstance(mode, str) and any(ch in mode for ch in ("w", "a", "x", "+"))
            ) or (isinstance(flags, int) and bool(flags & write_flags))

            if not is_write and (
                resolved in allowed_readonly_devices or is_stdlib_path(resolved)
            ):
                return

            if not allow_file_ops:
                raise PermissionError("Dateisystemzugriff ist in der Sandbox blockiert.")
            if not _is_within(resolved, work_dir_str):
                raise PermissionError(
                    "Dateizugriff außerhalb des Sandbox-Verzeichnisses ist blockiert."
                )

        elif event in fs_mutation_events:
            if not allow_file_ops:
                raise PermissionError(
                    f"Dateisystemänderung '{event}' ist in der Sandbox blockiert."
                )
            path_args = args[:2] if event == "os.rename" else args[:1]
            for raw_path in path_args:
                resolved = _resolve_target(raw_path, work_dir_str)
                if resolved is None or not _is_within(resolved, work_dir_str):
                    raise PermissionError(
                        f"Dateisystemänderung '{event}' außerhalb der Sandbox ist blockiert."
                    )

        elif event in fs_query_events:
            raw_path = args[0] if args else "."
            resolved = _resolve_target(raw_path, work_dir_str)
            if resolved is not None and is_stdlib_path(resolved):
                return
            if not allow_file_ops or resolved is None or not _is_within(resolved, work_dir_str):
                raise PermissionError(
                    f"Dateisystem-Sondierung '{event}' ist in der Sandbox blockiert."
                )

        elif event == "os.getcwd":
            if not allow_file_ops:
                raise PermissionError(
                    "Abfrage des Arbeitsverzeichnisses ('os.getcwd') ist in der Sandbox blockiert."
                )

        elif event.startswith("pathlib."):
            if not allow_file_ops:
                raise PermissionError(
                    f"Pathlib-Operation '{event}' ist in der Sandbox blockiert."
                )
            for raw_arg in args:
                if isinstance(raw_arg, (str, bytes, os.PathLike)):
                    resolved = _resolve_target(raw_arg, work_dir_str)
                    if resolved is None or not _is_within(resolved, work_dir_str):
                        raise PermissionError(
                            f"Pathlib-Operation '{event}' außerhalb der Sandbox ist blockiert."
                        )

    _harden_pathlib(work_dir_str, allow_file_ops)

    safe_builtins: dict[str, object] = {
        name: value
        for name, value in vars(builtins).items()
        if name not in blocked_builtins
    }
    safe_builtins["__import__"] = safe_import
    if allow_file_ops:
        safe_builtins["open"] = safe_open
    else:
        safe_builtins.pop("open", None)

    user_globals: dict[str, object] = {
        "__name__": "__main__",
        "__builtins__": safe_builtins,
    }

    sys.addaudithook(audit_hook)
    active = True
    exec(compiled, user_globals, user_globals)


if __name__ == "__main__":
    main()
'''


@dataclass(slots=True)
class SandboxResult:
    """Strukturiertes Ergebnis einer isolierten Python-Ausführung in der Sandbox."""

    ok: bool
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool
    blocked: bool
    findings: list[SecurityFinding]
    duration_ms: float

    def to_dict(self) -> dict[str, object]:
        """Serialisiert das Sandbox-Ergebnis für API, CLI und Tests."""
        return {
            "ok": self.ok,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "blocked": self.blocked,
            "findings": [finding.to_dict() for finding in self.findings],
            "duration_ms": self.duration_ms,
        }


def _set_rlimit_safe(limit_name: int, soft: int, hard: int) -> None:
    """Setzt ein POSIX-Ressourcenlimit und respektiert bestehende Hard-Limits."""
    if resource is None:
        return
    try:
        current_soft, current_hard = resource.getrlimit(limit_name)
        if current_hard != resource.RLIM_INFINITY:
            hard = min(hard, current_hard)
            soft = min(soft, hard)
        elif current_soft != resource.RLIM_INFINITY:
            soft = min(soft, max(current_soft, soft))
        resource.setrlimit(limit_name, (soft, hard))
    except (OSError, ValueError):
        # Manche Container-Umgebungen verbieten einzelne Limits (z. B. RLIMIT_AS).
        return


def _make_preexec_limits(
    *,
    timeout_seconds: float,
    memory_limit_bytes: int = DEFAULT_MEMORY_LIMIT_BYTES,
    file_size_limit_bytes: int = DEFAULT_FILE_SIZE_LIMIT_BYTES,
    max_open_files: int = DEFAULT_MAX_OPEN_FILES,
) -> object:
    """Erstellt eine `preexec_fn` zur Begrenzung von CPU, Speicher, Dateigröße und FDs."""
    cpu_seconds = max(1, math.ceil(timeout_seconds) + 1)

    def _apply_limits() -> None:
        if resource is None:
            return
        _set_rlimit_safe(resource.RLIMIT_CPU, cpu_seconds, cpu_seconds)
        _set_rlimit_safe(resource.RLIMIT_AS, memory_limit_bytes, memory_limit_bytes)
        _set_rlimit_safe(
            resource.RLIMIT_FSIZE, file_size_limit_bytes, file_size_limit_bytes
        )
        _set_rlimit_safe(resource.RLIMIT_NOFILE, max_open_files, max_open_files)
        _set_rlimit_safe(resource.RLIMIT_CORE, 0, 0)

    return _apply_limits


SANDBOX_WORKER_FLAG = "--qodely-sandbox-worker"


def _build_clean_env(work_dir: Path) -> dict[str, str]:
    """Erstellt eine minimale Prozessumgebung ohne geerbte Secrets oder API-Keys."""
    env: dict[str, str] = {
        "PATH": "/usr/bin:/bin" if os.name == "posix" else "",
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "HOME": str(work_dir),
        "TMPDIR": str(work_dir),
        "TEMP": str(work_dir),
        "TMP": str(work_dir),
    }
    if os.name == "nt":
        system_root = os.environ.get("SYSTEMROOT")
        if system_root:
            env["SYSTEMROOT"] = system_root
    return env


def _build_sandbox_command(
    *,
    runner_path: Path,
    code_path: Path,
    work_dir: Path,
    allow_file_ops: bool,
) -> list[str]:
    """Erstellt das Subprozess-Kommando für Source-Python und PyInstaller-.exe."""
    worker_args = [
        str(runner_path),
        str(code_path),
        str(work_dir),
        "1" if allow_file_ops else "0",
        json.dumps(sorted(STRICTLY_BLOCKED_MODULES)),
        json.dumps(sorted(BLOCKED_BUILTINS)),
    ]
    if getattr(sys, "frozen", False):
        return [sys.executable, SANDBOX_WORKER_FLAG, *worker_args]
    return [sys.executable, "-I", "-S", *worker_args]


def run_sandbox_worker_main(worker_args: list[str]) -> int:
    """Interner Worker-Einstieg für isolierte Sandbox-Subprozesse einer gebündelten .exe."""
    if len(worker_args) != 6:
        sys.stderr.write("Ungültige Sandbox-Worker-Argumente.\n")
        return 2
    runner_path = Path(worker_args[0])
    if not runner_path.is_file():
        sys.stderr.write("Sandbox-Runner nicht gefunden.\n")
        return 2
    runner_source = runner_path.read_text(encoding="utf-8")
    sys.argv = [str(runner_path), *worker_args[1:]]
    exec_globals: dict[str, object] = {"__name__": "__main__", "__file__": str(runner_path)}
    try:
        exec(compile(runner_source, str(runner_path), "exec"), exec_globals)  # noqa: S102
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 0
    return 0


def _truncate_and_decode(raw: bytes | str | None, max_output_bytes: int) -> str:
    """Begrenzt Ausgaben auf `max_output_bytes`, dekodiert sicher und redaktiert Secrets."""
    if raw is None:
        return ""
    raw_bytes = raw.encode("utf-8", errors="replace") if isinstance(raw, str) else raw
    truncated = len(raw_bytes) > max_output_bytes
    clipped = raw_bytes[:max_output_bytes]
    decoded = clipped.decode("utf-8", errors="replace")
    if truncated:
        decoded = f"{decoded}\n[Ausgabe nach {max_output_bytes} Bytes gekürzt]"
    return redact_secrets(decoded)


def run_python_sandboxed(
    python_code: str,
    *,
    timeout_seconds: float = 2.0,
    stdin_data: str = "",
    allow_file_ops: bool = False,
    max_output_bytes: int = 32768,
) -> SandboxResult:
    """Prüft Python-Code per AST-Policy und führt nur sicheren Code isoliert aus.

    Sicherheitsmaßnahmen:
    1. Pflicht-AST-Sicherheitsprüfung via `audit_python_code` vor jedem Start.
    2. Isolierter Subprozess mit `python -I -S` und `shell=False`.
    3. Bereinigtes `env` ohne API-Keys/Secrets aus dem Elternprozess.
    4. Frisches `TemporaryDirectory` als isoliertes Arbeitsverzeichnis.
    5. Linux-Ressourcenlimits (`RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`).
    6. CPython-Audit-Hook im Subprozess als zusätzliche Laufzeit-Schutzschicht.
    7. Striktes Timeout und Ausgabebegrenzung inkl. Secret-Redaktion.
    """
    started = time.perf_counter()

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds muss größer als 0 sein.")
    if max_output_bytes <= 0:
        raise ValueError("max_output_bytes muss größer als 0 sein.")

    # Schritt 1: Statische Sicherheitsprüfung (Syntax ist niemals Sicherheitsgarantie!)
    audit = audit_python_code(python_code, allow_file_ops=allow_file_ops)
    if not audit.safe:
        summary = "; ".join(
            f"[{finding.code}] {finding.message}"
            for finding in audit.findings
            if finding.severity == "error"
        )
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return SandboxResult(
            ok=False,
            stdout="",
            stderr=redact_secrets(f"Ausführung durch Sicherheitsrichtlinie blockiert: {summary}"),
            exit_code=-1,
            timed_out=False,
            blocked=True,
            findings=audit.findings,
            duration_ms=duration_ms,
        )

    # Schritt 2: Isolierte Ausführung im frischen temporären Sandbox-Verzeichnis
    with tempfile.TemporaryDirectory(prefix="qodely_sandbox_") as tmp_root:
        root_path = Path(tmp_root)
        work_dir = root_path / "work"
        work_dir.mkdir(mode=0o700)

        runner_path = root_path / "_runner.py"
        code_path = root_path / "_user_code.py"
        runner_path.write_text(_SANDBOX_RUNNER_SCRIPT, encoding="utf-8")
        code_path.write_text(python_code, encoding="utf-8")

        cmd = _build_sandbox_command(
            runner_path=runner_path,
            code_path=code_path,
            work_dir=work_dir,
            allow_file_ops=allow_file_ops,
        )

        preexec = (
            _make_preexec_limits(timeout_seconds=timeout_seconds)
            if os.name == "posix" and resource is not None
            else None
        )

        try:
            completed = subprocess.run(
                cmd,
                input=stdin_data.encode("utf-8"),
                capture_output=True,
                shell=False,
                cwd=str(work_dir),
                env=_build_clean_env(work_dir),
                timeout=timeout_seconds,
                preexec_fn=preexec,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            stdout_text = _truncate_and_decode(exc.stdout, max_output_bytes)
            stderr_partial = _truncate_and_decode(exc.stderr, max_output_bytes)
            timeout_msg = f"Ausführung nach {timeout_seconds:.2f}s wegen Timeout abgebrochen."
            stderr_text = f"{stderr_partial}\n{timeout_msg}".strip()
            return SandboxResult(
                ok=False,
                stdout=stdout_text,
                stderr=stderr_text,
                exit_code=-1,
                timed_out=True,
                blocked=False,
                findings=audit.findings,
                duration_ms=duration_ms,
            )
        except OSError as exc:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return SandboxResult(
                ok=False,
                stdout="",
                stderr=redact_secrets(f"Sandbox-Start fehlgeschlagen: {exc}"),
                exit_code=-1,
                timed_out=False,
                blocked=False,
                findings=audit.findings,
                duration_ms=duration_ms,
            )

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    stdout_text = _truncate_and_decode(completed.stdout, max_output_bytes)
    stderr_text = _truncate_and_decode(completed.stderr, max_output_bytes)

    return SandboxResult(
        ok=completed.returncode == 0,
        stdout=stdout_text,
        stderr=stderr_text,
        exit_code=completed.returncode,
        timed_out=False,
        blocked=False,
        findings=audit.findings,
        duration_ms=duration_ms,
    )
