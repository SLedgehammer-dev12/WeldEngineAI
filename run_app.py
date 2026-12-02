"""WeldEngineAI masaüstü & web tarayıcı başlatıcısı (Windows & macOS Apple Silicon)."""

from __future__ import annotations

import argparse
import json
import logging
import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TextIO

import uvicorn

from backend.main import app
from backend.version import APP_NAME, APP_VERSION, is_frozen

_STDIO_LOG_STREAM: TextIO | None = None
_STDIN_NULL_STREAM: TextIO | None = None


def _harden_windows_process() -> None:
    """Windows kritik hata pencerelerini bastır ve loopback proxy bypass ayarla."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        kernel32 = getattr(ctypes, "windll", None) and ctypes.windll.kernel32  # type: ignore[attr-defined]
        if kernel32 is not None:
            kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    except Exception:
        pass
    os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
    os.environ.setdefault("no_proxy", "127.0.0.1,localhost")


def _log_file_path() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Logs" / APP_NAME
    elif sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        root = Path(local_app) if local_app else Path.home() / "AppData" / "Local"
        base = root / APP_NAME / "logs"
    else:
        base = Path.home() / ".local" / "state" / APP_NAME
    return base / "weldengineai.log"


def _configure_logging() -> Path:
    global _STDIO_LOG_STREAM, _STDIN_NULL_STREAM
    log_path = _log_file_path()
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if is_frozen():
            if sys.stdout is None or sys.stderr is None:
                stream = open(log_path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
                _STDIO_LOG_STREAM = stream
                if sys.stdout is None:
                    sys.stdout = stream
                if sys.stderr is None:
                    sys.stderr = stream
            if sys.stdin is None:
                stdin_stream = open(os.devnull, "r", encoding="utf-8")  # noqa: SIM115
                _STDIN_NULL_STREAM = stdin_stream
                sys.stdin = stdin_stream
        root_logger = logging.getLogger()
        if not any(isinstance(h, RotatingFileHandler) for h in root_logger.handlers):
            handler = RotatingFileHandler(
                log_path,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            handler.setFormatter(
                logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
            )
            root_logger.addHandler(handler)
            if root_logger.level == logging.NOTSET:
                root_logger.setLevel(logging.INFO)
    except OSError:
        pass
    return log_path


def _pick_free_port(host: str, preferred_port: int) -> int:
    for candidate in range(preferred_port, preferred_port + 31):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, candidate))
                return candidate
            except OSError:
                continue
    return preferred_port


def _is_server_healthy(host: str, port: int, timeout_s: float = 0.5) -> dict | None:
    url = f"http://{host}:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:
            if getattr(resp, "status", 200) != 200:
                return None
            data = json.loads(resp.read(4096).decode("utf-8", errors="replace"))
            if isinstance(data, dict) and data.get("status") == "healthy":
                return data
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    return None


def _wait_for_health(host: str, port: int, timeout_s: float = 15.0, interval_s: float = 0.25) -> bool:
    deadline = time.monotonic() + max(timeout_s, 0.1)
    while time.monotonic() < deadline:
        if _is_server_healthy(host, port, timeout_s=min(0.5, interval_s)) is not None:
            return True
        time.sleep(interval_s)
    return _is_server_healthy(host, port, timeout_s=0.5) is not None


def _open_browser_when_ready(host: str, port: int, timeout_s: float = 15.0) -> None:
    if _wait_for_health(host, port, timeout_s=timeout_s):
        webbrowser.open(f"http://{host}:{port}")


def main(argv: list[str] | None = None) -> int:
    _harden_windows_process()
    _configure_logging()

    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} Launcher")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8055)
    parser.add_argument("--no-browser", action="store_true", help="Başlangıçta web tarayıcı açma")
    args = parser.parse_args(argv)

    existing = _is_server_healthy(args.host, args.port)
    if existing and existing.get("version") == APP_VERSION:
        logging.getLogger(__name__).info(
            "%s v%s zaten http://%s:%s adresinde çalışıyor.", APP_NAME, APP_VERSION, args.host, args.port
        )
        if not args.no_browser:
            webbrowser.open(f"http://{args.host}:{args.port}")
        return 0

    port = _pick_free_port(args.host, args.port)
    if not args.no_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(args.host, port),
            daemon=True,
        ).start()

    log_cfg = None if is_frozen() else uvicorn.config.LOGGING_CONFIG
    uvicorn.run(
        app,
        host=args.host,
        port=port,
        log_level="info",
        log_config=log_cfg,
    )
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
