"""Nexora POS v4.0 — Windows Desktop Launcher.

Serves the bundled Nexora POS web application locally on 127.0.0.1
and opens it in a clean standalone desktop app window (Edge/Chrome --app mode)
or falls back to the system default browser.
"""

import http.server
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path


def get_www_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "www"
    return Path(__file__).resolve().parent / "www"


def find_free_port(preferred: int = 8765) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 8765


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def open_app_window(url: str) -> None:
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if exe and os.path.exists(exe):
            try:
                subprocess.Popen([exe, f"--app={url}", "--window-size=1360,840"])
                return
            except OSError:
                pass
    webbrowser.open(url)


def main() -> None:
    www_dir = get_www_dir()
    os.chdir(www_dir)
    port = find_free_port(8765)
    url = f"http://127.0.0.1:{port}/index.html"

    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", port), QuietHandler)

    print("==============================================")
    print("  Nexora POS v4.0 — Desktop Server Running")
    print(f"  URL: {url}")
    print("  Keep this window open while using Nexora POS")
    print("==============================================")

    threading.Timer(0.6, open_app_window, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
