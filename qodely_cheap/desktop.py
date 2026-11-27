"""Desktop-Launcher für Qodely Studio (für direkten Start und als Windows-.exe via PyInstaller).

Ablauf beim Doppelklick auf `QodelyStudio.exe`:
1. Prüft zuerst, ob es sich um einen internen Sandbox-Subprozess (`--qodely-sandbox-worker`)
   handelt und führt diesen sofort ohne UI/Server aus.
2. Startet das lokale Qodely-Studio-FastAPI-Backend auf einem freien Loopback-Port (`127.0.0.1`).
3. Öffnet das Qodely-Studio-Frontend bevorzugt in einem nativen Desktop-Fenster (`pywebview` /
   Edge WebView2) — oder, falls `pywebview` nicht verfügbar ist, im App-Modus von Edge/Chrome
   bzw. im Standardbrowser mit kleinem Steuerfenster zum sauberen Beenden.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from qodely_cheap.security.sandbox import SANDBOX_WORKER_FLAG, run_sandbox_worker_main


def find_free_port(host: str = "127.0.0.1") -> int:
    """Ermittelt einen freien TCP-Port auf dem lokalen Interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def wait_for_server(url: str, timeout_seconds: float = 10.0) -> bool:
    """Wartet, bis `/api/health` des lokalen Qodely-Studio-Servers antwortet."""
    deadline = time.monotonic() + timeout_seconds
    health_url = f"{url.rstrip('/')}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=0.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


def _launch_browser_app_window(url: str) -> subprocess.Popen[bytes] | None:
    """Versucht Edge oder Chrome im eigenständigen App-Fenstermodus (`--app=`) zu starten."""
    candidates: list[str] = []
    if os.name == "nt":
        program_files = [
            os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            os.environ.get("PROGRAMFILES", r"C:\Program Files"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        rel_paths = [
            r"Microsoft\Edge\Application\msedge.exe",
            r"Google\Chrome\Application\chrome.exe",
        ]
        for base in program_files:
            if not base:
                continue
            for rel in rel_paths:
                full = Path(base) / rel
                if full.is_file():
                    candidates.append(str(full))
    else:
        for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(found)

    for binary in candidates:
        try:
            return subprocess.Popen([binary, f"--app={url}"], shell=False)
        except OSError:
            continue
    return None


def _run_tk_control_window(url: str, stop_callback: object) -> bool:
    """Minimalistisches Tkinter-Steuerfenster als Fallback ohne pywebview."""
    try:
        import tkinter as tk
    except Exception:
        return False

    try:
        root = tk.Tk()
        root.title("Qodely Studio")
        root.geometry("420x190")
        root.resizable(False, False)

        frame = tk.Frame(root, padx=18, pady=18)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame,
            text="Qodely Studio (Python-Modus)",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            frame,
            text=f"Lokaler Server aktiv unter:\n{url}",
            justify="left",
            pady=8,
        ).pack(anchor="w")

        btns = tk.Frame(frame)
        btns.pack(fill="x", pady=(10, 0))
        tk.Button(
            btns,
            text="Frontend öffnen",
            command=lambda: webbrowser.open(url),
            padx=12,
            pady=5,
        ).pack(side="left")

        def _close() -> None:
            if callable(stop_callback):
                stop_callback()
            root.destroy()

        tk.Button(btns, text="Beenden", command=_close, padx=12, pady=5).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", _close)
        root.mainloop()
        return True
    except Exception:
        return False


def _ensure_std_streams() -> None:
    """Stellt sicher, dass stdout/stderr im PyInstaller console=False-Modus nicht None sind."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def launch_desktop(
    *,
    host: str = "127.0.0.1",
    port: int | None = None,
    export_dir: Path | None = None,
    no_window: bool = False,
) -> int:
    """Startet das Qodely-Studio-Backend und öffnet die Desktop-Oberfläche."""
    _ensure_std_streams()
    import uvicorn
    from qodely_cheap.studio.server import create_app

    chosen_port = port if port is not None else find_free_port(host)
    url = f"http://{host}:{chosen_port}"

    app = create_app(export_dir=export_dir)
    config = uvicorn.Config(
        app,
        host=host,
        port=chosen_port,
        log_config=None,
        log_level="warning",
        access_log=False,
        use_colors=False,
    )
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, name="qodely-studio-server", daemon=True)
    thread.start()

    if not wait_for_server(url, timeout_seconds=12.0):
        server.should_exit = True
        sys.stderr.write("Qodely Studio Server konnte nicht rechtzeitig gestartet werden.\n")
        return 1

    if no_window:
        try:
            while thread.is_alive():
                thread.join(timeout=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.should_exit = True
            thread.join(timeout=3.0)
        return 0

    def _shutdown() -> None:
        server.should_exit = True

    try:
        # 1. Bevorzugt: Natives Desktop-Fenster über pywebview (Edge WebView2 auf Windows)
        try:
            import webview  # type: ignore[import-not-found]

            webview.create_window(
                "Qodely Studio — Python-Modus",
                url,
                width=1400,
                height=900,
                min_size=(960, 640),
            )
            webview.start()
            return 0
        except Exception:
            pass

        # 2. Fallback: Standalone App-Fenster über Edge/Chrome
        app_proc = _launch_browser_app_window(url)
        if app_proc is not None:
            app_proc.wait()
            return 0

        # 3. Fallback: Standardbrowser + Tkinter-Steuerfenster
        webbrowser.open(url)
        if _run_tk_control_window(url, _shutdown):
            return 0

        # 4. Headless-Fallback (z. B. ohne Display)
        print(f"Qodely Studio läuft unter {url} (Strg+C zum Beenden)")
        while thread.is_alive():
            thread.join(timeout=0.5)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


def main(argv: list[str] | None = None) -> int:
    """Haupteinstiegspunkt für `qodely-studio` und `QodelyStudio.exe`."""
    args = list(sys.argv[1:] if argv is None else argv)

    # Schneller Einstieg für interne Sandbox-Subprozesse im PyInstaller-.exe-Betrieb
    if args and args[0] == SANDBOX_WORKER_FLAG:
        return run_sandbox_worker_main(args[1:])

    export_dir: Path | None = None
    port: int | None = None
    no_window = False

    idx = 0
    while idx < len(args):
        arg = args[idx]
        if arg == "--port" and idx + 1 < len(args):
            port = int(args[idx + 1])
            idx += 2
        elif arg == "--export-dir" and idx + 1 < len(args):
            export_dir = Path(args[idx + 1])
            idx += 2
        elif arg == "--no-window":
            no_window = True
            idx += 1
        elif arg in ("-h", "--help"):
            print(
                "Qodely Studio Desktop\n"
                "Optionen:\n"
                "  --port <PORT>          Fester lokaler Port (Standard: automatisch frei)\n"
                "  --export-dir <ORDNER>  Zielordner für .py-Exporte\n"
                "  --no-window            Nur lokalen Server starten\n"
            )
            return 0
        else:
            idx += 1

    return launch_desktop(port=port, export_dir=export_dir, no_window=no_window)


if __name__ == "__main__":
    raise SystemExit(main())
